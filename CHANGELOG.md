# Changelog

## 0.1.0

- Sync (`NoburiSend`) and async (`AsyncNoburiSend`) clients for emails, domains, templates, webhooks and files, with pagination, retries and idempotency.
- Typed errors, one per API error type, with `code`, `param`, `doc_url`, `request_id` and `retry_after`.
- `noburi_send.webhooks`: `construct_event` and `verify`.
