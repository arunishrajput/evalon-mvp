# EVALON — Architecture

**Version:** 3.0 · Corrections from `00-START-HERE.md` applied throughout. Sections 5.1–5.4 specify the data model, report schema, and mentor prompt in full — they are the build source of truth, with no external dependency.

---

## 1. System shape

```
┌───────────────┐        HTTP/JSON + SSE        ┌──────────────────┐
│  Next.js 14   │ ────────────────────────────► │  FastAPI (API)   │
│  App Router   │ ◄──────────────────────────── │  async, JWT      │
└───────────────┘                                └────────┬─────────┘
                                                          │ enqueue
                                                          ▼
                                       ┌──────────────────────────────┐
                                       │  Redis 7                      │
                                       │  • ARQ job queue              │
                                       │  • pub/sub: SSE fan-out       │
                                       │  • list: SSE replay (2h TTL)  │
                                       │  • model lock + queue depth   │
                                       └────────┬─────────────────────┘
                                                │ consume
                                                ▼
                                       ┌──────────────────────────────┐
                                       │  ARQ Worker (max_jobs=3)      │
                                       │  ingestion → analysis →       │
                                       │  LangGraph → scoring →        │
                                       │  ranking → stats              │
                                       └───┬──────────────────┬────────┘
                                           │                  │
                    ┌──────────────────────▼──┐   ┌───────────▼───────────────┐
                    │ PostgreSQL 16 + pgvector │   │ Ollama — NATIVE ON HOST   │
                    │ pgvector/pgvector:pg16   │   │ host.docker.internal:11434│
                    └──────────────────────────┘   │ qwen2.5-coder:7b          │
                                                    │ nomic-embed-text          │
                                                    └───────────────────────────┘
```

**Containers:** `postgres`, `redis`, `backend`, `worker`, `frontend`. That's five, not seven — Ollama is a host process and nginx is cut.

**Why Ollama is outside Docker:** Docker Desktop for macOS runs a Linux VM with no Metal passthrough. A 7B model inside it is CPU-only. Native Ollama uses Metal and is 5–15× faster. The compose file keeps a commented Ollama service for Linux/NVIDIA users where GPU passthrough does work.

---

## 2. The three invariants

Everything else is negotiable. These are not.

### I1 — One inference at a time, always
`ModelQueueManager` holds a Redis lock. Nothing calls Ollama except through `LLMProvider`, which never calls Ollama without the lock. The evaluation pipeline acquires **once** before agent 1 and releases **once** after agent 3 — not per agent. Every acquisition has a timeout. Every release is in a `finally`.

### I2 — No exception escapes an agent node
Every agent node is wrapped. `ModelUnavailableError`, `asyncio.TimeoutError`, and bare `Exception` all produce an abstained `AgentResult` with `fallback_used=True` and a human-readable reason. The graph always reaches `cleanup_node`.

### I3 — A score without evidence is a bug
Aggregation refuses to emit a criterion score with an empty evidence array. When an agent abstains, the deterministic fallback produces both a score **and** its evidence, derived from `StaticAnalysisReport`.

---

## 3. ModelQueueManager

```
Redis keys
  evalon:model:lock         SET NX PX  — holder token, 600s TTL
  evalon:model:current      current loaded model name
  evalon:model:waiting      sorted set, score = priority, for queue depth + ETA
```

**Priorities:** P0 evaluation agents · P1 report generation · P2 embeddings · P3 chatbot.

**Interface** (`app/core/model_queue.py`):

```python
INFERENCE_MODEL = "qwen2.5-coder:7b"
EMBEDDING_MODEL = "nomic-embed-text"

async def inference_lock(requester_id, priority=2, timeout=300) -> AsyncContextManager
async def embedding_lock(requester_id, timeout=120) -> AsyncContextManager
async def health_check() -> dict
```

