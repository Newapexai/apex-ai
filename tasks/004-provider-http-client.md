# 004 — Provider HTTP client

**Status:** done
**Phase:** Data layer
**Depends on:** 002

## Objective

Give every provider one well-behaved HTTP client.

## Technical requirements

- Token-bucket limit per minute plus an optional daily budget
- Retry with backoff on 5xx and timeouts, honour `Retry-After` on 429
- Circuit breaker with growing cool-down

## Files affected

- `backend/apex/net/client.py`

## Implementation details

- `ProviderClient.get_json/get_text/get_bytes` raise `ProviderError` subclasses only.
- Health records last success, last error, latency, calls today and circuit state for the API status page.
- Keys are added as headers or parameters at send time and removed from error messages.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- No provider can be called above its budget
- A dead provider is skipped quickly instead of slowing the page

## Test cases

- 429 with `Retry-After`
- Circuit opens after three failures and half-opens later
- Daily budget is enforced and survives a restart

## Completion checklist

- [x] No provider can be called above its budget
- [x] A dead provider is skipped quickly instead of slowing the page
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
