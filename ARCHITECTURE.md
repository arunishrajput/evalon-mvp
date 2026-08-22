# Architecture

This is the as-built architecture. The authoritative planning source is `docs/planning/02-ARCHITECTURE.md`; this document summarizes and diagrams what actually shipped, and calls out the handful of places the build deviated (each one is also logged, with reasoning, in `PROGRESS.md` §6).

## System overview

Five containers, plus one native host process. Not seven services — nginx and containerized Ollama are both cut (see `RESEARCH.md` / `FUTURE_SCOPE.md`).

```mermaid
flowchart LR
    Browser["Browser\n(Next.js 14 client)"]
    FE["frontend\nNext.js 14 App Router"]
    API["backend\nFastAPI, async, JWT"]
    Redis[("Redis 7\nARQ queue · pub/sub\nSSE replay · model lock")]
    Worker["worker\nARQ, max_jobs=3"]
    PG[("PostgreSQL 16\npgvector/pgvector:pg16")]
    Ollama["Ollama\nNATIVE ON HOST\nhost.docker.internal:11434"]

    Browser -- "HTTP/JSON" --> FE
    Browser -- "SSE (direct, never via FE rewrite)" --> API
    FE -- "HTTP/JSON" --> API
    API -- "enqueue jobs" --> Redis
    API -- "read/write" --> PG
    Redis -- "consume" --> Worker
    Worker -- "clone, analyze, evaluate, score" --> PG
    Worker -- "publish progress" --> Redis
    Redis -- "fan out" --> API
    Worker -- "qwen2.5-coder:7b\nnomic-embed-text" --> Ollama
    API -. "health check only" .-> Ollama

    style Ollama fill:#2a2a2a,color:#fff,stroke:#888
```

**Why this shape:** the worker is the only process that ever talks to Ollama for real inference or embedding — the API container only pings `/api/version` for the health check. This keeps the one component with an external, slow, stateful dependency (the LLM) isolated from the request/response path entirely; a slow or stuck model never blocks an API request.

## Evaluation sequence

One full evaluation, from submit to report, across every process boundary. The inference lock is acquired **once** before the first agent and released **once** after the third — never per-agent.

```mermaid
sequenceDiagram
    participant P as Participant (browser)
    participant API as FastAPI
    participant R as Redis
    participant W as ARQ Worker
    participant O as Ollama (native)
    participant DB as PostgreSQL

    P->>API: POST /submissions {repo_url}
    API->>API: validate: hackathon active, joined, not duplicate, GitHub URL exists
    API->>DB: insert submission (status=pending)
    API->>R: enqueue ingest_repository
    API-->>P: 201, submission id
    P->>API: GET /submissions/{id}/status?token= (SSE)
    API->>R: replay buffered events, then subscribe

    R->>W: dispatch ingest_repository
    W->>DB: status=cloning
    W->>W: shallow clone (depth=1, capped) + file walk
    W->>R: publish progress (cloning, analyzing...)
    W->>W: run_static_analysis (radon, heuristics, secrets)
    W->>DB: status=analyzing, analysis_completed_at
    W->>R: enqueue run_evaluation

    R->>W: dispatch run_evaluation
    W->>DB: status=evaluating
    W->>O: acquire inference_lock (P0)
    Note over W,O: lock held across all three agents
    W->>O: repo_understanding (generate)
    O-->>W: JSON result
    W->>O: code_quality (generate)
    O-->>W: JSON result
    W->>O: innovation (generate)
    O-->>W: JSON result
    W->>O: release inference_lock (finally)
    W->>W: aggregate (weighted sum + fallback for abstentions)
    W->>W: comparative (pure SQL, no LLM)
    W->>DB: save evaluation + agent_results, status=completed|degraded
    W->>R: publish "completed" | "degraded"
    W->>W: cleanup (rm clone dir)
    W->>R: enqueue generate_embeddings, recompute_rankings, update_hackathon_stats

    R-->>API: fan out terminal event
    API-->>P: SSE: completed, final_score
    P->>API: GET /evaluations/{id}
    API->>DB: read full report
    API-->>P: report JSON (scores, evidence, comparative)
```

## Data model (ER diagram)

Twelve tables. UUID primary keys throughout; all timestamps `timestamptz`, stored UTC.

