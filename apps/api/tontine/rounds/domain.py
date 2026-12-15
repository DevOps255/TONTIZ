from dataclasses import dataclass


@dataclass(frozen=True)
class Payment:
    provider_ref: str
    member_id: str
    amount: int  # XOF has no minor unit, so integers only

def paid_members(payments: list[Payment], members: set[str], due: int) -> set[str]:
    """Return members who fully paid; duplicate webhook deliveries count once."""
    unique = {p.provider_ref: p for p in payments}
    totals = dict.fromkeys(members, 0)
    for p in unique.values():
        if p.member_id in totals:
            totals[p.member_id] += p.amount
    return {m for m, total in totals.items() if total >= due}

def can_pay_out(payments: list[Payment], members: set[str], due: int) -> bool:
    return bool(members) and due > 0 and paid_members(payments, members, due) == members
