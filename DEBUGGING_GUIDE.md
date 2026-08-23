# Debugging Guide

Real failure modes hit during the build, with the actual log lines they produce and how to recover. Structured JSON logs (`structlog`) are written by both `backend` and `worker` — `docker compose logs -f backend worker` shows both interleaved.

## Stuck model lock

`ModelQueueManager`'s Redis lock (`evalon:model:lock` / `evalon:model:embed_lock`) carries a holder token and a 600s TTL, released in a `finally` block on every code path. If something still leaves it stuck — a crashed worker process that somehow escapes that `finally` — every subsequent evaluation and mentor message queues forever behind a lock nobody holds.

**Check first, don't assume:**
```bash
make model-status
```
```json
{
  "reachable": true,
  "current": "qwen2.5-coder:7b",
  "holder": "a1b2c3d4-...",
  "queue_depth": 2,
  "eta_seconds": 14.0
}
```
If `holder` is non-null and hasn't changed across several calls a few minutes apart, it's genuinely stuck. Force-release it:
```bash
make model-unlock
```
This runs `redis-cli DEL evalon:model:lock evalon:model:embed_lock evalon:model:current evalon:model:waiting` directly — see `Makefile`. Then retry any submission that was stuck at `evaluating`:
```bash
curl -X POST localhost:8000/api/v1/evaluations/{submission_id}/retry -H "Authorization: Bearer <admin-jwt>"
```
`retry_evaluation` resets the submission to `pending` and re-enqueues `ingest_repository` from scratch — not a resume from wherever it failed, because `cleanup_node` already removed the clone directory by the time a submission reaches `failed`. There's nothing on disk to resume from; a full re-clone is the only consistent restart point.

## What "degraded" means and how to recover

A `degraded` evaluation is not a failure — it means **at least one agent abstained** (lock timeout, malformed response after one retry, or an unexpected exception caught by `BaseEvaluator.safe_evaluate`), and that agent's criterion fell back to the deterministic static-analysis formula in `ARCHITECTURE.md` instead of an AI-derived score. The evaluation still completes with a real `final_score` and real evidence on every criterion — this is invariant I3, not a bug.

To find out *why* an agent abstained, look at `agent_results.abstain_reason` for that agent, or grep the worker log around the evaluation's timeframe:
```
agent_invalid_response_retrying  agent_id=code_quality  error=...   <- first bad response, retrying once
agent_unexpected_error_on_retry  agent_id=code_quality  error=...   <- second attempt also failed -> abstain
```
or, for a lock timeout specifically:
```
model_lock_unavailable  submission_id=...  error=...
```
If it's happening on every submission rather than occasionally, that's not normal degradation — check `make model-status` for a stuck lock (above) or Ollama reachability (below) first.

To retry a `failed` submission (every agent abstained, not just one — this crosses from `degraded` into `failed`), same endpoint as above:
```bash
POST /api/v1/evaluations/{submission_id}/retry
```

## Inspecting ARQ job status

Jobs are dispatched by the API and picked up by the `worker` container — they're never in the same process, so "it's not working" always means "check both sides."

**Queue depth** (is anything actually waiting?):
```bash
curl -s localhost:8000/api/v1/admin/queue/status | jq
```
Reads `ZCARD` directly off the real ARQ Redis queue key — `queue_depth: 0` at rest is normal; non-zero only while jobs are genuinely in flight.

**Worker log for a specific job** — every job logs its own start/skip/finish. A skipped job (idempotency guard tripped by an ARQ retry) looks like:
```
run_evaluation_submission_missing  submission_id=...     <- guard: submission gone, bail out
```
A normal successful chain looks like:
```
agent_started   repo_understanding  submission_id=... ts=...
agent_finished  ... duration=16.5s
agent_started   code_quality        ...   <- starts only after repo_understanding finished (I1)
...
rankings_recomputed     hackathon_id=...  pool_size=3
hackathon_stats_updated hackathon_id=...  total_submissions=3
generate_embeddings_complete  submission_id=...  chunks_stored=22
```
Two separate agent timestamps overlapping (agent 2's `agent_started` before agent 1's `agent_finished`) would mean invariant I1 is broken — this should never happen; if it does, it's a real bug in `orchestration/graph.py`'s lock handling, not a transient issue.

**If a job never seems to start:** confirm `worker.py` actually registered it. `docker cp`-ing code into just the `backend` container during iterative development does **not** update `worker` — they're independent containers from the same image with independent writable layers. A job registered only in a freshly-patched `backend` fails silently at dispatch with `function 'X' not found` in the *worker* log, and no error surfaces to the API caller. Rebuild both: `docker compose build backend worker && docker compose up -d`.

## Reading pipeline logs end to end