```mermaid
erDiagram
    USERS ||--o{ HACKATHONS : "owns (admin_id)"
    USERS ||--o{ HACKATHON_PARTICIPANTS : joins
    USERS ||--o{ SUBMISSIONS : submits
    HACKATHONS ||--o{ HACKATHON_PARTICIPANTS : has
    HACKATHONS ||--o{ CRITERIA : defines
    HACKATHONS ||--o{ SUBMISSIONS : receives
    HACKATHONS ||--o| HACKATHON_STATS : aggregates
    SUBMISSIONS ||--|| EVALUATIONS : "produces (1:1)"
    SUBMISSIONS ||--o{ RANKINGS : "ranked as"
    SUBMISSIONS ||--o{ REPO_EMBEDDINGS : "chunked into"
    SUBMISSIONS ||--o{ CHAT_SESSIONS : "mentored via"
    CRITERIA ||--o{ AGENT_RESULTS : scores
    EVALUATIONS ||--o{ AGENT_RESULTS : contains
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains

    USERS {
        uuid id PK
        varchar email UK
        varchar hashed_password "never in a response model"
        enum role "admin, participant"
    }
    HACKATHONS {
        uuid id PK
        uuid admin_id FK
        enum status "draft, active, evaluating, finalized"
        jsonb settings
    }
    CRITERIA {
        uuid id PK
        uuid hackathon_id FK
        decimal weight "sums to 1.0 per hackathon"
        varchar agent_id "maps to agent registry key"
    }
    SUBMISSIONS {
        uuid id PK
        uuid hackathon_id FK
        uuid user_id FK
        enum status "pending..completed|failed, no processing/degraded"
        boolean degraded
        integer attempt "delta D2: resubmit support"
    }
    EVALUATIONS {
        uuid id PK
        uuid submission_id FK UK "one per submission"
        enum status "pending,running,completed,failed,degraded"
        decimal final_score "non-null even when degraded"
        jsonb report
    }
    AGENT_RESULTS {
        uuid id PK
        uuid evaluation_id FK
        uuid criterion_id FK "aggregator joins on this"
        decimal score_raw
        jsonb evidence "never empty when derivation=ai or fallback"
        boolean abstained
        boolean fallback_used
    }
    RANKINGS {
        uuid id PK
        uuid hackathon_id FK
        uuid submission_id FK
        integer rank
        boolean finalized "participant-visibility gate"
        uuid finalized_by FK
    }
    HACKATHON_STATS {
        uuid id PK
        uuid hackathon_id FK UK
        jsonb score_distribution
        jsonb tech_stack_frequency
    }
    CHAT_SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid submission_id FK
    }
    CHAT_MESSAGES {
        uuid id PK
        uuid session_id FK
        enum role "user, assistant"
        jsonb retrieved_chunks "P5 inspectability"
    }
    REPO_EMBEDDINGS {
        uuid id PK
        uuid submission_id FK "every retrieval filters on this"
        varchar chunk_type "readme, file_tree, code_sample, agent_finding, report_summary"
        vector embedding "768-dim, nomic-embed-text"
    }
    HACKATHON_PARTICIPANTS {
        uuid id PK
        uuid hackathon_id FK
        uuid user_id FK
    }
```

**Deltas from the original spec** (all deliberate, all documented at build time):

| Delta | Change | Why |
|---|---|---|
| D1 | `repo_embeddings.metadata` → `chunk_metadata` | `metadata` is a reserved name on SQLAlchemy declarative classes — using it raises at import time. |
| D2 | `submissions` unique constraint is a **partial** index over non-failed rows (`UNIQUE(hackathon_id, user_id) WHERE status <> 'failed'`), plus an `attempt` counter | Lets a participant resubmit after a failure without a database reset. |
| D3 | The five Postgres enum types are declared by hand in the first Alembic migration, never autogenerated | Alembic's autogenerate handles Postgres enums badly (spurious diffs on every run). Declare once, by hand, forever. |

## Model queue — state machine

`ModelQueueManager` (`backend/app/core/model_queue.py`) is the **only** place permitted to call Ollama's `/api/ps` and the `keep_alive:0` eviction endpoint. Real generation/embedding calls go through `LLMProvider`, whose every call assumes the caller already holds the relevant lock.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Acquiring: inference_lock() / embedding_lock() called
    Acquiring --> Held: SET NX PX succeeds\n(immediately, if uncontested)
    Acquiring --> Waiting: SET NX PX fails\n(another holder active)
    Waiting --> Acquiring: rank-0 in priority zset,\nself-throttled poll attempt
    Waiting --> TimedOut: no acquisition within timeout\n(default 300s inference / 120s embed)
    Held --> Releasing: work complete (finally block)
    Releasing --> Idle: WATCH/MULTI compare-and-delete\n(only the real holder token can release)
    TimedOut --> [*]: raises ModelUnavailableError\n(graph converts to agent abstention — amber, never red)

    note right of Held
        Redis keys:
        evalon:model:lock (or :embed_lock)  — SET NX PX, holder token, 600s TTL
        evalon:model:current                 — currently loaded model name
        evalon:model:waiting                 — priority zset (P0 evaluation, P1 report,
                                                P2 embeddings, P3 chatbot)
    end note
