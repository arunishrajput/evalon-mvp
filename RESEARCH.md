# Research

Honest engineering comparisons behind Evalon's stack choices. Each ends with a stated conclusion — including what we'd choose differently at scale, where that differs from what we built for a 30-hour demo timebox. Formal decision records with consequences (including negative ones) are in `docs/decisions/ADR-001..006.md`; this document is the reasoning behind them.

## Backend framework: FastAPI vs Django vs NestJS

| | FastAPI | Django | NestJS |
|---|---|---|---|
| Async model | Native (`async def` throughout, ASGI) | Async support bolted on since 3.1, ORM still mostly sync | Native (Node event loop) |
| I/O-bound workload fit | Excellent — the whole pipeline is waiting on Ollama, Postgres, or Redis | Weak without heavy async-ORM discipline | Excellent |
| Type safety | Pydantic v2 end-to-end, request → response | Serializers, less integrated | TypeScript native |
| Ecosystem maturity | Younger, but sufficient for this scope | Most mature Python web framework | Mature in the Node ecosystem |
| Team fit for this build | Python everywhere — same language as the analysis/agent layer | Same | Would split the stack across two languages (Node API, Python analysis) |

**Conclusion: FastAPI.** The workload here is almost entirely I/O-bound — waiting on a local LLM, a database, or a clone operation — which is exactly where an async-native framework earns its keep over a sync one with async bolted on. Staying in Python end-to-end also means the static-analysis and agent code (which has to be Python — it imports `radon`, `ast`, and talks to the same `LLMProvider`) shares a language and a process model with the API layer, rather than crossing a language boundary for no benefit. Django would be the safer choice for a CRUD-heavy, admin-panel-heavy product; that's not this product. NestJS is a reasonable choice for the API alone, but would force the analysis pipeline into a subprocess or a second service, adding an integration boundary this build doesn't need.

**At scale:** unchanged. FastAPI's async model is the right fit regardless of scale for this kind of I/O-bound orchestration workload.

## Database: PostgreSQL + pgvector vs MongoDB vs Qdrant

| | Postgres + pgvector | MongoDB | Qdrant (standalone) |
|---|---|---|---|
| Relational data (users, hackathons, submissions, rankings) | Native, with real foreign keys and transactions | Workable but denormalized, no real joins | Not a fit at all — vector-only |
| Vector data (repo embeddings for RAG) | `pgvector` extension, HNSW index, cosine ops | Atlas Vector Search exists but is a separate paid tier | Purpose-built, excellent |
| Operational surface | One datastore | One datastore | A second datastore alongside whatever holds relational data |
| Consistency between relational and vector data | Trivial — one transaction, one connection | Same | Requires keeping two stores in sync (submission deleted → must separately delete its vectors) |
| Query power for admin/dashboard aggregation (score histograms, rank windows) | Full SQL — window functions, `GROUP BY`, percentile aggregates | Aggregation pipeline, more verbose for this shape of query | N/A, wrong tool for this half of the problem |

**Conclusion: PostgreSQL + pgvector.** This product needs both a relational store (hackathons, criteria, submissions, rankings — all with real referential integrity and transactional guarantees) and a vector store (RAG retrieval for the mentor chatbot) at a scale (a few thousand embeddings per hackathon, not billions) where a dedicated vector database's extra throughput is pure overhead. One datastore means one transaction when a submission and its embeddings need to change together, and no synchronization problem when they don't. MongoDB solves neither half of the problem better than Postgres does here, and a standalone vector database like Qdrant solves only the half we don't need to scale.

**At scale:** if repo-embedding volume grew by two or three orders of magnitude (many thousands of hackathons, each with a large multi-repo submission corpus), a dedicated vector store's ANN throughput and horizontal scaling would start to matter more than the operational simplicity of one datastore. That's not this build's scale.

## Async job queue: ARQ vs Celery vs RQ

| | ARQ | Celery | RQ |
|---|---|---|---|
| Async native | Yes — `async def` job functions, built for `asyncio` from the start | No — sync worker model, async support is a persistent source of friction inside an `asyncio` app | No — fully synchronous |
| Backend | Redis only | Redis, RabbitMQ, others | Redis only |
| Operational weight | Minimal — one dependency, one worker process | Heavy — broker + result backend + beat scheduler if you want cron, lots of configuration surface | Minimal, but sync |
| Fit for this app | The API is already async; job functions can share connection pools and patterns directly | Would mean either running a sync worker that can't `await` Ollama/DB calls directly, or fighting Celery's model to bolt async onto it | Same async gap as Celery, smaller ecosystem to fight it with |

