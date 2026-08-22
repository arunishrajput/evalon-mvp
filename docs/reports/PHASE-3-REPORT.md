# Phase 3 — Model queue + LLM provider

**Completed:** 2026-08-22 · **Clock:** H7 · **Tag:** `demo-safe-3`

## What was built

`app/core/exceptions.py` (`EvalonError` base + `ModelUnavailableError`, `RepositoryTooLargeError`, `CloneFailedError`, `EvaluationFailedError`). `app/core/model_queue.py` — `ModelQueueManager` with Redis-backed `inference_lock`/`embedding_lock` async context managers (`SET NX PX` holder token, `WATCH`/`MULTI` compare-and-delete release, a priority zset so only the highest-priority waiter attempts acquisition), `health_check()`, and a `_evict()` helper for the `EMBED_COEXIST=false` path. `app/agents/llm_provider.py` — `LLMProvider` (real Ollama calls, assumes the caller holds the lock) and `FakeLLMProvider` (deterministic hash-keyed JSON fixtures, warning-logged on every call). `GET /api/v1/admin/model/status`. `backend/tests/test_core/test_model_queue.py` (6 tests, fakeredis-backed). Real `Makefile` `test`/`model-status`/`model-unlock` targets.

## Architectural decisions made

Split which module calls which Ollama endpoint: `model_queue.py` owns `/api/ps` and eviction-only `/api/generate` calls (`keep_alive:0`, never real generation); `llm_provider.py` owns real generation/embedding calls. The `_acquire()` priority ordering uses a Redis zset (`score = priority × 10^13 + arrival_ms`) with only the rank-0 waiter attempting `SET NX` — plain polling-with-backoff can't respect priority since whoever's poll happens to land first wins regardless of priority; self-throttling gives deterministic ordering while true mutual exclusion still comes from `SET NX` itself. Full `EMBED_COEXIST=false` evict-then-load path implemented even though this 24GB host never exercises it, since the build plan marks it mandatory.

## Deviations from plan and why

Removed `tests/` from `backend/.dockerignore` (it was blocking the whole test directory from reaching the image). Added `backend/pytest.ini` (`pythonpath = .`, `asyncio_mode = auto`) — without it, pytest's rootdir insertion broke `from app...` imports inside the container. Neither was in the phase's literal scope but both were required for `pytest` to run at all.

## Known issues / technical debt introduced

None — no `TODO(evalon):` placeholders introduced this phase.

## Testing results

```
$ pytest tests/test_core/ -v
6 passed  (acquire/release, second-acquirer-blocks-then-succeeds, timeout->ModelUnavailableError,
           foreign-token release rejected, priority ordering, three-way serialization no overlap)

$ make model-status   # real live data: reachable:true, both models present
```
A genuine two-OS-process test against the real Redis lock: process B requested at `07:54:21` while A held the lock, and only acquired at `07:54:23`, immediately after A's release. `LLMProvider.generate()`/`.embed()` verified end-to-end against live Ollama (valid JSON, 768-dim embedding vector). `keep_alive:0` eviction confirmed against live Ollama (`done_reason: "unload"`, `/api/ps` empty afterward).

## What to build next

Phase 4 (auth + hackathons + criteria): `admin.py`'s `/model/status` endpoint has no auth guard yet — correct sequencing, Phase 4 owns auth, not an oversight. `get_model_queue_manager()`/`get_llm_provider()` are both `@lru_cache`d process-wide singletons — never construct `ModelQueueManager`/`LLMProvider` directly outside tests. Any new module needing Ollama must go through `LLMProvider` or `ModelQueueManager`, never import `httpx` directly for it.