**Coexistence rule (delta from spec):** `nomic-embed-text` is 274MB. Evicting a 4.5GB inference model to make room for it costs a 30–60s reload for no benefit on ≥16GB machines. With `EMBED_COEXIST=true` (default), the embedding lock does **not** unload the inference model — it only serializes embedding calls against each other. Set it `false` on <16GB and the original evict-then-load behaviour returns. The safety property (never two *large* models) holds either way.

**Lock timeout is not an error.** It raises `ModelUnavailableError`, which the graph converts into abstention. The UI shows amber, never red.

**Stuck lock recovery:** lock carries a holder token and TTL. `make model-unlock` deletes the key. Document this in `DEBUGGING_GUIDE.md` — you will need it at 3am.

---

## 4. Evaluation pipeline

### Stages
```
0  validate      URL regex + GitHub existence + dedupe + hackathon active
1  ingest        shallow clone (depth=1) → 50MB / 5000 files / 120s caps
2  process       file tree, language detection, deps, README score, tech_stack
3  analyse       radon (Python) + heuristics (all langs) + semgrep (optional)
4  evaluate      LangGraph, sequential, lock held across agents 1–3
5  aggregate     weighted score, deterministic fallback for abstentions
6  report        structured JSON report
7  embed         separate job, embedding lock
8  rank + stats  percentiles, histogram, tech frequency, top-5
```

### The graph

```
START
  → build_context
  → acquire_model_lock          [P0]
  → repo_understanding          ─┐
  → code_quality                 ├ lock held, sequential, 90s each
  → innovation                  ─┘
  → release_model_lock          [always runs — finally semantics]
  → aggregate
  → generate_report
  → comparative                 [no LLM — pure SQL + arithmetic]
  → save_results
  → cleanup                     [rm -rf clone dir, verified]
→ END
```

**Why sequential:** parallel branches mean concurrent Ollama calls, which means duplicate model loads, which means OOM. Sequential costs almost nothing because inference dominates every branch anyway. This is ADR-006.

**LangGraph escape hatch:** if the graph fights you for more than 20 minutes, implement the identical node sequence as a plain `async def run_pipeline()` chain. The node signatures are already `(state) -> state`, so the swap is mechanical. Record it honestly in the ADR — "we chose the simpler orchestration for a single linear path" is a better answer than a half-working graph.

### Static-analysis-only fallback

When an agent abstains, its criterion score is computed deterministically. **Publish this formula in `ARCHITECTURE.md` and cite it in the UI** — an auditable formula is a feature, not an admission.

```
complexity_score  = clamp(100 - 4 × (functions with CC > 10), 0, 100)   → 30%
modularity_score  = f(avg file length, dir depth, file count balance)   → 25%
docs_score        = 60 × docstring_ratio + 40 × (readme_score / 100)    → 20%
error_handling    = clamp(100 × (try blocks / risky call sites), 0, 100)→ 15%
antipattern_score = clamp(100 - 10 × semgrep findings, 0, 100)          → 10%
```

Each component emits its own evidence string, so a fallback score is *still* evidence-backed. That satisfies I3.

---

## 5. Data model

Twelve tables, **transcribed from `07-SPEC-ORIGINAL.md` §5** with the deltas below applied. This section is what Phase 2 builds from — it is the reconciled version, and where it disagrees with the original spec, this document wins.

**Deltas applied to the original schema** *(three, all deliberate)*:

| # | Change | Reason |
|---|---|---|
| D1 | `repo_embeddings.metadata` → `chunk_metadata` | `metadata` is reserved on SQLAlchemy declarative classes and raises at import time. |
| D2 | `submissions` UNIQUE`(hackathon_id, user_id)` → partial unique over non-failed rows, plus an `attempt` counter | Lets you resubmit during the demo without a database reset. |
| D3 | Postgres enums declared by hand in the first migration | Alembic autogenerate handles enum types badly. Declare once, never autogenerate them. |

