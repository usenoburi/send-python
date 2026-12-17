"""Verify webhook deliveries.

The ``X-PulseSend-Signature`` header is ``t=<unix>,v1=<hex>``, an HMAC-SHA256 of ``<t>.<raw body>``.
Pass the body exactly as received, before any JSON parsing.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional, Union

from .errors import SignatureVerificationError

HEADER = "X-PulseSend-Signature"


def construct_event(
    payload: Union[str, bytes],
    header: Optional[str],
    secret: str,
    tolerance: int = 300,
) -> Dict[str, Any]:
    """Check the signature and return the parsed event.

    Raises ``SignatureVerificationError`` when the header is missing or malformed, the signature
    does not match, or the timestamp is older than ``tolerance`` seconds.
    """
    if not header:
        raise SignatureVerificationError("Missing signature header.")

    parts = {}
    for part in header.split(","):
        key, _, value = part.strip().partition("=")
        parts[key] = value

    try:
        timestamp = int(parts.get("t", ""))
    except ValueError:
        raise SignatureVerificationError("Malformed signature header.") from None
    signature = parts.get("v1")
    if not signature:
        raise SignatureVerificationError("Malformed signature header.")

    if abs(time.time() - timestamp) > tolerance:
        raise SignatureVerificationError("Signature timestamp outside the tolerance.")

    body = payload.encode() if isinstance(payload, str) else payload
    expected = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected, signature):
        raise SignatureVerificationError("Signature does not match.")

    return json.loads(body)


def verify(
    payload: Union[str, bytes], header: Optional[str], secret: str, tolerance: int = 300
) -> bool:
    """Same check as ``construct_event``, as a boolean."""
    try:
        construct_event(payload, header, secret, tolerance)
    except SignatureVerificationError:
        return False
    return True