**Conclusion: ARQ.** Every job in this pipeline (`ingest_repository`, `run_evaluation`, `generate_embeddings`, `recompute_rankings`, `update_hackathon_stats`) does the same kind of work the API does — `await` a database call, `await` an HTTP call to Ollama, `await` a git clone via `asyncio.to_thread`. Celery's synchronous worker model means every one of those would need a sync wrapper or an event-loop-per-task workaround; ARQ's job functions are just `async def` functions that share the same idioms as the rest of the codebase. Redis is already a hard dependency (SSE pub/sub, the model lock) so ARQ adds no new infrastructure at all.

**At scale:** Celery's broker flexibility (RabbitMQ, more sophisticated routing, a mature ecosystem of monitoring tools like Flower) starts to matter for a large, multi-team deployment with heterogeneous job types. For a single-purpose pipeline this size, that flexibility is unused weight.

## AI orchestration: LangGraph vs CrewAI vs a hand-rolled chain

| | LangGraph | CrewAI | Hand-rolled `async def` chain |
|---|---|---|---|
| Explicit state machine | Yes — nodes and edges, inspectable | Agent-and-task abstraction, less explicit control flow | As explicit as you write it |
| Fit for a **strictly linear** 3-agent pipeline | Overkill — no branching, no cycles, no parallel fan-out actually used | Also overkill, and adds its own orchestration opinions on top | Exactly matches the need |
| Escape hatch if the framework fights you | The build plan explicitly names a 20-minute timebox to fall back to a plain chain | Less common to escape — CrewAI is more opinionated about the whole loop | N/A, it already is the escape hatch |
| Value actually realized in this build | Readable node names or graph structure over grep-ing an `async def` chain — but this build's graph has no conditional edges, no cycles, no parallelism | Not used | — |

**Conclusion: LangGraph, honestly assessed.** We chose it up front for the explicit, inspectable state machine it gives you when a pipeline has real branching or retries at the graph level. **As built, this pipeline is strictly linear** — `build_context → acquire_lock → repo_understanding → code_quality → innovation → release_lock → aggregate → generate_report → comparative → save_results → cleanup`, one path, no conditional edges. A lock-acquisition timeout is handled as a per-node runtime flag check (`state["model_lock_acquired"]`), not a graph-structural skip — which means LangGraph's actual differentiator over a plain `async def run_pipeline()` chain was never exercised. The 20-minute escape hatch named in the build plan was never triggered, but in retrospect, a hand-rolled chain would have shipped the identical behavior with one fewer dependency and a flatter learning curve. See ADR-003 for the full, undefended reasoning.

**At scale / at more agents:** if this pipeline grew branches — say, a security-agent path that only runs for certain tech stacks, or genuine parallel-safe agents once hardware allows more than one concurrent model — LangGraph's value proposition would become real rather than theoretical.

## LLM runtime: Ollama vs vLLM vs a hosted API

| | Ollama (native) | vLLM | Hosted API (OpenAI, Anthropic, etc.) |
|---|---|---|---|
| Runs fully offline / air-gapped | Yes | Yes, but heavier to set up (CUDA-centric, less mature on Apple Silicon) | No — hard network dependency |
| Cost per evaluation | Zero marginal cost | Zero marginal cost | Real, ongoing, per-token cost |
| Apple Silicon support | First-class, Metal-accelerated | Weak — vLLM's PagedAttention/CUDA-centric design targets NVIDIA | N/A |
| Judging-context data privacy | Submitted code never leaves the machine | Same | Submitted code leaves the machine, becomes a real consideration for a "your code stays private" pitch |
| Setup complexity for a 30-hour build | `brew install ollama`, `ollama pull` | Real GPU + driver + Python environment setup | An API key |
| Model quality ceiling | Bounded by what fits in local memory (7B class) | Same, or a somewhat higher ceiling with the same hardware via better batching | Effectively unbounded — GPT-4/Claude-class models |

