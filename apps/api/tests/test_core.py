import hashlib
import hmac

from tontine.payments.signature import verify
from tontine.rounds.domain import Payment, can_pay_out


def test_duplicate_delivery_counts_once():
    p = Payment("tx1", "a", 500)
    assert not can_pay_out([p, p], {"a"}, 1000)

def test_payout_needs_everyone():
    paid = [Payment("tx1", "a", 1000)]
    assert can_pay_out(paid, {"a"}, 1000)
    assert not can_pay_out(paid, {"a", "b"}, 1000)

def test_signature_and_replay():
    sig = hmac.new(b"s", b"100.{}", hashlib.sha256).hexdigest()
    assert verify(b"{}", sig, "100", "s", now=100)
    assert not verify(b"{}", sig, "100", "s", now=1000)
