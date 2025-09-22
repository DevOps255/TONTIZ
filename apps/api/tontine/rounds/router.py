from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from tontine.auth.router import current_user
from tontine.db import connect
from tontine.metrics import PAYMENTS, PAYOUTS
from tontine.rounds.domain import Payment, can_pay_out, paid_members

router = APIRouter(prefix="/api/groups")

class NewGroup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    amount: int = Field(gt=0, le=10_000_000)

class NewMember(BaseModel):
    name: str = Field(min_length=1, max_length=80)

def _owned(conn, group_id: int, user: int) -> dict:
    # Same 404 for "missing" and "not yours" to block ID enumeration
    row = conn.execute(
        "SELECT * FROM groups WHERE id = %s AND owner_id = %s FOR UPDATE",
        (group_id, user),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Groupe introuvable")
    return row

@router.get("")
def list_groups(user=Depends(current_user), conn=Depends(connect)):
    return conn.execute(
        "SELECT id, name, amount FROM groups WHERE owner_id = %s ORDER BY id", (user,)
    ).fetchall()

@router.post("", status_code=201)
def create(body: NewGroup, user=Depends(current_user), conn=Depends(connect)):
    return conn.execute(
        "INSERT INTO groups (owner_id, name, amount) VALUES (%s, %s, %s) RETURNING id",
        (user, body.name, body.amount),
    ).fetchone()

@router.post("/{group_id}/members", status_code=201)
def add_member(group_id: int, body: NewMember,
               user=Depends(current_user), conn=Depends(connect)):
    _owned(conn, group_id, user)
    # The payout order is frozen once money has moved
    if conn.execute(
        "SELECT 1 FROM ledger JOIN members m ON m.id = member_id WHERE group_id = %s",
        (group_id,),
    ).fetchone():
        raise HTTPException(409, "Le cycle a déjà commencé")
    return conn.execute(
        "INSERT INTO members (group_id, name) VALUES (%s, %s) RETURNING id",
        (group_id, body.name),
    ).fetchone()

def _state(conn, group: dict) -> dict:
    """Current round, who receives it and who has paid it."""
    gid = group["id"]
    members = conn.execute(
        "SELECT id, name FROM members WHERE group_id = %s ORDER BY id", (gid,)
    ).fetchall()
    done = conn.execute(
        "SELECT count(*) AS n FROM payouts WHERE group_id = %s", (gid,)
    ).fetchone()["n"]
    current = done + 1
    payments = [
        Payment(row["provider_ref"], str(row["member_id"]), row["amount"])
        for row in conn.execute(
            "SELECT l.* FROM ledger l JOIN members m ON m.id = l.member_id "
            "WHERE m.group_id = %s AND l.round = %s", (gid, current))
    ]
    ids = {str(m["id"]) for m in members}
    paid = paid_members(payments, ids, group["amount"])
    finished = bool(members) and done >= len(members)
    for m in members:
        m["paid"] = str(m["id"]) in paid
        m["total"] = sum(p.amount for p in payments if p.member_id == str(m["id"]))
    return {
        "name": group["name"], "amount": group["amount"], "members": members,
        "round": current, "finished": finished,
        "beneficiary": None if finished or not members else members[done]["name"],
        "ready": not finished and can_pay_out(payments, ids, group["amount"]),
        "payments": payments,
    }

@router.get("/{group_id}")
def show(group_id: int, user=Depends(current_user), conn=Depends(connect)):
    state = _state(conn, _owned(conn, group_id, user))
    del state["payments"]
    return state

@router.post("/{group_id}/members/{member_id}/paid")
def paid(group_id: int, member_id: int,
         method: Literal["cash", "mixx", "flooz"] = "cash",
         user=Depends(current_user), conn=Depends(connect)):
    group = _owned(conn, group_id, user)
    state = _state(conn, group)
    if state["finished"] or member_id not in {m["id"] for m in state["members"]}:
        raise HTTPException(409, "Paiement impossible")
    due = group["amount"] - sum(
        p.amount for p in state["payments"] if p.member_id == str(member_id))
    if due > 0:
        inserted = conn.execute(
            "INSERT INTO ledger (provider_ref, member_id, round, amount, method) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (f"manual:{member_id}:{state['round']}", member_id, state["round"],
             due, method)).rowcount
        PAYMENTS.labels(method).inc(inserted)

@router.post("/{group_id}/payouts", status_code=201)
def payout(group_id: int, user=Depends(current_user), conn=Depends(connect)):
    # _owned locks the group row, so two clicks cannot pay the same round twice
    state = _state(conn, _owned(conn, group_id, user))
    if not state["ready"]:
        raise HTTPException(409, "Toutes les cotisations ne sont pas reçues")
    conn.execute("INSERT INTO payouts (group_id, round) VALUES (%s, %s)",
                 (group_id, state["round"]))
    PAYOUTS.inc()