```

**Coexistence rule.** `nomic-embed-text` is 274MB against a 4.7GB inference model — evicting the inference model to make room for it costs a 30–60s reload for no benefit on ≥16GB hosts. With `EMBED_COEXIST=true` (this build's default, on a 24GB host), `embedding_lock` uses a **separate** Redis key so embedding calls serialize only against each other, never against inference. With `EMBED_COEXIST=false`, both locks collapse onto the same key and an `_evict()` call (`keep_alive:0`) runs before each switch — verified against live Ollama (`done_reason: "unload"`), but not this build's exercised default path.

**A lock timeout is not an error state.** It raises `ModelUnavailableError`, which every agent node catches and converts into an abstained `AgentResult` with a human-readable reason — never a crash, never a red error state in the UI.

## Technology choices

Full comparisons and stated conclusions are in `RESEARCH.md`; formal decision records with consequences are in `docs/decisions/ADR-001` through `ADR-006`. Summary:

| Choice | Over | Why (one line) |
|---|---|---|
| FastAPI | Django, NestJS | Async-native matters when the workload is I/O-bound LLM calls, not CPU-bound request handling. |
| PostgreSQL + pgvector | MongoDB, standalone Qdrant | One datastore for both relational and vector data — no dual-write, no sync problem between two stores. |
| LangGraph | CrewAI, a hand-rolled chain | Explicit, inspectable state machine — though this build's graph is strictly linear, so the "multi-agent orchestration" value LangGraph offers over a plain `async def` chain was never actually exercised (see ADR-003). |
| ARQ | Celery, RQ | Async-native and Redis-only — Celery's synchronous worker model fights an `asyncio`-based FastAPI app; RQ has no native async support. |
| Static-analysis-grounded scoring | Pure LLM scoring | The product thesis, stated as an architecture decision — see ADR-005. |
| `ModelQueueManager` + strictly sequential agents | Parallel agent execution | Consumer hardware (16–24GB unified memory) cannot load multiple large LLMs at once. Sequential costs almost nothing in practice, since inference time dominates every branch regardless — see ADR-006. |

## The fallback scoring formula (verbatim)

When an agent abstains — timeout, lock contention, or a malformed response after one retry — its criterion is never left unscored and never silently defaulted. It's computed deterministically from the same `StaticAnalysisReport` every agent would have read, so a fallback score is **still evidence-backed**. Reproduced verbatim from `backend/app/scoring/aggregator.py`'s module docstring, the canonical source (extracted and refined here from a Phase-8-era interim module — see `PROGRESS.md` §6, Phase 8 row):

```
complexity_score  = clamp(100 - 4 x functions_over_cc10, 0, 100)         -> 30%
modularity_score  = f(avg file length, dir depth, file count balance)    -> 25%
docs_score        = 60 x docstring_ratio + 40 x (readme_score / 100)     -> 20%
error_handling    = clamp(100 x (try_blocks / risky_call_sites), 0, 100) -> 15%
antipattern_score = clamp(100 - 10 x semgrep_findings, 0, 100)           -> 10%
```

**As-built narrowing:** no Phase 7 static analyzer tracks directory depth or file-count balance, so `modularity_score` in this build uses `avg_file_length` alone — a narrower but still real, still evidence-backed proxy for the documented formula. Each of the five components emits its own evidence string (see `static_fallback_score()`), so a fallback score always ships with 5 real, quantified evidence items — never fewer than an AI-derived score's evidence array.

**Hard rule enforced in code:** `criterion_score_from_agent()` raises if called with an empty evidence array. `aggregate_evaluation()` checks `result.evidence` before ever calling it, and routes to the fallback formula instead — an evidence-less AI score can never reach the report (invariant I3).

## SSE architecture

Two Redis-backed channels — `evalon:progress:{submission_id}` and `evalon:dashboard:{hackathon_id}` — both built once (Phase 5) before any real producer existed, and reused unchanged by every later phase.

```
Worker                          Redis                        API                    Browser
  │                               │                            │                      │
  ├ publish_event(channel, data)  ┤                            │                      │
  ├ RPUSH + LTRIM 200 + EXPIRE 2h ┤                            │                      │
  │                               │◄── replay buffered list ───┤                      │
  │                               │◄── then subscribe ─────────┤                      │
  │                               │                            ├── text/event-stream ►│
