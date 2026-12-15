import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from tontine.db import connect
from tontine.metrics import PAYMENTS
from tontine.payments.signature import verify

router = APIRouter(prefix="/api/payments")

class Event(BaseModel):
    provider_ref: str = Field(min_length=1, max_length=100)
    member_id: int = Field(gt=0, lt=2**62)
    round: int = Field(gt=0, le=1000)
    amount: int = Field(gt=0, le=10_000_000)

@router.post("/webhook")
async def webhook(request: Request, conn=Depends(connect),
                  x_webhook_signature: str = Header(""),
                  x_webhook_timestamp: str = Header("")):
    raw = await request.body()
    secret = os.getenv("WEBHOOK_SECRET", "")
    if not verify(raw, x_webhook_signature, x_webhook_timestamp, secret):
        raise HTTPException(401, "invalid_signature")
    try:
        e = Event.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "invalid_event") from None
    # ON CONFLICT makes provider retries harmless; unknown members insert nothing
    inserted = conn.execute(
        "INSERT INTO ledger (provider_ref, member_id, round, amount) "
        "SELECT %s, id, %s, %s FROM members m WHERE id = %s AND %s <= "
        "(SELECT count(*) FROM members WHERE group_id = m.group_id) "
        "ON CONFLICT DO NOTHING",
        (e.provider_ref, e.round, e.amount, e.member_id, e.round),
    ).rowcount
    PAYMENTS.labels("webhook").inc(inserted)
    return {"received": True}
