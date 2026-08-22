# Phase 5 — Event bus + SSE + ARQ

**Completed:** 2026-08-22 · **Clock:** H10.5 · **Tag:** `demo-safe-5`

## What was built

`app/core/events.py` — `EventBus` (Redis-backed `publish_event`/`subscribe`: RPUSH + LTRIM 200 + EXPIRE 2h + PUBLISH, monotonic per-channel `seq` and ISO timestamp injected into every event, replay-list-then-pub/sub with `seq`-based dedup). `app/jobs/queue.py` (API-side ARQ pool). `app/jobs/tasks.py` — `demo_progress_job`, a dev-only job publishing three progress events, replacing the Phase 1 `_noop`. `app/jobs/worker.py` — the real `WorkerSettings` (`job_timeout=900, retry_jobs=True, max_tries=3, keep_result=3600`). `app/api/v1/stream.py` — the real `GET /submissions/{id}/status?token=` SSE endpoint. `app/api/v1/dev.py` — dev-only emit/stream/trigger routes guarded by new `settings.debug`. `backend/tests/test_core/test_events.py` (4 tests).

## Architectural decisions made

`EventBus.subscribe` subscribes to Redis pub/sub **before** reading the replay list, then dedupes live messages against the replay's last `seq` — reading the list first would leave a gap where an event published in between is lost entirely; subscribing first means a possible double-delivery that `seq` dedup (needed anyway for reconnects) collapses for free. `seq`/timestamp injection standardized across every event type, not just `progress`, since reconnect-dedup applies equally to terminal events.

## Deviations from plan and why

Added `settings.debug` (default `True`) beyond the phase's literal scope — the dev emitter needed a guard that didn't exist yet. Changed the dev-emit endpoint's body parsing from a typed parameter to raw `Request.json()` after the literal gate curl command (no `Content-Type` header) 422'd against FastAPI's normal typed-body parsing.

## Known issues / technical debt introduced

`demo_progress_job` is intentionally dev-only (`TODO(evalon):`-marked) — Phase 6+ replaces it with the real ingestion/evaluation jobs and it's deleted then.

## Testing results

```
$ pytest tests/test_core/test_events.py -v
4 passed   (monotonic seq per channel, replay-before-subscribe delivers full backlog in order,
            LTRIM caps buffer at 200, late subscriber gets buffered + live event with no duplication)

$ pytest -v   # full suite, Phase 3-5
24 passed
```
The literal gate curl dance: a stream connected first received a live emit from a second terminal; reconnecting the first terminal afterward replayed the identical event from the top. The ARQ job end to end: worker log showed pickup/finish, and a stream connected to that channel received all 3 events — worker and API never sharing a process. The real auth-gated endpoint rejected a missing token as `HTTP 200` + `event: error` in the body (never a bare 401), and accepted a real seeded-admin JWT.

## What to build next

Phase 6 (submissions + ingestion): should publish onto `evalon:progress:{submission_id}` using `get_event_bus().publish_event(...)` directly and must follow the idempotency guard (check `submission.status` first, return early if already progressed) before writing anything, since ARQ retries are on. `stream.py` has no ownership check yet — deferred, not resolved.