Follow one submission through its whole lifecycle:
```bash
docker compose logs worker | grep <submission_id>
```
Expected stage order (see `ARCHITECTURE.md`'s sequence diagram): clone → file processing → static analysis → (status=evaluating) → 3x agent_started/agent_finished pairs, strictly sequential → aggregate → comparative → save → cleanup → the three chained jobs (embeddings, rankings, stats).

## Testing a single agent in isolation

Every agent subclasses `BaseEvaluator` and is independently testable without touching Ollama, using `LLM_PROVIDER=fake`:
```bash
docker compose exec backend pytest tests/test_agents/ -v -k code_quality
```
To exercise one agent against **real** Ollama without running the whole pipeline, drop into a shell and call it directly:
```bash
docker compose exec backend python -c "
import asyncio
from app.agents.code_quality import CodeQualityAgent
from app.agents.llm_provider import LLMProvider
# build or fetch a RepoContext, then:
agent = CodeQualityAgent(LLMProvider())
result = asyncio.run(agent.safe_evaluate(repo_context))
print(result.model_dump_json(indent=2))
"
```
`safe_evaluate()` is the entry point every agent node calls — it's the one that guarantees an `AgentResult` on every path (never a raised exception), so testing through it (not the bare `_build_prompt`/`_parse_result` methods) is what actually proves the resilience contract.

## Adding a new evaluator agent

1. Subclass `BaseEvaluator` (`backend/app/agents/base.py`) in a new file under `backend/app/agents/`, e.g. `security.py`.
2. Set a unique `agent_id` class attribute — this string is what a `criteria.agent_id` column value must match for the aggregator to route a criterion to this agent.
3. Implement `_build_prompt(self, repo_context: RepoContext, **kwargs) -> tuple[str, str]` (system prompt, user prompt) — read `code_quality.py` above for the pattern: pull whichever `StaticAnalysisReport` fields are relevant, render a Jinja2 template from `agents/prompts/`, return both strings. **Never pass raw, unanalyzed source as the primary signal** — that violates the "AI explains, deterministic tools measure" thesis (CLAUDE.md P1).
4. Implement `_parse_result(self, data: dict) -> AgentResult` — construct an `AgentResult` from the parsed JSON response, including a non-empty `evidence: list[EvidenceItem]`. `safe_evaluate()` (inherited, don't override) handles retry-once-on-malformed-JSON and abstention on every failure path for you.
5. Register the node in `backend/app/orchestration/nodes.py` and add it to the linear chain in `backend/app/orchestration/graph.py` — it must run **inside** the same lock-held span as the other agents (between `acquire_model_lock` and `release_model_lock`), never its own separate lock acquisition.
6. Add a matching `criteria.agent_id` value when creating a hackathon's criteria (or in `scripts/seed.py`) so the aggregator has something to route to. An unmapped `agent_id` logs `agent_result_unmapped_criterion` and silently skips persisting that agent's row — check this log line first if a new agent's results never appear.
7. Write tests under `tests/test_agents/` against `LLM_PROVIDER=fake` first (fast, deterministic), matching the coverage pattern in `test_agents/test_code_quality.py`: valid path, malformed-JSON retry, timeout abstention, and a deliberately injected exception to prove the pipeline still reaches `cleanup_node`.

## Verifying Ollama is running correctly

```bash
curl -s localhost:11434/api/version                 # native, from the host
ollama list                                          # confirms both models pulled
docker run --rm curlimages/curl -s http://host.docker.internal:11434/api/version   # confirms container reachability
curl -s localhost:8000/api/v1/health | jq            # {"ollama": true, ...} — the actual gate the app checks
```
If the health check shows `ollama: false` but the two curls above succeed, the backend container's `OLLAMA_BASE_URL` env var is misconfigured — check `.env` against `.env.example`.

## Diagnosing OOM

Two large models loaded simultaneously is exactly what `ModelQueueManager` exists to prevent (ADR-006) — if you're seeing OOM, something is bypassing it.
```bash
docker stats --no-stream                              # container-level memory (Postgres/Redis/API — not Ollama, which is native)
ollama ps                                              # native Ollama's own loaded-model list, from the host
```
`ollama ps` should show **at most one** entry under `EMBED_COEXIST=false`, or at most two (the small embedding model alongside the inference model) under `EMBED_COEXIST=true` — never two large models. If you see more, grep for a stray `httpx` call to Ollama outside `app/core/model_queue.py` and `app/agents/llm_provider.py` — those two files are the only ones permitted to call Ollama directly:
```bash
grep -rln "import httpx" backend/app/ | grep -v -E "model_queue.py|llm_provider.py|health.py"
```
(`health.py` is a permitted third file — it only ever calls `/api/version`, never generation or embedding.)

## Database debugging queries

```sql
-- Everything about one submission's pipeline state
SELECT id, status, degraded, degraded_reason, attempt,
       clone_completed_at, analysis_completed_at, evaluation_completed_at
FROM submissions WHERE id = '<uuid>';

-- Its evaluation and which agents completed vs. abstained
SELECT status, final_score, agents_completed, agents_abstained
FROM evaluations WHERE submission_id = '<uuid>';

-- Per-agent detail, including whether a score was AI-derived or fallback
SELECT agent_id, score_raw, confidence, abstained, abstain_reason, fallback_used
FROM agent_results ar
JOIN evaluations e ON e.id = ar.evaluation_id
WHERE e.submission_id = '<uuid>';

-- Is a hackathon's criteria weights sane? (must sum to 1.0)
SELECT hackathon_id, sum(weight) FROM criteria GROUP BY hackathon_id HAVING sum(weight) != 1.0;

-- Ranking pool for a hackathon, and whether it's been finalized
SELECT r.rank, r.normalized_score, r.finalized, s.repo_name
FROM rankings r JOIN submissions s ON s.id = r.submission_id
WHERE r.hackathon_id = '<uuid>' ORDER BY r.rank;

-- Confirm repo_embeddings never crosses a submission boundary for a given chunk
SELECT submission_id, chunk_type, count(*) FROM repo_embeddings
WHERE submission_id = '<uuid>' GROUP BY submission_id, chunk_type;
```

## SSE stream shows nothing / stops updating

```bash
curl -N "http://localhost:8000/api/v1/submissions/{id}/status?token=<jwt>"
```

- **Nothing at all, connection refused, or the frontend's `EventSource` never opens:** wrong origin — the frontend must hit the backend directly (`NEXT_PUBLIC_API_BASE_URL`, `frontend/src/lib/api.ts` / `hooks/useEvaluationStream.ts`), never through a Next.js dev-server rewrite, which buffers streaming responses (CLAUDE.md §9 trap 11).
- **401-shaped JSON instead of a stream, or a bare unreadable 401:** the `?token=` query param is missing, expired, or malformed — `EventSource` can't set an `Authorization` header, so `decode_token_from_query` (`app/core/security.py`) reading `?token=` is the *only* auth path for these routes. A missing/invalid token still returns `HTTP 200` with an `event: error` body (never a bare 401 `EventSource` can't read) — see CLAUDE.md §9 trap 5.
- **Stream connects but never emits anything for an old submission:** the Redis event list has a 2-hour TTL (`_BUFFER_TTL_SECONDS` in `app/core/events.py`) and caps at 200 buffered events (`_BUFFER_MAX_LEN`) — a submission finished more than 2 hours ago, or one with an unusually long event history, has nothing left to replay past that window. Expected for old data, not a bug.
- **Reconnecting after a refresh replays duplicate events:** shouldn't happen — `EventBus.publish_event` assigns a monotonic `seq` per channel, and the replay-before-subscribe ordering in `app/core/events.py` is exactly what Phase 5's tests (`tests/test_core/test_events.py`) exist to guard. If you see duplicates, that's a real regression, not expected behavior.
- **Stream drops and doesn't reconnect:** confirm you're testing the actual frontend hook (`useEvaluationStream`/`useDashboardStream`), not a bare `curl -N`, which doesn't reconnect on its own — the frontend's exponential backoff is client-side behavior, not a server guarantee. The `ReconnectingStrip` component (`components/degradation/ReconnectingStrip.tsx`) is what surfaces a live reconnect attempt in the UI.

## Common failure modes quick reference

| Symptom | Real log line | Cause | Fix |
|---|---|---|---|
| Postgres auth fails right after `make up` | `InvalidPasswordError` | Stale Docker volume from an unrelated project reusing the same Compose project name | Confirm `COMPOSE_PROJECT_NAME=evalon-mvp` is in `.env`, not just `.env.example` |
| `pytest` finds nothing to collect | `ERROR: file or directory not found: tests/...` | `backend/tests/` changes not baked into the image yet | `docker compose up -d --build backend worker` |
| A new job never runs, no error anywhere visible | `function 'X' not found` (worker log only) | Job registered in `backend` but not `worker` after a `docker cp`-only iteration | Rebuild both containers, not just one |
| A submission is stuck at `evaluating` | `model_lock_unavailable` repeating, or none at all | Stuck Redis lock | `make model-unlock`, then retry |
| A criterion's score never appears for a hackathon | `agent_result_unmapped_criterion` | `criteria.agent_id` doesn't match any registered agent's `agent_id` | Fix the criterion's `agent_id` value |
| `evaluations.final_score` is null | Should never happen — this is the I3 invariant | A real bug if seen; check `aggregate_evaluation`'s fallback routing | File it, don't work around it |