**Conventions:** UUID primary keys · all timestamps `timestamptz`, stored UTC · `created_at` defaults to `now()` · foreign keys `ON DELETE CASCADE` unless noted.

### 5.1 Tables

**`users`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `email` | VARCHAR(255) UNIQUE NOT NULL | |
| `hashed_password` | VARCHAR(255) NOT NULL | bcrypt. **Never in a response model.** |
| `full_name` | VARCHAR(255) | |
| `role` | ENUM(`admin`, `participant`) NOT NULL DEFAULT `participant` | |
| `is_active` | BOOLEAN DEFAULT TRUE | |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

**`hackathons`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `title` | VARCHAR(255) NOT NULL | |
| `description` | TEXT | |
| `admin_id` | UUID FK → users.id | the owning organizer |
| `status` | ENUM(`draft`, `active`, `evaluating`, `finalized`) DEFAULT `draft` | |
| `start_date`, `end_date` | TIMESTAMPTZ | |
| `max_submissions` | INTEGER DEFAULT 100 | |
| `settings` | JSONB DEFAULT `'{}'` | see below |
| `created_at`, `updated_at` | TIMESTAMPTZ | |

```jsonc
// hackathons.settings
{
  "allow_private_repos": false,        // always false in MVP — private repos are cut
  "max_repo_size_mb": 50,
  "evaluation_mode": "standard",
  "show_rankings_before_finalization": false
}
```

> **Finalization does not live here.** `finalized`, `finalized_at`, and `finalized_by` are columns on `rankings`. `hackathons.status = 'finalized'` is the coarse state; the rankings rows carry the audit trail.

**`hackathon_participants`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `hackathon_id`, `user_id` | UUID FKs | **UNIQUE together** |
| `joined_at` | TIMESTAMPTZ | |

**`criteria`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `hackathon_id` | UUID FK → hackathons.id | |
| `name` | VARCHAR(255) NOT NULL | |
| `description` | TEXT | |
| `weight` | DECIMAL(4,3) NOT NULL | 0.000–1.000; **must sum to 1.0 per hackathon** |
| `agent_id` | VARCHAR(100) | maps to the agent registry key; NULL falls back to the aggregate score |
| `display_order` | INTEGER DEFAULT 0 | |
| `created_at` | TIMESTAMPTZ | |

**`submissions`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `hackathon_id`, `user_id` | UUID FKs | |
| `repo_url` | VARCHAR(500) NOT NULL | |
| `repo_name` | VARCHAR(255) | |
| `repo_description` | TEXT | from the GitHub API or README |
| `tech_stack` | JSONB DEFAULT `'[]'` | list of strings, for dashboard aggregation |
| `status` | ENUM(`pending`, `cloning`, `analyzing`, `evaluating`, `completed`, `failed`) DEFAULT `pending` | **no `processing`, no `degraded`** — degradation is the boolean below |
| `error_message` | TEXT | human-readable, safe to display |
| `degraded` | BOOLEAN DEFAULT FALSE | true if any agent abstained or fell back |
| `degraded_reason` | TEXT | human-readable explanation |
| `attempt` | INTEGER DEFAULT 1 | **delta D2** |
| `submitted_at` | TIMESTAMPTZ | |
| `clone_completed_at` | TIMESTAMPTZ | |
| `analysis_completed_at` | TIMESTAMPTZ | |
| `evaluation_completed_at` | TIMESTAMPTZ | |

> **Status walk:** `pending` → `cloning` (Phase 6 ingestion) → `analyzing` (Phase 6 file processing *and* Phase 7 static analysis both sit here) → `evaluating` (Phase 8 agents) → `completed` or `failed`. A degraded run still ends `completed`, with `degraded = true`.
>
> **Delta D2:** replace the spec's plain `UNIQUE(hackathon_id, user_id)` with a partial unique index — `UNIQUE(hackathon_id, user_id) WHERE status <> 'failed'` — plus the `attempt` counter.

