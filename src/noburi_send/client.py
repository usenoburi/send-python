from __future__ import annotations

from typing import Any, Optional

import httpx

from ._http import AsyncHttp, SyncHttp, _Config
from .resources import Domains, Emails, Files, Templates, Webhooks


class _Base:
    def __init__(self, http: Any) -> None:
        self.emails = Emails(http)
        self.domains = Domains(http)
        self.templates = Templates(http)
        self.webhooks = Webhooks(http)
        self.files = Files(http)


class NoburiSend(_Base):
    """Synchronous client.

    >>> noburi = NoburiSend("ps_live_...")
    >>> noburi.emails.send({"from": "Acme <hello@acme.com>", "to": "jane@example.com",
    ...                     "subject": "Hi", "html": "<p>Hi</p>"})
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._http = SyncHttp(_Config(api_key, base_url, timeout, max_retries), http_client)
        super().__init__(self._http)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "NoburiSend":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


class AsyncNoburiSend(_Base):
    """Asynchronous client: every call is awaited, ``iter()`` is an async generator.

    >>> async with AsyncNoburiSend("ps_live_...") as noburi:
    ...     await noburi.emails.send({...})
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._http = AsyncHttp(_Config(api_key, base_url, timeout, max_retries), http_client)
        super().__init__(self._http)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "AsyncNoburiSend":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()
