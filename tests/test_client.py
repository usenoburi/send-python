import json

import httpx
import pytest

from noburi_send import (
    AsyncNoburiSend,
    AuthenticationError,
    ConnectionError,
    NoburiSend,
    RateLimitError,
    ValidationError,
)

EMAIL = {"from": "Acme <hello@acme.com>", "to": "jane@example.com", "subject": "Hi", "html": "<p>Hi</p>"}


def client(handler, **options):
    return NoburiSend("ps_test_key", http_client=httpx.Client(transport=httpx.MockTransport(handler)), **options)


def test_sends_an_email_with_auth_idempotency_and_user_agent():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["request"] = request
        return httpx.Response(202, json={"id": "em_1", "object": "email"})

    email = client(handler).emails.send(EMAIL)
    request = seen["request"]

    assert email["id"] == "em_1"
    assert request.url == "https://send.noburi.space/api/v1/emails"
    assert request.headers["Authorization"] == "Bearer ps_test_key"
    assert request.headers["User-Agent"].startswith("noburi-send-python/")
    assert request.headers["Idempotency-Key"]
    assert json.loads(request.content) == EMAIL


def test_uses_the_given_idempotency_key():
    seen = {}

    def handler(request):
        seen["key"] = request.headers["Idempotency-Key"]
        return httpx.Response(202, json={"id": "em_1"})

    client(handler).emails.send(EMAIL, idempotency_key="order-42")
    assert seen["key"] == "order-42"


def test_maps_api_errors_to_typed_exceptions():
    def handler(request):
        return httpx.Response(
            422,
            json={"error": {"type": "validation_error", "code": "invalid_parameter", "message": "Bad.", "param": "to", "doc_url": "https://docs/x"}},
            headers={"X-Request-Id": "req_1"},
        )

    with pytest.raises(ValidationError) as info:
        client(handler).emails.send(EMAIL)

    error = info.value
    assert (error.status, error.code, error.param, error.request_id) == (422, "invalid_parameter", "to", "req_1")
    assert error.doc_url == "https://docs/x"


def test_authentication_error():
    handler = lambda request: httpx.Response(401, json={"error": {"type": "authentication_error", "code": "invalid_api_key", "message": "No."}})
    with pytest.raises(AuthenticationError):
        client(handler).emails.get("em_1")


def test_retries_a_429_then_raises_with_retry_after():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, json={"error": {"type": "rate_limited", "code": "rate_limited", "message": "Slow."}}, headers={"Retry-After": "0"})

    with pytest.raises(RateLimitError) as info:
        client(handler, max_retries=2).emails.get("em_1")

    assert len(calls) == 3
    assert info.value.retry_after == 0


def test_does_not_retry_a_post_without_idempotency_key():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(500, json={})

    with pytest.raises(Exception):
        client(handler).domains.create({"name": "acme.com"})

    assert len(calls) == 1


def test_wraps_network_errors():
    def handler(request):
        raise httpx.ConnectError("down")

    with pytest.raises(ConnectionError):
        client(handler, max_retries=0).emails.get("em_1")


def test_iterates_every_page():
    def handler(request):
        cursor = request.url.params.get("cursor")
        if cursor is None:
            return httpx.Response(200, json={"object": "list", "data": [{"id": "em_1"}, {"id": "em_2"}], "has_more": True, "next_cursor": "c2"})
        return httpx.Response(200, json={"object": "list", "data": [{"id": "em_3"}], "has_more": False, "next_cursor": None})

    assert [e["id"] for e in client(handler).emails.iter(limit=2)] == ["em_1", "em_2", "em_3"]


def test_requires_an_api_key(monkeypatch):
    monkeypatch.delenv("NOBURI_SEND_API_KEY", raising=False)
    monkeypatch.delenv("PULSESEND_API_KEY", raising=False)
    with pytest.raises(ValueError):
        NoburiSend()


def test_reads_the_key_and_base_url_from_the_environment(monkeypatch):
    monkeypatch.setenv("NOBURI_SEND_API_KEY", "ps_test_env")
    monkeypatch.setenv("NOBURI_SEND_BASE_URL", "https://example.test/")
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["Authorization"]
        return httpx.Response(200, json={"id": "em_1"})

    NoburiSend(http_client=httpx.Client(transport=httpx.MockTransport(handler))).emails.get("em_1")
    assert seen == {"url": "https://example.test/api/v1/emails/em_1", "auth": "Bearer ps_test_env"}


async def test_async_client_sends_and_iterates():
    def handler(request):
        if request.method == "POST":
            return httpx.Response(202, json={"id": "em_1"})
        return httpx.Response(200, json={"object": "list", "data": [{"id": "em_1"}], "has_more": False, "next_cursor": None})

    async with AsyncNoburiSend("ps_test_key", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))) as noburi:
        assert (await noburi.emails.send(EMAIL))["id"] == "em_1"
        assert [e["id"] async for e in noburi.emails.iter()] == ["em_1"]