**`evaluations`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `submission_id` | UUID FK UNIQUE | one evaluation per submission |
| `hackathon_id` | UUID FK | denormalized, for dashboard aggregation |
| `status` | ENUM(`pending`, `running`, `completed`, `failed`, `degraded`) DEFAULT `pending` | |
| `final_score` | DECIMAL(6,3) | **non-null whenever status is `degraded`** |
| `report` | JSONB | see §5.3 |
| `agents_completed` | JSONB DEFAULT `'[]'` | list of agent_ids that completed |
| `agents_abstained` | JSONB DEFAULT `'[]'` | list of agent_ids that abstained |
| `model_versions` | JSONB | |
| `started_at`, `completed_at` | TIMESTAMPTZ | |
| `created_at` | TIMESTAMPTZ | |

**`agent_results`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `evaluation_id` | UUID FK → evaluations.id | |
| `agent_id` | VARCHAR(100) NOT NULL | UNIQUE with `evaluation_id` |
| `criterion_id` | UUID FK → criteria.id | **which criterion this result scores** — the aggregator joins on this |
| `score_raw` | DECIMAL(6,3) | 0.000–100.000 |
| `confidence` | DECIMAL(4,3) | 0.000–1.000 |
| `evidence` | JSONB | list of `{finding, impact, file_ref}` |
| `top_evidence` | JSONB DEFAULT `'[]'` | **exactly 2 strings** by the time it reaches the API |
| `strengths`, `weaknesses` | JSONB | lists of strings |
| `reasoning` | TEXT | full AI reasoning |
| `abstained` | BOOLEAN DEFAULT FALSE | |
| `abstain_reason` | TEXT | |
| `fallback_used` | BOOLEAN DEFAULT FALSE | true if scored from static analysis only |
| `prompt_version` | VARCHAR(50) | |
| `model_version` | VARCHAR(100) | |
| `processing_time_ms` | INTEGER | |
| `created_at` | TIMESTAMPTZ | |

**`rankings`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `hackathon_id`, `submission_id` | UUID FKs | UNIQUE together |
| `rank` | INTEGER NOT NULL | |
| `percentile` | DECIMAL(5,2) | 0.00–100.00 |
| `normalized_score` | DECIMAL(6,3) | |
| `finalized` | BOOLEAN DEFAULT FALSE | **the participant-visibility gate** |
| `finalized_at` | TIMESTAMPTZ | |
| `finalized_by` | UUID FK → users.id | |
| `computation_metadata` | JSONB | how the ranking was computed — this is what makes a disputed score answerable |
| `created_at` | TIMESTAMPTZ | |

**`hackathon_stats`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `hackathon_id` | UUID FK UNIQUE | |
| `total_submissions` | INTEGER DEFAULT 0 | |
| `evaluations_completed` | INTEGER DEFAULT 0 | |
| `evaluations_in_progress` | INTEGER DEFAULT 0 | |
| `evaluations_queued` | INTEGER DEFAULT 0 | |
| `evaluations_failed` | INTEGER DEFAULT 0 | |
| `score_distribution` | JSONB DEFAULT `'{}'` | `{"0-10": 0, "10-20": 0, ..., "90-100": 3}` |
| `tech_stack_frequency` | JSONB DEFAULT `'{}'` | `{"React": 12, "FastAPI": 8}` |
| `avg_score` | DECIMAL(6,3) | |
| `top5_preview` | JSONB DEFAULT `'[]'` | `[{rank, repo_name, score}]` |
| `updated_at` | TIMESTAMPTZ | |

**`chat_sessions`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `user_id`, `submission_id`, `hackathon_id` | UUID FKs | |
| `created_at`, `last_message_at` | TIMESTAMPTZ | |

