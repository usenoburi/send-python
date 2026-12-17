from __future__ import annotations

import os
import random
import time
from typing import Any, AsyncIterator, Dict, Iterator, Mapping, Optional

import httpx

from . import errors
from ._version import __version__

DEFAULT_BASE_URL = "https://send.noburi.space"


def _env(*names: str) -> Optional[str]:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


class _Config:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: float,
        max_retries: int,
    ) -> None:
        key = api_key or _env("NOBURI_SEND_API_KEY", "PULSESEND_API_KEY")
        if not key:
            raise ValueError(
                "Noburi Send: pass api_key or set the NOBURI_SEND_API_KEY environment variable."
            )
        self.api_key = key
        self.base_url = (
            base_url or _env("NOBURI_SEND_BASE_URL", "PULSESEND_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)

    def url(self, path: str) -> str:
        return f"{self.base_url}/api/v1{path}"

    def headers(self, idempotency_key: Optional[str]) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": f"noburi-send-python/{__version__}",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers


def _clean(query: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    return {k: v for k, v in (query or {}).items() if v is not None}


def _delay(attempt: int, retry_after: Optional[str]) -> float:
    try:
        seconds = float(retry_after) if retry_after is not None else None
    except ValueError:
        seconds = None
    if seconds is not None and seconds >= 0:
        return min(seconds, 30.0)
    return min(0.5 * 2**attempt, 8.0) * (0.75 + random.random() * 0.5)


def _to_error(response: httpx.Response) -> errors.ApiError:
    try:
        error = response.json().get("error") or {}
    except Exception:  # not JSON: keep the defaults below
        error = {}
    retry_after = response.headers.get("Retry-After")
    try:
        retry = float(retry_after) if retry_after is not None else None
    except ValueError:
        retry = None
    cls = errors.error_for_status(response.status_code)
    return cls(
        error.get("message") or f"HTTP {response.status_code}",
        status=response.status_code,
        type=error.get("type") or "api_error",
        code=error.get("code") or "unknown",
        param=error.get("param"),
        doc_url=error.get("doc_url"),
        request_id=response.headers.get("X-Request-Id"),
        retry_after=retry,
    )


def _connection_error(exc: Exception) -> errors.ConnectionError:
    err = errors.ConnectionError(
        f"Noburi Send: {exc}", status=0, type="connection_error", code="connection_error"
    )
    err.__cause__ = exc
    return err


def _decode(response: httpx.Response) -> Any:
    return None if response.status_code == 204 else response.json()


class SyncHttp:
    def __init__(self, config: _Config, client: Optional[httpx.Client] = None) -> None:
        self._config = config
        self._client = client or httpx.Client(timeout=config.timeout)

    def close(self) -> None:
        self._client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Any = None,
        files: Any = None,
        data: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        retryable: bool = False,
    ) -> Any:
        can_retry = retryable or bool(idempotency_key)
        for attempt in range(self._config.max_retries + 1):
            last = attempt >= self._config.max_retries or not can_retry
            try:
                response = self._client.request(
                    method,
                    self._config.url(path),
                    params=_clean(query) or None,
                    json=body,
                    files=files,
                    data=data,
                    headers=self._config.headers(idempotency_key),
                )
            except httpx.HTTPError as exc:
                if last:
                    raise _connection_error(exc) from exc
                time.sleep(_delay(attempt, None))
                continue
            if response.is_success:
                return _decode(response)
            if (response.status_code == 429 or response.status_code >= 500) and not last:
                time.sleep(_delay(attempt, response.headers.get("Retry-After")))
                continue
            raise _to_error(response)
        raise AssertionError("unreachable")

    def iterate(self, path: str, query: Optional[Mapping[str, Any]] = None) -> Iterator[Any]:
        cursor = (query or {}).get("cursor")
        while True:
            page = self.request(
                "GET", path, query={**(query or {}), "cursor": cursor}, retryable=True
            )
            yield from page["data"]
            if not page.get("has_more") or not page.get("next_cursor"):
                return
            cursor = page["next_cursor"]


class AsyncHttp:
    def __init__(self, config: _Config, client: Optional[httpx.AsyncClient] = None) -> None:
        self._config = config
        self._client = client or httpx.AsyncClient(timeout=config.timeout)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Optional[Mapping[str, Any]] = None,
        body: Any = None,
        files: Any = None,
        data: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        retryable: bool = False,
    ) -> Any:
        import asyncio

        can_retry = retryable or bool(idempotency_key)
        for attempt in range(self._config.max_retries + 1):
            last = attempt >= self._config.max_retries or not can_retry
            try:
                response = await self._client.request(
                    method,
                    self._config.url(path),
                    params=_clean(query) or None,
                    json=body,
                    files=files,
                    data=data,
                    headers=self._config.headers(idempotency_key),
                )
            except httpx.HTTPError as exc:
                if last:
                    raise _connection_error(exc) from exc
                await asyncio.sleep(_delay(attempt, None))
                continue
            if response.is_success:
                return _decode(response)
            if (response.status_code == 429 or response.status_code >= 500) and not last:
                await asyncio.sleep(_delay(attempt, response.headers.get("Retry-After")))
                continue
            raise _to_error(response)
        raise AssertionError("unreachable")

    async def iterate(
        self, path: str, query: Optional[Mapping[str, Any]] = None
    ) -> AsyncIterator[Any]:
        cursor = (query or {}).get("cursor")
        while True:
            page = await self.request(
                "GET", path, query={**(query or {}), "cursor": cursor}, retryable=True
            )
            for item in page["data"]:
                yield item
            if not page.get("has_more") or not page.get("next_cursor"):
                return
            cursor = page["next_cursor"]
