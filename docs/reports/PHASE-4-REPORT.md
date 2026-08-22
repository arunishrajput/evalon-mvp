# Phase 4 — Auth + hackathons + criteria

**Completed:** 2026-08-22 · **Clock:** H9 · **Tag:** `demo-safe-4`

## What was built

`app/core/security.py` (bcrypt hash/verify, JWT create/decode via python-jose, `decode_token_from_query()` staged for Phase 5's SSE auth). `EvalonError` extended with a `status_code` and eight new API-layer subclasses. `app/core/rate_limit.py` (shared slowapi `Limiter`). `app/dependencies.py` — `get_current_user`, `require_admin`, `require_hackathon_owner`. Six new Pydantic v2 schema modules. `app/api/v1/auth.py` (register/login/me, rate-limited) and `app/api/v1/hackathons.py` (full CRUD, status-transition enforcement, criteria management, join, `/admin/hackathons`) — 288 lines, under the file cap. Four new exception handlers wired into `main.py`. `backend/tests/conftest.py` (per-test rolled-back-transaction isolation) and 14 tests. `scripts/smoke_api.sh`.

## Architectural decisions made

Registration accepts a self-declared `role` (admin/participant, default participant) — the simplest mechanism for creating an organizer account with no invite/approval flow in the MVP. Criteria weight-sum validation (±0.001 of 1.0) enforced only on the bulk-replace endpoint, not single-add, so a criteria set can be built up incrementally. `require_hackathon_owner` grants access to either the specific hackathon's owner or any global-`admin`-role user, since this MVP has no staff/judge role below admin.

## Deviations from plan and why

Two real crashes, root-caused and fixed: (1) `from __future__ import annotations` combined with slowapi's `@limiter.limit()` decorator made FastAPI misclassify request-body models as query parameters, crashing OpenAPI generation — fixed by dropping that import in `auth.py` only. (2) `hackathons.updated_at`'s server-side `onupdate` left that attribute expired after any UPDATE; refreshing only `criteria` post-commit crashed Pydantic's synchronous serialization with `MissingGreenlet` — fixed by refreshing the whole object. Test isolation uses a dedicated `NullPool` engine, not the app's pooled engine, since a pooled asyncpg connection handed across pytest-asyncio's per-test event loops crashes. Used a hand-rolled email regex instead of Pydantic's `EmailStr` to avoid an undeclared dependency (`email-validator` isn't installed).

## Known issues / technical debt introduced

None new. Refresh-token rotation remains cut per Phase 0/1's `FUTURE_SCOPE.md` entry; this phase implements the one-long-lived-token design it describes.

## Testing results

```
$ pytest tests/test_api/ -v
14 passed   (register/login/me, wrong-password, duplicate-email, no-leaked-hashed_password,
             participant-blocked-from-create, non-owner-blocked-from-edit,
             weight-sum-rejected-with-actual-sum, invalid-status-transition-rejected, double-join-409)

$ pytest -v   # full suite, Phase 3+4
20 passed
```
`./scripts/smoke_api.sh` clean end to end against the live seeded stack. Manual curl coverage of every remaining endpoint (PATCH, DELETE + cascade, pagination, nested participant/user). The `{detail, error_code}` error-shape guarantee verified against FastAPI's own defaults (422 validation, 404 unmatched route, 405 wrong method), not just our own raises.

## What to build next

Phase 5 (event bus + SSE + ARQ): `decode_token_from_query()` is already staged for SSE's `?token=` auth pattern, don't reinvent it. `require_hackathon_owner` treats any `admin`-role user as authorized on any hackathon — intentional, keep in mind for any future stricter per-hackathon staff concept.