**`chat_messages`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `session_id` | UUID FK → chat_sessions.id | |
| `role` | ENUM(`user`, `assistant`) NOT NULL | |
| `content` | TEXT NOT NULL | |
| `retrieved_chunks` | JSONB | which chunks were retrieved — this is what makes P5 inspectability real |
| `created_at` | TIMESTAMPTZ | |

**`repo_embeddings`**
| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `submission_id` | UUID FK → submissions.id | **every retrieval filters on this** |
| `chunk_type` | VARCHAR(100) | `readme` \| `file_tree` \| `agent_findings` \| `report_section` |
| `chunk_content` | TEXT NOT NULL | |
| `embedding` | `VECTOR(768)` | `nomic-embed-text` dimensionality |
| `chunk_metadata` | JSONB | **delta D1** — the spec calls this `metadata`, which is reserved |
| `created_at` | TIMESTAMPTZ | |

### 5.2 Indexes

```
submissions(hackathon_id, status)
submissions(hackathon_id)                       -- dashboard aggregation
submissions  partial UNIQUE (hackathon_id, user_id) WHERE status <> 'failed'   -- delta D2
evaluations(submission_id)
agent_results(evaluation_id, agent_id)          UNIQUE
rankings(hackathon_id, rank)
repo_embeddings(submission_id)
repo_embeddings USING hnsw (embedding vector_cosine_ops)   ← second migration
```

Build the HNSW index **after** seeding. Building on an empty table then inserting is slower, and on tiny tables Postgres ignores it anyway.

### 5.3 Report schema

`evaluations.report`, produced by `report_generator.py` in Phase 9. The frontend's `lib/types.ts` is generated from this shape.

```jsonc
{
  "summary": "string — two-sentence high-level assessment",
  "degraded": false,
  "degraded_explanation": null,          // human-readable when degraded
  "overall_assessment": "string — three paragraphs of narrative",
  "tech_stack": ["string"],
  "project_type": "Web Application | CLI Tool | API | ML Project | ...",
  "scores": {
    "overall": 87.3,
    "by_criterion": [
      {
        "criterion": "Code Quality",
        "score": 82.1,
        "weight": 0.4,
        "derivation": "ai",                    // ADDED — "ai" | "fallback"
        "top_evidence": ["string", "string"]   // ADDED — EXACTLY two, never fewer
      }
    ]
  },
  "strengths": ["string"],
  "weaknesses": ["string"],
  "recommendations": [
    { "priority": "high|medium|low", "recommendation": "string", "rationale": "string" }
  ],
  "architecture_notes": "string — paragraph on the detected architecture",
  "agent_results": [ /* per-agent detail, mirroring the agent_results table */ ],
  "comparative": { /* ComparativeResult — see §5.4 */ },
  "generated_at": "ISO-8601",
  "model_versions": { "inference": "qwen2.5-coder:7b", "embedding": "nomic-embed-text" }
}
```

**Two fields are added to the original spec's shape**, both on `scores.by_criterion`, and both are load-bearing:

- **`derivation`** tells the `Verdict` component whether to render in signal blue or amber. Without it the UI cannot honestly distinguish an AI-derived score from a static-analysis fallback, and the degradation story silently disappears.
- **`top_evidence`** is what makes `Verdict`'s 2-tuple contract satisfiable. `AgentResult.abstain()` initialises `top_evidence` to `[]`, so **the aggregator must synthesise both strings from `StaticAnalysisReport` before the report is written.** If it doesn't, every fallback criterion is unrenderable.

> **Trap in the original spec's `AgentResult.abstained()` constructor:** it sets `score_raw = 50.0`. That is a placeholder, not a score. If the aggregator ever reads `score_raw` from an abstained result instead of computing the deterministic fallback, every degraded evaluation silently returns 50 with no evidence — a plausible-looking number with nothing behind it, which is the exact failure the product thesis exists to prevent. **Guard this in a test.**

### 5.4 ComparativeResult

Stored under the `comparative` key of the report. Produced by `app/agents/comparative.py` — **pure SQL and arithmetic, no LLM.**

