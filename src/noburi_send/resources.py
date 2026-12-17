from __future__ import annotations

import uuid
from typing import Any, Dict, Iterable, Mapping, Optional

# The same classes serve the sync and the async client: every method returns what the transport's
# `request` returns, a value for `NoburiSend` and an awaitable for `AsyncNoburiSend`. `iter()`
# returns a generator, or an async generator for the async client.

Params = Mapping[str, Any]


class _Resource:
    path = ""

    def __init__(self, http: Any) -> None:
        self._http = http

    def list(self, **params: Any) -> Any:
        """One page: ``{"object": "list", "data": [...], "has_more": ..., "next_cursor": ...}``."""
        return self._http.request("GET", self.path, query=params, retryable=True)

    def iter(self, **params: Any) -> Any:
        """Every item, fetching the next page when needed."""
        return self._http.iterate(self.path, params)

    def get(self, id: str) -> Any:
        return self._http.request("GET", f"{self.path}/{id}", retryable=True)

    def create(self, params: Params, *, idempotency_key: Optional[str] = None) -> Any:
        return self._http.request(
            "POST", self.path, body=dict(params), idempotency_key=idempotency_key
        )

    def update(self, id: str, params: Params) -> Any:
        return self._http.request("PATCH", f"{self.path}/{id}", body=dict(params))

    def delete(self, id: str) -> Any:
        return self._http.request("DELETE", f"{self.path}/{id}")


class Emails(_Resource):
    path = "/emails"

    def send(self, params: Params, *, idempotency_key: Optional[str] = None) -> Any:
        """Queue one email. A key is generated when you give none, so a retry never sends twice."""
        return self._http.request(
            "POST",
            "/emails",
            body=dict(params),
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    def batch(
        self, emails: Iterable[Params], *, idempotency_key: Optional[str] = None
    ) -> Any:
        """Queue up to 100 emails at once. Attachments are not supported in a batch."""
        return self._http.request(
            "POST",
            "/emails/batch",
            body=[dict(e) for e in emails],
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    create = send  # type: ignore[assignment]

    def reschedule(self, id: str, params: Params) -> Any:
        return self.update(id, params)

    def cancel(self, id: str) -> Any:
        return self._http.request("POST", f"/emails/{id}/cancel")

    def attachments(self, id: str) -> Any:
        return self._http.request("GET", f"/emails/{id}/attachments", retryable=True)


class Domains(_Resource):
    path = "/domains"

    def verify(self, id: str) -> Any:
        return self._http.request("POST", f"/domains/{id}/verify")


class Templates(_Resource):
    path = "/templates"

    def publish(self, id: str) -> Any:
        return self._http.request("POST", f"/templates/{id}/publish")

    def render(self, id: str, *, data: Optional[Params] = None, version: Optional[int] = None) -> Any:
        body: Dict[str, Any] = {}
        if data is not None:
            body["data"] = dict(data)
        if version is not None:
            body["version"] = version
        return self._http.request("POST", f"/templates/{id}/render", body=body)

    def versions(self, id: str) -> Any:
        return self._http.request("GET", f"/templates/{id}/versions", retryable=True)


class Webhooks(_Resource):
    path = "/webhooks"

    def rotate_secret(self, id: str) -> Any:
        return self._http.request("POST", f"/webhooks/{id}/rotate-secret")

    def test(self, id: str) -> Any:
        """Send a ``webhook.test`` event to the endpoint."""
        return self._http.request("POST", f"/webhooks/{id}/test")


class Files:
    def __init__(self, http: Any) -> None:
        self._http = http

    def create(self, content: bytes, *, filename: str, content_type: Optional[str] = None) -> Any:
        """Upload a file (multipart). Reference it later in an email by its ``file_...`` id."""
        files = {"file": (filename, content, content_type or "application/octet-stream")}
        data = {"content_type": content_type} if content_type else None
        return self._http.request("POST", "/files", files=files, data=data)

    def list(self, **params: Any) -> Any:
        return self._http.request("GET", "/files", query=params, retryable=True)

    def iter(self, **params: Any) -> Any:
        return self._http.iterate("/files", params)

    def get(self, id: str) -> Any:
        return self._http.request("GET", f"/files/{id}", retryable=True)

    def delete(self, id: str) -> Any:
        return self._http.request("DELETE", f"/files/{id}")
