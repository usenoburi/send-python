from __future__ import annotations

from typing import Optional


class NoburiError(Exception):
    """Base class of every error this SDK raises."""

    def __init__(
        self,
        message: str,
        *,
        status: int = 0,
        type: str = "api_error",
        code: str = "unknown",
        param: Optional[str] = None,
        doc_url: Optional[str] = None,
        request_id: Optional[str] = None,
        retry_after: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        #: HTTP status, or 0 when the API was not reached.
        self.status = status
        #: Error type from the API (``validation_error``...), ``connection_error`` when unreachable.
        self.type = type
        self.code = code
        #: The request field at fault, for a validation error.
        self.param = param
        self.doc_url = doc_url
        #: ``X-Request-Id`` header, to quote when asking for help.
        self.request_id = request_id
        #: Seconds to wait before retrying, for a 429.
        self.retry_after = retry_after


class ApiError(NoburiError):
    pass


class AuthenticationError(ApiError):
    pass


class PermissionError(ApiError):  # noqa: A001 - mirrors the API error type
    pass


class NotFoundError(ApiError):
    pass


class IdempotencyError(ApiError):
    pass


class ValidationError(ApiError):
    pass


class InsufficientCreditsError(ApiError):
    pass


class RateLimitError(ApiError):
    pass


class ConnectionError(NoburiError):  # noqa: A001
    """The API could not be reached: network failure or timeout."""


class SignatureVerificationError(Exception):
    """A webhook signature did not match, or was too old."""


_BY_STATUS = {
    401: AuthenticationError,
    402: InsufficientCreditsError,
    403: PermissionError,
    404: NotFoundError,
    409: IdempotencyError,
    422: ValidationError,
    429: RateLimitError,
}


def error_for_status(status: int) -> type[ApiError]:
    return _BY_STATUS.get(status, ApiError)