```jsonc
{
  "agent_id": "comparative",
  "total_submissions_in_pool": 47,
  "this_submission_score": 81.3,
  "pool_average_score": 68.2,
  "pool_median_score": 71.0,
  "percentile": 77.0,
  "percentile_label": "Top 23%",
  "rank_in_pool": 11,
  "score_vs_average": "+13.1 above average",
  "shared_tech_stacks": [
    { "tech": "React", "count": 4, "message": "4 other teams also used React" }
  ],
  "unique_tech_stacks": [
    { "tech": "LangGraph", "message": "Only your team used LangGraph — differentiator" }
  ],
  "criterion_comparisons": [
    { "criterion": "Code Quality", "your_score": 78.3, "pool_average": 65.1,
      "percentile": 81.0, "label": "Top 19% in Code Quality" }
  ],
  "summary": "string — template-generated, no LLM",
  "sufficient_data": true,               // false when pool < 3
  "data_note": "Based on 47 submissions evaluated so far"
}
```

Summary tiers, template-generated: percentile ≥ 90 → *top performer* · ≥ 75 → *strong performer* · ≥ 50 → *above-average performer* · ≥ 25 → *below-average performer* · else *developing submission*.

When `sufficient_data` is false the UI shows a neutral graphite card, never an error and never a zeroed chart.

### 5.5 Mentor system prompt *(Phase 14)*

Assembled per user message. Verbatim from `07-SPEC-ORIGINAL.md` §9:

```
You are an expert software engineering mentor. You are reviewing the
hackathon submission of {participant_name}.

THEIR PROJECT:
{repo_summary_chunk}

THEIR EVALUATION REPORT:
{evaluation_report_chunk}

RELEVANT CONTEXT:
{retrieved_chunks}

Your role is to:
- Help them understand why they received specific scores
- Teach them engineering best practices relevant to their code
- Suggest concrete improvements with examples
- Be encouraging and educational, not discouraging
- Only reference what you can see in the provided context

Do NOT make up information about their code that isn't in the context.
```

Plus the last 10 messages of conversation history.

**Lock choreography for one message** — this ordering matters, and getting it wrong is how the mentor deadlocks behind an evaluation:

1. Acquire the **embedding lock**, embed the user's query (~200ms), **release it**.
2. Retrieve top-5 chunks by cosine similarity. **No model lock needed** — pgvector searches stored vectors.
3. Acquire the **inference lock at P3**. If it can't be had within 30s, return HTTP 202 and stop.
4. Stream the response, then release.

Retrieval is scoped in SQL — `WHERE submission_id = :caller_submission_id` — **in the query, never in application logic.** This is a privacy boundary, not a filter.

---
## 6. SSE architecture

This is the piece most likely to be built three times. Build it once, in **Phase 5**, before any consumer exists.

```
Worker                          Redis                        API                    Browser
  │                               │                            │                      │
  ├ publish(evalon:progress:{id}) ┤                            │                      │
  ├ rpush + ltrim 200 + expire 2h ┤                            │                      │
  │                               │◄── replay list ────────────┤                      │
  │                               │◄── subscribe ──────────────┤                      │
  │                               │                            ├── text/event-stream ►│
```

**Rules:**
- The API endpoint replays the buffered list first, *then* subscribes. Late joiners see the full timeline.
- Response headers: `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`.
- Heartbeat comment (`: ping\n\n`) every 15s or proxies will drop the connection.
- **Auth via query param.** `EventSource` cannot set headers. `GET /submissions/{id}/status?token=<jwt>`, validated with the same decoder. Reject in the body of the stream, never with a bare 401 the client can't read.
- Events carry a monotonic `seq` so the client can dedupe on reconnect.

Two channels: `evalon:progress:{submission_id}` and `evalon:dashboard:{hackathon_id}`.

### 6.1 Event contract

