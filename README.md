# Noburi Send for Python

Python client for [Noburi Send](https://send.noburi.space), the transactional email API on your own isolated Amazon SES tenant. Sync and async, typed errors, retries, idempotency and webhook verification.

```bash
pip install noburi-send
```

Python 3.9 or later. The only dependency is [httpx](https://www.python-httpx.org).

## Send an email

```python
from noburi_send import NoburiSend

noburi = NoburiSend()  # reads NOBURI_SEND_API_KEY

email = noburi.emails.send({
    "from": "Acme <hello@acme.com>",
    "to": "jane@example.com",
    "subject": "Your receipt",
    "html": "<p>Thanks for your order.</p>",
})
print(email["id"])  # em_...
```

The API key (`ps_live_...` or `ps_test_...`) comes from the first argument, then `NOBURI_SEND_API_KEY`. Use the client on the server only.

An idempotency key is generated for every `send` and `batch`, so a retry after a network error never sends twice. Pass your own with `idempotency_key="order-42"`.

## Async

```python
from noburi_send import AsyncNoburiSend

async with AsyncNoburiSend() as noburi:
    await noburi.emails.send({...})
    async for email in noburi.emails.iter(limit=50):
        print(email["id"])
```

## Resources

| Resource    | Methods                                                                              |
| ----------- | ------------------------------------------------------------------------------------ |
| `emails`    | `send`, `batch`, `get`, `list`, `iter`, `reschedule`, `cancel`, `attachments`        |
| `domains`   | `create`, `get`, `list`, `iter`, `update`, `delete`, `verify`                        |
| `templates` | `create`, `get`, `list`, `iter`, `update`, `delete`, `publish`, `render`, `versions` |
| `webhooks`  | `create`, `get`, `list`, `iter`, `update`, `delete`, `rotate_secret`, `test`         |
| `files`     | `create`, `get`, `list`, `iter`, `delete`                                            |

`list()` returns one page (`data`, `has_more`, `next_cursor`). `iter()` walks every page. Responses are the API's JSON, unchanged.

## Errors

Every API error type has its own exception, all subclasses of `NoburiError`: `AuthenticationError`, `PermissionError`, `NotFoundError`, `IdempotencyError`, `ValidationError`, `InsufficientCreditsError` and `RateLimitError`. Each carries `status`, `code`, `param`, `doc_url`, `request_id` and, for a 429, `retry_after`. `ConnectionError` means the API could not be reached.

```python
from noburi_send import ValidationError

try:
    noburi.emails.send({...})
except ValidationError as error:
    print(error.param, error.code, error.request_id)
```

Requests are retried on a 429, a 5xx or a network error (twice by default, `max_retries=`), but only when it is safe: reads, and writes that carry an idempotency key.

## Webhooks

Pass the raw body exactly as received, before any JSON parsing:

```python
from noburi_send import webhooks, SignatureVerificationError

try:
    event = webhooks.construct_event(
        request.body, request.headers["X-PulseSend-Signature"], WEBHOOK_SECRET
    )
except SignatureVerificationError:
    return 400

if event["type"] == "email.bounced":
    ...
```

`webhooks.verify(...)` does the same check and returns a boolean. The tolerance is five minutes (`tolerance=` to change it).

## Documentation

Full guide: [docs.send.noburi.space](https://docs.send.noburi.space). MIT license.
