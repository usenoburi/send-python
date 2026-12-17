import hashlib
import hmac
import json
import time

import pytest

from noburi_send import SignatureVerificationError, webhooks

SECRET = "whsec_test"
BODY = json.dumps({"type": "email.bounced", "data": {"id": "em_1"}})


def sign(t: int, payload: str = BODY) -> str:
    digest = hmac.new(SECRET.encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()
    return f"t={t},v1={digest}"


def test_returns_the_event_for_a_valid_signature():
    now = int(time.time())
    assert webhooks.construct_event(BODY, sign(now), SECRET)["type"] == "email.bounced"
    assert webhooks.construct_event(BODY.encode(), sign(now), SECRET)["type"] == "email.bounced"
    assert webhooks.verify(BODY, sign(now), SECRET) is True


@pytest.mark.parametrize(
    ("body", "header", "secret", "message"),
    [
        (BODY + " ", None, SECRET, "does not match"),
        (BODY, None, "other", "does not match"),
        (BODY, "garbage", SECRET, "Malformed"),
        (BODY, None, SECRET, "Missing"),
    ],
)
def test_rejects_invalid_deliveries(body, header, secret, message):
    now = int(time.time())
    if message == "does not match":
        header = sign(now)
    with pytest.raises(SignatureVerificationError, match=message):
        webhooks.construct_event(body, header, secret)


def test_rejects_a_stale_timestamp():
    with pytest.raises(SignatureVerificationError, match="tolerance"):
        webhooks.construct_event(BODY, sign(int(time.time()) - 301), SECRET)
    assert webhooks.verify(BODY, sign(int(time.time()) - 301), SECRET) is False