Every producer and every consumer agrees on exactly this. Phases 5, 6, 8, 11, and 13 all touch it — fixing it once here prevents three incompatible versions.

**Stage names** (`progress.stage`), in pipeline order:

```
cloning · analyzing · model_loading · model_waiting
agent_repo_understanding · agent_code_quality · agent_innovation · agent_comparative
aggregating · generating_report · embedding
```

**Event types:**

```jsonc
{ "event": "progress", "data": {
    "stage": "<from the list above>",
    "message": "Human readable status message",
    "progress_pct": 0,                  // monotonically increasing, 0-100
    "timestamp": "ISO-8601",
    "degraded": false,
    "seq": 1                            // ADDED — monotonic, for client dedupe on reconnect
}}

{ "event": "agent_complete", "data": {
    "agent_id": "code_quality", "score": 78.3, "abstained": false }}

{ "event": "completed", "data": {
    "evaluation_id": "uuid", "final_score": 87.3, "degraded": false }}

{ "event": "degraded", "data": {
    "message": "Some agents used fallback scoring. Results may be less precise.",
    "affected_agents": ["innovation"] }}

{ "event": "error", "data": {
    "message": "Human-readable error", "stage": "cloning", "recoverable": false }}
```

`seq` is the one addition to the original contract. Without it a client that reconnects mid-evaluation replays the buffered list and renders duplicate timeline rows.

**Dashboard channel** emits one event type every 15 seconds: `{ "event": "stats_update", "data": { ...the hackathon_stats object } }`.

---

## 7. Job graph

```
submit ──► ingest_repository ──► run_evaluation_pipeline ──┬─► generate_embeddings
                                                            ├─► recompute_rankings
                                                            └─► update_hackathon_stats
```

`WorkerSettings`: `max_jobs=3`, `job_timeout=900`, `retry_jobs=True`, `max_tries=3`, `keep_result=3600`.

**Idempotency is mandatory** because retries are on. Every job's first act is a status check:

```python
if submission.status not in ALLOWED_ENTRY_STATES:
    logger.info("job skipped, already progressed", extra={"submission_id": ...})
    return
```

Without this, a retried pipeline writes a second set of `agent_results` and rankings go wrong in a way you will not debug at hour 26.

---

## 8. Security posture

- **No execution.** No `pip install`, no `npm install`, no build, no script. Cloned repos are read as text. This is P4 and it is also the answer to "how do you handle malicious submissions" — have it ready.
- **Path containment.** All file access resolves under `/workspace/repos/{submission_id}/`; resolved paths are checked with `Path.resolve().is_relative_to(root)` before every read.
- **Clone hardening.** `depth=1`, `single_branch`, no submodules, 120s timeout, size and count caps enforced during walk, symlinks skipped.
- **Auth.** bcrypt via passlib, JWT via python-jose, rate limit on `/auth/*` with slowapi.
- **Errors.** All handlers return `{"detail": str, "error_code": str}`. Global exception handler catches everything else. Stack traces go to logs, never to the wire.
- **Chatbot isolation.** RAG retrieval filters `WHERE submission_id = :caller_submission_id`. Enforce it in the query, not in application logic.

---

## 9. Observability

Structured JSON logs with `request_id`, `user_id`, `submission_id`, `agent_id`, `duration_ms`. Every agent call logs start and end with timing — this is how you *prove* sequential execution at the verification gate, and how you show judges the pipeline is real.

`GET /api/v1/admin/model/status` is the debugging front door: reachability, loaded model, lock holder, queue depth, estimated wait.

---

## 10. Frontend architecture

- **Server components** for data-at-rest pages (lists, reports). **Client components** only where there's SSE, charts, or interaction.
- `lib/api.ts` — one typed fetch wrapper, one place that attaches the token, one place that maps errors to human strings.
- `hooks/useEvaluationStream.ts` — EventSource + reconnect with backoff + seq dedupe + terminal-state teardown.
- Zustand holds auth only. Everything else is SWR or server-fetched.
- **Every render path assumes null.** Optional chaining and defaults everywhere. A `TypeError: cannot read property 'score' of undefined` in front of judges is the same as a 500.