**Conclusion: Ollama, native on host.** For a demo built and run on consumer Apple Silicon hardware, three things matter more than raw model quality: it has to run fully offline (no dependency on a judge's wifi or an API being up), it has to cost nothing per evaluation (an unpredictable number of judge-triggered re-runs shouldn't hit a metered API), and it has to actually use the GPU on the machine it's demoed on. Ollama is the only one of the three that satisfies all three on Apple Silicon specifically — vLLM's ecosystem is built around NVIDIA CUDA and treats Apple Silicon as an afterthought, and a hosted API fails the offline and cost requirements outright, plus complicates a "your code never leaves your machine" story that's otherwise a genuine differentiator for a code-evaluation tool.

**At scale (a real, multi-tenant SaaS deployment):** this calculus flips. A hosted API or a vLLM cluster with real GPUs would give a materially higher quality ceiling and would remove the "one model at a time, one evaluation at a time" constraint that `ModelQueueManager` exists to enforce — see ADR-006's honestly-stated negative consequences.

## Vector storage: pgvector vs Qdrant vs Chroma

| | pgvector | Qdrant | Chroma |
|---|---|---|---|
| Extra infrastructure | None — same Postgres instance | A second service to run and operate | A second service (or embedded, with its own tradeoffs) |
| ANN index | HNSW, cosine ops — sufficient at this scale | HNSW, more tunable, built for larger scale | HNSW, simpler API, less operational maturity |
| Transactional consistency with relational data | Native | None — a submission delete and a vector delete are two separate operations against two separate stores | Same gap |

**Conclusion: pgvector**, for the same reason as the database choice above — this build's embedding volume (tens of chunks per submission) doesn't come close to the scale where a dedicated vector database's extra tuning knobs and throughput outweigh the cost of a second datastore to keep consistent with the first.

## Static analysis: radon + heuristics vs semgrep vs ESLint-via-subprocess

| | radon + hand-rolled heuristics | semgrep | ESLint (subprocess) |
|---|---|---|---|
| Language coverage | radon: Python only. Heuristics (length, nesting, comment ratio, error-handling ratio): language-agnostic, regex/line-based | Multi-language, rule-based pattern matching | JavaScript/TypeScript only |
| Setup for a "never execute submitted code" constraint | Pure static parsing — no risk | Pure static parsing — no risk, but needs vendored rules + a binary + a network-free ruleset (registry fetch is a real risk to avoid) | Requires `npm install`-adjacent tooling in some configurations — a red flag against the never-execute invariant if not carefully sandboxed |
| Build-timebox cost | Already a dependency (`radon` is pure Python, `pip install`-only); heuristics are ~150 lines | A real binary dependency, vendored rules, a subprocess call with a timeout — nontrivial for a 30-hour build | A second language runtime just for one analysis dimension |
| What was actually shipped | Both, fully wired and tested | Real, wired to the `semgrep` binary via a subprocess call, local vendored rules only, `settings.enable_semgrep` default **`True`** (Phase 16) | Cut entirely; heuristics cover the cross-language ground ESLint would have |

**Conclusion: radon + heuristics carry code-quality scoring, and semgrep now contributes real antipattern findings — all three are wired.** Semgrep initially shipped gated behind `settings.enable_semgrep` (default off) as a real-but-disabled subprocess call, before Phase 16 flipped the default on once the vendored rule packs (`backend/rules/python-security.yml`, `javascript-security.yml`) and the network-free, timeout-bounded invocation (`app/pipeline/analyzers/semgrep_runner.py`) were confirmed safe for the always-on demo path — see `backend/rules/README.md` for the rule packs and `FUTURE_SCOPE.md` for the Phase 16 changelog entry. ESLint was cut outright in favor of the cross-language heuristic analyzer, since a JS-only tool would have left every non-JS submission with a real coverage gap in exactly the dimension it measures.

**Current state:** `antipattern_score`'s 10% weight is now driven by real semgrep findings on every evaluation (not always 0) — the "highest-value follow-up" this section used to describe is done. `enable_semgrep=False` remains available as a config escape hatch (e.g. an environment without the `semgrep` binary installed), in which case the analyzer still runs but reports 0 findings honestly, per its own `evidence` string.
