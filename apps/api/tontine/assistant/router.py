import logging
import os

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from tontine.assistant import agent
from tontine.auth.router import current_user
from tontine.db import connect
from tontine.rounds.router import _owned, _state

router = APIRouter(prefix="/api/groups")
log = logging.getLogger(__name__)

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)

@router.post("/{group_id}/ask")
def ask(group_id: int, body: Question,
        user=Depends(current_user), conn=Depends(connect)):
    state = _state(conn, _owned(conn, group_id, user))
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(503, "Assistant non configuré")
    used = conn.execute(
        "SELECT count(*) AS n FROM ai_calls "
        "WHERE user_id = %s AND at > now() - interval '1 day'", (user,)
    ).fetchone()["n"]
    if used >= 20:
        raise HTTPException(429, "Limite de 20 questions par jour atteinte")
    conn.execute("INSERT INTO ai_calls (user_id) VALUES (%s)", (user,))
    rows = conn.execute(
        "SELECT l.member_id, l.round, l.amount, l.method FROM ledger l "
        "JOIN members m ON m.id = l.member_id WHERE m.group_id = %s ORDER BY l.id",
        (group_id,),
    ).fetchall()
    # Release the row lock before the slow external call
    conn.commit()

    members = state["members"]
    codes = {f"M{i}": m["id"] for i, m in enumerate(members, 1)}
    beneficiary = None
    if state["beneficiary"]:
        beneficiary = f"M{state['round']}"
    tools = {
        "current_round": lambda _: {
            "tour": state["round"], "beneficiaire": beneficiary,
            "cotisation_fcfa": state["amount"], "termine": state["finished"],
            "membres": {f"M{i}": m["paid"] for i, m in enumerate(members, 1)},
        },
        "member_history": lambda args: [
            {"tour": r["round"], "montant": r["amount"], "moyen": r["method"]}
            for r in rows if r["member_id"] == codes.get(args.get("code"))
        ],
    }
    try:
        text = agent.answer(body.question, [m["name"] for m in members], tools)
    except (httpx.HTTPError, KeyError, IndexError):
        log.exception("assistant call failed")
        raise HTTPException(503, "Assistant indisponible, réessayez") from None
    return {"answer": text}