---

## 11. ADRs to write

| ADR | Decision | The interesting part |
|---|---|---|
| 001 | FastAPI over Django/NestJS | Async-native matters when the workload is I/O-bound LLM calls. |
| 002 | PostgreSQL + pgvector over Mongo/Qdrant | One datastore for relational *and* vector; no sync problem. |
| 003 | LangGraph over CrewAI/custom | Explicit state machine, inspectable nodes — and the escape hatch. |
| 004 | ARQ over Celery/RQ | Async-native, tiny, Redis-backed; Celery's sync worker fights asyncio. |
| 005 | Static-analysis-grounded scoring | The product thesis as an architecture decision. |
| 006 | ModelQueueManager + sequential execution | The consumer-hardware constraint, honestly stated. |

Write 001 and 006 during the build; the rest in Phase 15. Judges read ADRs. Most teams have none.

---

## 12. Directory structure

From `07-SPEC-ORIGINAL.md` §4, with the cut components removed. Phase 0 scaffolds this.

```
evalon/
├── CLAUDE.md  PROGRESS.md  Makefile  docker-compose.yml
├── .env.example  .gitignore
├── README.md  SETUP.md  ARCHITECTURE.md  RESEARCH.md
├── FUTURE_SCOPE.md  DEBUGGING_GUIDE.md  CHANGELOG.md
├── docs/
│   ├── planning/     00-07, this set
│   ├── decisions/    ADR-001..006
│   └── reports/      PHASE-N-REPORT.md
├── backend/
│   ├── Dockerfile  requirements.txt  alembic.ini  alembic/versions/
│   ├── rules/                        vendored semgrep rules
│   ├── app/
│   │   ├── main.py  config.py  database.py  dependencies.py
│   │   ├── core/         security  exceptions  middleware  model_queue  events
│   │   ├── models/       one file per table
│   │   ├── schemas/      user hackathon submission evaluation ranking chat dashboard
│   │   ├── api/v1/       router auth hackathons submissions evaluations
│   │   │                 rankings chat dashboard comparison admin dev
│   │   ├── pipeline/     ingestion file_processor static_analysis context_builder
│   │   ├── agents/       base registry llm_provider comparative
│   │   │                 repo_understanding code_quality innovation
│   │   │                 prompts/*.j2
│   │   ├── orchestration/  graph state nodes
│   │   ├── scoring/        aggregator normalizer report_generator
│   │   ├── embedding/      chunker embedder retriever
│   │   ├── chatbot/        mentor context
│   │   ├── jobs/           worker tasks queue
│   │   └── utils/          file_utils git_utils logging_utils
│   └── tests/    conftest  test_core  test_pipeline  test_agents  test_scoring  test_api
│                 fixtures/sample_repo/
├── frontend/
│   ├── Dockerfile  package.json  next.config.js  tailwind.config.js  tsconfig.json
│   └── src/
│       ├── app/        layout page auth/ admin/ participant/ dev/kitchen-sink
│       ├── components/ ui/ layout/ evaluation/ dashboard/ comparison/
│       │               mentor/ leaderboard/ degradation/
│       ├── lib/        api auth types
│       ├── store/      auth
│       └── hooks/      useEvaluationStream useDashboardStream
├── scripts/      seed.py  smoke_api.sh  spike_ollama.py
└── workspace/    repos/{submission_id}/   — gitignored, emptied after every evaluation
```

**Removed from the original tree, deliberately:** `nginx/`, `vercel.json`, `docker-compose.dev.yml`, `api/v1/export.py` (weasyprint), `PROJECT_STRUCTURE.md`. Each is recorded in `FUTURE_SCOPE.md` with its reason.
