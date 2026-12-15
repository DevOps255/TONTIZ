import hashlib
import hmac
import time


def verify(
    raw: bytes, signature: str, timestamp: str, secret: str, now: float | None = None
) -> bool:
    """Port of the existing SasPay check: HMAC-SHA256 over '<timestamp>.<body>'."""
    if not (secret and timestamp.isdigit() and signature.isascii()):
        return False
    # Reject replays older than five minutes
    if abs((now or time.time()) - int(timestamp)) > 300:
        return False
    message = timestamp.encode() + b"." + raw
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.lower())