```

- **Replay-then-subscribe**, not the reverse — subscribing first and reading the list after would let an event published in the gap slip through twice; the client's own `seq`-based dedup collapses that for free, while the reverse order can silently lose an event forever.
- Every event carries a monotonic per-channel `seq` and an ISO timestamp, injected once at the bus level — not just on `progress` events as the original spec's example JSON showed, but on every event type, since reconnect-dedup applies equally to terminal events.
- Auth is via query parameter (`?token=<jwt>`) because `EventSource` cannot set headers. A missing or invalid token is rejected **inside the stream body** (`event: error`), never as a bare 401 the client can't read.
- A `: ping` heartbeat every 15 seconds keeps proxies and idle browser connections from dropping the connection.

## Data flow narrative

1. **Submission.** A participant POSTs a GitHub URL. Four synchronous checks run before anything is queued: hackathon is active, the participant has joined, no non-failed submission already exists for this pair, and the URL both matches the expected shape and resolves to a real, public GitHub repository. Only then is a `submissions` row created and `ingest_repository` enqueued.
2. **Ingestion.** The worker shallow-clones the repo (depth 1, single branch, no submodules, hard timeout) into `/workspace/repos/{submission_id}/`, walking the tree with size/file-count caps enforced mid-walk and every path resolved-and-checked to stay inside that root. Language breakdown, dependency manifests, and a heuristic README score come out of this stage.
3. **Static analysis.** Five analyzers run against the clone — cyclomatic complexity and docstring coverage (radon + `ast`, Python-specific), cross-language structural heuristics (file/function length, nesting depth, error-handling ratio), repo structure checks (tests/CI/Dockerfile/LICENSE presence), a regex-based secret scanner, and an optional semgrep stub (off by default — see `FUTURE_SCOPE.md`). Every analyzer is wrapped so a single failure contributes nulls and a note rather than aborting the report.
4. **Evaluation.** A LangGraph `StateGraph` runs `build_context → acquire_lock → repo_understanding → code_quality → innovation → release_lock → aggregate → generate_report → comparative → save_results → cleanup`, strictly linearly. The inference lock is held once across all three LLM agents. Every agent node is wrapped so no exception — timeout, malformed JSON (one retry), lock unavailability, or anything else — ever escapes; the worst case is an abstained result with a human-readable reason, never a crashed pipeline.
5. **Aggregation.** Each criterion's score comes from its mapped agent's result if that result has real evidence, or from the deterministic fallback formula above if the agent abstained or (defensively) produced an evidence-less result. The final score is the criterion-weighted sum.
6. **Comparative & report.** A fourth, LLM-free agent computes rank/percentile/shared-tech-stack/per-criterion comparison via pure SQL against every other completed evaluation in the same hackathon. The full report JSON — scores, evidence, agent results, comparative data — is assembled and persisted.
7. **Cleanup, embeddings, ranking.** The clone directory is removed unconditionally (every path through the graph reaches this node). Three more jobs chain off completion: embeddings are generated from the in-memory `RepoContext` (the clone is already gone by the time a *separate* job could re-read it, so the data travels with the job rather than being re-derived from disk), rankings are recomputed for the whole hackathon pool, and aggregate hackathon stats are refreshed — all three idempotent, all three safe under ARQ's automatic retries.
8. **Mentor.** A participant can open a RAG-grounded chat scoped to their own submission. Retrieval is filtered `WHERE submission_id = :caller_submission_id` at the SQL level — never an application-layer filter that could be bypassed — so no participant's evidence or code can ever surface in another participant's conversation.

## Frontend architecture

- Client components only where they need to be — SSE streams, charts, interactive popovers. Everything else fetches server-side or via SWR.
- `lib/api.ts` is the one fetch wrapper: one place that attaches the auth token, one place that maps every backend `error_code` to a human-readable string.
- `hooks/useEvaluationStream.ts` / `useDashboardStream.ts` share the same contract: manual-reconnect `EventSource` with backoff, `seq`-based dedup, and self-termination on a terminal or non-recoverable event.
- Zustand holds auth only (and persists only the JWT to `localStorage`, never the user object — refetched from `/auth/me` on load instead).
- Every score renders through one component, `<Verdict>`, whose `evidence` prop is a 2-tuple by construction — there is exactly one place in the entire frontend that can render a score, and it cannot render one without evidence.
- Every render path assumes null. A submission with an abstained agent, a hackathon with zero other submissions, a criterion with no mapped agent — none of these are allowed to throw; they render an explicit degraded/empty state instead.

## Security posture

- **No execution, ever.** No `pip install`, `npm install`, build step, or script runs against a submitted repository. Every file is read as text. This is invariant P4, and it's also the direct answer to "how do you handle a malicious submission."
- **Path containment.** Every file access resolves under the submission's own workspace root and is checked with `Path.resolve().is_relative_to(root)` before it's read — symlinks that point outside the clone are skipped, not followed.
- **Clone hardening.** Depth-1, single-branch, no submodules, a hard clone timeout, and size/file-count caps enforced mid-walk, not just after the fact.
- **Auth.** bcrypt-hashed passwords via passlib, JWT via python-jose, rate limiting on `/auth/*` via slowapi.
- **Uniform error shape.** Every error response — ours or FastAPI's own defaults for malformed input, unmatched routes, or wrong methods — is `{"detail": str, "error_code": str}`. A stack trace never reaches the wire.
- **Chatbot isolation.** RAG retrieval is scoped at the SQL query level, not in application logic that could be bypassed by a bug elsewhere — proven by a test that embeds byte-identical chunk text under two different submissions and confirms retrieval never crosses the boundary.

## Directory structure

```
evalon/
├── CLAUDE.md  PROGRESS.md  Makefile  docker-compose.yml
├── .env.example  .gitignore
├── README.md  SETUP.md  ARCHITECTURE.md  RESEARCH.md
├── FUTURE_SCOPE.md  DEBUGGING_GUIDE.md  CHANGELOG.md
├── docs/
│   ├── planning/     the 8-document planning set (00-07)
│   ├── decisions/    ADR-001..006
│   └── reports/      PHASE-0..14-REPORT.md
├── backend/
│   ├── Dockerfile  requirements.txt  alembic.ini  alembic/versions/  pytest.ini
│   ├── rules/                          vendored semgrep rules (stub — see FUTURE_SCOPE.md)
│   ├── app/
│   │   ├── main.py  config.py  database.py  dependencies.py
│   │   ├── core/          security · exceptions · rate_limit · model_queue · events
│   │   ├── models/         one file per table (12 tables + enums.py)
│   │   ├── schemas/        user · hackathon · criterion · participant · submission ·
│   │   │                   evaluation · ranking · dashboard · common
│   │   ├── api/v1/         auth · hackathons · submissions · stream · evaluations ·
│   │   │                   rankings · dashboard · chat · admin · health · dev
│   │   ├── pipeline/        ingestion · file_processor · static_analysis ·
│   │   │                    context_builder · analyzers/{complexity,heuristics,
│   │   │                    structure,secrets,semgrep_runner}
│   │   ├── agents/          base · llm_provider · comparative ·
│   │   │                    repo_understanding · code_quality · innovation · prompts/
│   │   ├── orchestration/   state · nodes · graph (LangGraph)
│   │   ├── scoring/         aggregator · normalizer · report_generator
│   │   ├── embedding/       chunker · embedder · retriever
│   │   ├── chatbot/         context · mentor
│   │   └── jobs/            worker · tasks · queue
│   └── tests/               test_core · test_api · test_pipeline · test_agents ·
│                             test_scoring · test_embedding · test_chatbot · fixtures/
├── frontend/
│   └── src/
│       ├── app/              /, /auth/*, /participant/*, /admin/*, /dev/kitchen-sink
│       ├── components/       ui/ · layout/ · evaluation/ · dashboard/ · leaderboard/ ·
│       │                     degradation/ (DegradedBanner, AgentAbstainedBadge,
│       │                     ModelQueueIndicator, EmptyState)
│       ├── hooks/             useEvaluationStream · useDashboardStream · useMentorChat
│       ├── lib/                api.ts · types.ts
│       └── store/              auth.ts (Zustand, token-only persistence)
├── postgres-init/            CREATE EXTENSION vector
├── scripts/                  seed.py · smoke_api.sh · spike_ollama.py
└── workspace/repos/          ephemeral clone workspace, never committed
```
