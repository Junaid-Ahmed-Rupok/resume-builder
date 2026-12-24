"""Polar webhooks (https://polar.sh/docs/integrate/webhooks/delivery), using the Standard Webhooks signature."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import time

TOLERANCE_SECONDS = 300


def _keys(secret: str) -> list[bytes]:
    """Secrets made since 8 September 2026 are base64 after "whsec_"; older ones are used as plain text."""
    keys = [secret.encode()]
    try:
        keys.append(base64.b64decode(secret.removeprefix("whsec_"), validate=True))
    except (binascii.Error, ValueError):
        pass
    return [k for k in keys if k]


def verify(secret: str, headers, body: bytes, *, now: float | None = None) -> bool:
    msg_id, stamp = headers.get("webhook-id", ""), headers.get("webhook-timestamp", "")
    if not (secret and msg_id and stamp.isascii() and stamp.isdigit()):
        return False
    if abs((now if now is not None else time.time()) - int(stamp)) > TOLERANCE_SECONDS:
        return False
    signed = f"{msg_id}.{stamp}.".encode() + body
    good = [base64.b64encode(hmac.new(k, signed, hashlib.sha256).digest()) for k in _keys(secret)]
    given = [s[3:].encode() for s in headers.get("webhook-signature", "").split() if s.startswith("v1,")]
    return any(hmac.compare_digest(g, s) for g in good for s in given)
