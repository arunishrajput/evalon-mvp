# ADR-004: ARQ for the async job queue

**Status:** Accepted

## Context

Evaluation work — cloning a repo, running static analysis, calling an LLM three times, generating embeddings, recomputing rankings, updating hackathon stats — has to run outside the request/response cycle, dispatched from the API and picked up by a separate worker process, with retries on transient failure. The candidates considered were ARQ, Celery, and RQ, all against a Redis-backed FastAPI app where the request path and the job functions both need to `await` database calls and HTTP calls to Ollama. Full comparison in `RESEARCH.md`.

## Decision

Use **ARQ**, with `WorkerSettings` of `max_jobs=3, job_timeout=900, retry_jobs=True, max_tries=3, keep_result=3600`, and a job chain: `submit → ingest_repository → run_evaluation → {generate_embeddings, recompute_rankings, update_hackathon_stats}`.

## Consequences

**Positive:**
- Every job function is a plain `async def`, sharing the exact same `await` idioms — database sessions, HTTP calls to Ollama — as the rest of the async codebase. No sync/async boundary to cross inside a job.
- Redis was already a hard dependency (SSE pub/sub, the model lock, the buffered event-replay list) — ARQ adds zero new infrastructure.
- Automatic retries (`max_tries=3`) give free resilience against transient failures (a momentary Redis blip, a dropped connection to Postgres mid-write) — but this made idempotency mandatory, not optional: every job's first act is a status check that returns early if the work already progressed (`02-ARCHITECTURE.md` §7's explicit warning, borne out in practice — this is CLAUDE.md trap #7).
- `job_timeout=900` (15 minutes) comfortably covers the slowest observed real evaluation (~45–75 seconds warm, up to several minutes on a cold model load) with wide margin.

**Negative:**
- ARQ's ecosystem is small compared to Celery's. No Flower-equivalent monitoring dashboard out of the box — this build's answer is `GET /admin/queue/status` (a hand-rolled endpoint reading `ZCARD` off the raw ARQ Redis queue key) and `make model-status`, both bespoke rather than a mature off-the-shelf tool.
- No broker choice beyond Redis — acceptable here since Redis is already required for other reasons, but a constraint Celery doesn't share (RabbitMQ, SQS, and others are all viable Celery backends).
- No built-in periodic task scheduling (Celery Beat's equivalent) — not needed by this build, but would need a separate mechanism if a future feature required one (e.g., a nightly hackathon-stats rollup independent of submission events).
- Two separate Docker containers (`backend` and `worker`) build from the same image but run as genuinely independent processes with independent writable layers — an easy trap during iterative development (a `docker cp` into just `backend` doesn't reach `worker`, and a job registered only in the freshly-patched container fails silently at dispatch time with no error surfaced to the API caller). Documented in `DEBUGGING_GUIDE.md` and `PROGRESS.md` §3 after being hit for real.
