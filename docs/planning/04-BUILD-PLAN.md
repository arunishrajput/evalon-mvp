# EVALON — Build Plan

**Version:** 3.0 · **Status:** executable
**Timebox:** 30 hours (H0 → H30). See §D for other runways.

---

## How to use this document

This is the **complete, self-contained build plan**. There is no separate prompt file. Every phase below carries everything needed to execute it: what to read, what files are in scope, what to build, what not to build, and the verification gate that decides whether it's done.

**If you are Claude Code:** you were pointed here by `/CLAUDE.md`. Read §A and §B, then read *your phase section in full*. Skim the rest. Execute exactly one phase, then stop.

**If you are the operator:** you never paste a phase into the terminal. You say *"start the next phase."* See `05-OPERATOR-GUIDE.md`.

---

# §A — The five rules

**Rule 1 — One phase per session, per context.**
A phase is one Claude Code session, one context window, one commit, one verification gate. Never start a second phase in the same session, even a small one, even if there's time left. `/clear` between every phase. A context carried across phases produces worse code than a fresh one — the model starts pattern-matching its own earlier output instead of reading the spec.

**Rule 2 — Demo-safe at every checkpoint.**
After every phase, `make up && make seed` must produce something showable to a judge. Not complete. *Showable.* Tag it. If a phase ends broken, fix it or revert before starting the next. You must never be more than one phase away from a working demo.

**Rule 3 — Tier gates are hard.**
No Tier 1 work until Tier 0 is demo-safe. No Tier 2 until Tier 1 is demo-safe. The mentor chatbot is the most seductive feature in this spec and the least valuable to the score. It is Phase 14 for a reason.

**Rule 4 — A phase is not done because the code exists.**
It is done when its verification gate has been *run* and its real output pasted. "Should work" is not a state. "Tests pass" without output is not evidence.

**Rule 5 — `PROGRESS.md` is the only carried context.**
Everything else is re-read from these docs each session. Which means: if a fact isn't in `PROGRESS.md`, the next session doesn't know it. Write it down at the time, not at hour 29.

---

# §B — Phase ledger

The authoritative status of each phase lives in `/PROGRESS.md`. This table is the map; that one is the pointer.

| # | Phase | Hours | Tier | Requires | Tag on completion |
|---|---|---|---|---|---|
| 0 | Recon spike + scaffold | H0–1.5 | — | nothing | `phase-0-scaffold` |
| 1 | Infrastructure + health | H1.5–3 | T0 | 0 | `demo-safe-1` |
| 2 | Data layer + seed | H3–5 | T0 | 1 | `demo-safe-2` |
| 3 | Model queue + LLM provider | H5–7 | T0 | 1 | `demo-safe-3` |
| 4 | Auth + hackathons + criteria | H7–9 | T0 | 2, 3 | `demo-safe-4` |
| 5 | Event bus + SSE + ARQ | H9–10.5 | T0 | 4 | `demo-safe-5` |
| 6 | Submissions + ingestion | H10.5–12.5 | T0 | 5 | `demo-safe-6` |
| 7 | Static analysis + RepoContext | H12.5–14 | T0 | 6 | `demo-safe-7` |
| 8 | Agents + graph + resilience | H14–16.5 | T0 | 3, 7 | `demo-safe-8` |
| 9 | Scoring + report + rankings | H16.5–19 | T0 | 8 | `demo-safe-9` **TIER 0 GATE** |
| 10 | Design system + Verdict + shell | H19–21 | T0 | 4 | `demo-safe-10` |
| 11 | Submit flow + progress stream | H21–22.5 | T0 | 10, 6 | `demo-safe-11` |
| 12 | Evaluation page | H22.5–24.5 | T1 | 11, 9 | `demo-safe-12` **TIER 1 GATE** |
| 13 | Admin dashboard + rankings | H24.5–26.5 | T1 | 12 | `demo-safe-13` |
| 14 | Mentor chatbot *(cuttable)* | H26.5–28 | T2 | 12 | `demo-safe-14` |
| 15 | Docs, ADRs, rehearsal, freeze | H28–30 | — | 12 | `v1.0-demo` |

**Contingency.** There is no separate buffer phase. Phase 14 *is* the buffer — cutting it returns 90 minutes to polish and rehearsal, which is almost always the better trade. See §C.

**Phase-to-stage mapping**, for the phase reports and the pitch narrative:

```
Recon        P0            Pipeline      P5  P6  P7
Foundation   P1  P2        Intelligence  P8  P9
Model        P3            Interface     P10 P11 P12 P13
Core API     P4            Bonus         P14      Ship  P15
```

---

# §C — Cut ladder

When behind, cut in this order. Cut early, cut loudly, and put every cut in `FUTURE_SCOPE.md` **with its reason** in the same commit.

1. Side-by-side comparison view *(the API can stay; the UI goes)*
2. Mentor chatbot *(all of Phase 14)*
3. PDF print stylesheet *(the report reads fine on screen)*
4. CSV export
5. Semgrep *(radon + heuristics carry code quality alone)*
6. Innovation agent *(two agents still demonstrate the architecture)*
7. Admin live dashboard *(a static stats page is 80% of the impact)*

**Never cut, at any cost:** the Verdict component · the evidence popover · graceful degradation · the SSE progress stream · the seed script. Those five *are* the demo.

---

# §D — Other runways

| Runway | Approach |
|---|---|
| **24h** | Cut Phases 13 and 14 entirely. Tier 0 + evaluation page + degradation only. Gates move to H16 / H20. |
| **30h** | This plan as written. |
| **48h** | Same order, 1.6× the hours. Spend the surplus on tests, a fourth agent, and real ESLint — not on new features. |
| **1 week+** | Restore the deferred set: nginx, Vercel, refresh rotation, weasyprint, private repos, CI. |

---

# §E — Parallel track *(operator, not Claude Code)*

Work that doesn't need a session. Batch it into the gaps:

- Pull both models and vendor the semgrep rules **before travelling**. Verify with wifi off.
- Vet demo repositories: 2–15MB, <2000 files, ideally Python for the radon path. Clone each locally and time it. Record the numbers in `PROGRESS.md` → Environment facts.
- Draft the 4-minute pitch after Phase 9, when you know what actually exists.
- Screenshot at every demo-safe tag. They become README assets and insurance against a late regression.

---
---

# PHASE 0 — Recon spike + scaffold

**H0–1.5 · No tier · Requires: nothing · Tag: `phase-0-scaffold`**

The highest-value phase in the plan. It kills the one risk that would otherwise kill you at hour 20. **No product code this phase.**

### Read before building
- `docs/planning/00-START-HERE.md` — all 14 deltas
- `docs/planning/02-ARCHITECTURE.md` §1–3, §12 (directory tree)

### Scope
`scripts/spike_ollama.py` · `.gitignore` · `.env.example` · `Makefile` · empty directory tree · `PROGRESS.md` (fill Environment facts only)

### Build

**Part A — the spike. Do this before any project code.**

The entire architecture assumes Ollama runs **natively on the macOS host**, not in Docker, because Docker Desktop on macOS gives containers no Metal access. Prove it:

1. Verify native Ollama: `curl -s http://localhost:11434/api/version`. If it fails, stop and report the exact install/start commands — do not work around it.
2. Confirm both models present via `ollama list`: `qwen2.5-coder:7b` and `nomic-embed-text`. **Do not pull without asking — they are large.**
3. Time a real structured generation. Write `scripts/spike_ollama.py` that POSTs to `/api/generate` with `model=qwen2.5-coder:7b`, `format="json"`, and a prompt requesting a small fixed schema (`project_type`, `primary_language`, `confidence`). Print wall-clock seconds and whether the output parses. Repeat 3×, report the median.
4. Test load/unload control: `GET /api/ps` → `POST /api/generate` with `keep_alive: 0` → `GET /api/ps` again, confirming eviction.
5. Prove container reachability: run a throwaway container and curl `http://host.docker.internal:11434/api/version` from inside it. If it fails, diagnose — usually `OLLAMA_HOST=0.0.0.0:11434` — and report the exact fix.

Report a table: check · result · timing · action required from the operator.

**If step 3's median exceeds 25 seconds, say so loudly.** It changes every timeout downstream and may mean dropping to a smaller model.

**Part B — the scaffold. Only after Part A passes.**

- Directory tree per `02-ARCHITECTURE.md` §12, with empty placeholder files.
- `git init`; a combined Python + Node + macOS `.gitignore` that ignores `workspace/`, `.env`, `__pycache__`, `node_modules`, `.next`.
- `Makefile` with every target stubbed and echoing `not implemented yet`: `up down logs migrate seed test shell ps model-status model-unlock db-reset`.
- `.env.example` with every variable the architecture implies. `OLLAMA_BASE_URL` defaults to `http://host.docker.internal:11434`.

`CLAUDE.md` and `PROGRESS.md` already exist at the repo root. **Do not rewrite them** — only fill in `PROGRESS.md`'s Environment facts table.

### Constraints
- No business logic, no Dockerfiles, no dependencies installed.
- Do not pull Ollama models without asking.

### Verification gate
```
curl -s http://localhost:11434/api/version          # returns a version
python scripts/spike_ollama.py                      # 3 runs, median printed
docker run --rm curlimages/curl -s http://host.docker.internal:11434/api/version
tree -L 3                                           # tree exists
git status                                          # clean after commit
```
Paste the spike table with real numbers.

### Operator check
Read the median generation time yourself. Everything downstream assumes it.

### On completion
1. `PROGRESS.md`: fill Environment facts (median generation time, reachability both ways, models present). Set Phase 0 → `DONE`. Append a phase report block.
2. Commit: `chore(infra): hour-zero ollama spike and project scaffold`
3. Tag: `git tag phase-0-scaffold`

---

# PHASE 1 — Infrastructure + health

**H1.5–3 · Tier 0 · Requires: Phase 0 · Tag: `demo-safe-1`**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §1, §8
- `docs/planning/00-START-HERE.md` deltas 1, 2, 11

### Scope
`docker-compose.yml` · `backend/Dockerfile` · `backend/requirements.txt` · `backend/app/{config,database,main}.py` · `backend/app/api/v1/health.py` · `Makefile`

### Build

**1. `docker-compose.yml` — five services, no more.**

| Service | Notes |
|---|---|
| `postgres` | **`pgvector/pgvector:pg16`** — *not* `postgres:16-alpine`, which has no pgvector. Named volume `evalon_postgres_data`, healthcheck `pg_isready`, init script running `CREATE EXTENSION IF NOT EXISTS vector;` |
| `redis` | `redis:7-alpine`, named volume, healthcheck `redis-cli ping` |
| `backend` | build `./backend`, `mem_limit 2g`, mounts `./workspace:/workspace`, depends_on both healthy |
| `worker` | same image, `command: python -m arq app.jobs.worker.WorkerSettings`, `mem_limit 3g` |
| `frontend` | build `./frontend`, depends_on backend |

Ollama is **not** a service. Include it commented out with a comment block explaining: native on macOS for Metal access; uncomment only on Linux with NVIDIA passthrough. Containers reach it at `OLLAMA_BASE_URL`.

**2. `backend/Dockerfile`** — `python:3.11-slim`, git installed (gitpython needs it), non-root user, no Node, no cairo/pango. Layer-cache `requirements.txt` first.

**3. `backend/requirements.txt`** — pinned versions: fastapi, uvicorn[standard], sqlalchemy[asyncio], asyncpg, alembic, pydantic, pydantic-settings, python-jose[cryptography], passlib[bcrypt], arq, redis, httpx, gitpython, radon, langgraph, pgvector, jinja2, python-multipart, slowapi, structlog, pytest, pytest-asyncio, fakeredis, factory-boy. **No semgrep yet. No weasyprint ever.**

**4. `app/config.py`** — pydantic-settings `Settings`, `.env` loaded, cached accessor. Every value from env with sane defaults. Zero hardcoded literals anywhere else in the codebase.

**5. `app/database.py`** — async engine, `async_sessionmaker`, `get_session` dependency, declarative `Base`. Pool size from settings.

**6. `app/main.py`** — app factory, CORS from settings, structlog JSON logging with a `request_id` middleware, and a global exception handler returning `{"detail": str, "error_code": str}` — never a traceback.

**7. `GET /api/v1/health`** — actually probes each dependency with a short timeout:
```json
{"status": "ok|degraded", "postgres": true, "redis": true, "ollama": true, "version": "0.1.0"}
```
Returns **200 even when degraded**. This endpoint must never be the thing that's down.

**8. `Makefile`** — implement `up`, `down` (**never** `-v`), `logs`, `shell`, `ps`.

### Constraints
- No models, no migrations, no auth this phase.
- `docker compose down -v` must not appear in any target or any command you run. It destroys the database volume.

### Verification gate
```
make up && docker compose ps                                  # five healthy
curl -s localhost:8000/api/v1/health | jq                     # ollama: true
docker compose exec postgres psql -U evalon -c "\dx"          # lists vector
```

### Operator check
`ollama` must read `true` in the health payload — that proves the container reaches the host. If it's `false`, stop; nothing downstream works.

### On completion
1. `PROGRESS.md`: Phase 1 → `DONE`, phase report block, anything surprising into Decisions.
2. Commit: `chore(infra): docker compose, config, health checks, structured logging`
3. Tag: `git tag demo-safe-1`

---

# PHASE 2 — Data layer + seed

**H3–5 · Tier 0 · Requires: Phase 1 · Tag: `demo-safe-2`**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §5 — **the full table specification is there; follow it exactly, not the original spec**
- `docs/planning/00-START-HERE.md` deltas 3, 7

### Scope
`backend/app/models/*` · `backend/alembic/**` · `scripts/seed.py` · `Makefile`

### Build

**1. All twelve SQLAlchemy 2.0 models** (`Mapped` / `mapped_column`, async-safe), one file each under `app/models/`: `user`, `hackathon`, `hackathon_participant`, `criterion`, `submission`, `evaluation`, `agent_result`, `ranking`, `hackathon_stats`, `chat_session`, `chat_message`, `repo_embedding`.

Columns exactly per `02-ARCHITECTURE.md` §5.1. That section already reconciles the original spec with three deliberate deltas — **build from it, not from `07-SPEC-ORIGINAL.md` §5.** Four things that will bite if missed:

- `repo_embeddings`: the JSONB column is **`chunk_metadata`**, not `metadata`. `metadata` is reserved on declarative classes and raises at import time.
- `submissions`: has an `attempt` int defaulting to 1, and a **partial unique index over non-failed rows** instead of a plain `UNIQUE(hackathon_id, user_id)` — so you can resubmit during the demo without resetting the database.
- `submissions.status` has **no `processing` and no `degraded`** value. Degradation is the separate `degraded` boolean + `degraded_reason`. `evaluations.status` is the one that carries `degraded`.
- `agent_results.criterion_id` is a real FK to `criteria`. The aggregator joins on it — without it there is no way to map an agent's score onto a weighted criterion.

UUID primary keys with server-side defaults. All timestamps `timestamptz`. Explicit relationships with `lazy="selectin"` where the API will need them.

**2. One hand-written Alembic migration.** Do **not** rely on autogenerate for the Postgres enum types — Alembic handles them badly. Declare each enum explicitly and create it once. Include `CREATE EXTENSION IF NOT EXISTS vector`, the `VECTOR(768)` column, and every index from §5 **except HNSW**.

Put the HNSW index in a **second migration** with a docstring noting it should run after data exists — building it on an empty table is slower and Postgres ignores it on tiny tables anyway.

**3. `scripts/seed.py`, idempotent** (safe to run twice):
- `admin@evalon.dev` / `admin123`
- `participant1..3@evalon.dev` / `test123`
- hackathon "AI Hackathon 2026", status `active`
- criteria: Code Quality 0.40 → `code_quality`, Innovation 0.35 → `innovation`, Project Understanding 0.25 → `repo_understanding`
- all three participants joined
- print a summary and three **small** suggested demo repos (2–15MB, <2000 files), taken from `PROGRESS.md` → Vetted demo repos.

> `07-SPEC-ORIGINAL.md` §20 suggests `vercel/next.js` as a demo repo. **Do not.** It is ~1GB and 100k+ files — it blows every ingestion cap. Nothing over 50MB goes in the seed output.

**4. `Makefile`** — `migrate`, `seed`, and `db-reset` that drops and recreates the **schema only**. It must not delete the volume.

### Constraints
- No API endpoints this phase.
- No raw SQL string interpolation anywhere.

### Verification gate
```
make migrate                                     # clean from empty
alembic downgrade base && alembic upgrade head   # also clean
docker compose exec postgres psql -U evalon -c "\dt"                  # 12 tables
docker compose exec postgres psql -U evalon -c "\d repo_embeddings"   # vector(768)
make seed && make seed                           # twice, no error, no duplicates
```

### On completion
1. `PROGRESS.md`: Phase 2 → `DONE`, phase report block.
2. Commit: `feat(backend): database schema, alembic migrations, seed script`
3. Tag: `git tag demo-safe-2`

---

# PHASE 3 — Model queue + LLM provider

**H5–7 · Tier 0 · Requires: Phase 1 · Tag: `demo-safe-3`**

The load-bearing phase. Everything downstream sits on this. Do not rush it.

### Read before building
- `PROGRESS.md` — especially the median generation time from Phase 0
- `docs/planning/02-ARCHITECTURE.md` §2, §3
- `docs/planning/00-START-HERE.md` deltas 12, 13

### Scope
`backend/app/core/{exceptions,model_queue}.py` · `backend/app/agents/llm_provider.py` · `backend/app/api/v1/admin.py` · `backend/tests/test_core/` · `Makefile`

### Build

**1. `app/core/exceptions.py`** — `EvalonError` base, plus `ModelUnavailableError`, `RepositoryTooLargeError`, `CloneFailedError`, `EvaluationFailedError`. Each carries an `error_code` and a human-readable message **safe to show a user**.

**2. `app/core/model_queue.py` — `ModelQueueManager`.**

```python
INFERENCE_MODEL = "qwen2.5-coder:7b"
EMBEDDING_MODEL = "nomic-embed-text"

# Redis keys
#   evalon:model:lock      SET NX PX — holder token, 600s TTL
#   evalon:model:current   currently loaded model name
#   evalon:model:waiting   zset, score = priority, for depth + ETA

async def inference_lock(requester_id, priority=2, timeout=300) -> AsyncContextManager
async def embedding_lock(requester_id, timeout=120) -> AsyncContextManager
async def health_check() -> dict   # reachable, models, current, holder, depth, eta
```

Priorities: **P0** evaluation agents · **P1** report generation · **P2** embeddings · **P3** chatbot.

Rules, all mandatory:
- Acquisition polls with backoff and honours the timeout. On timeout it raises `ModelUnavailableError`. It **never blocks forever** and **never raises anything else**.
- Release lives in `finally` and only releases **if the holder token matches** — compare-and-delete via Lua or a WATCH loop. One holder must never release another's lock.
- `EMBED_COEXIST` setting, **default `true`**: when true, `embedding_lock` does *not* unload the inference model. `nomic-embed-text` is 274MB; evicting 4.5GB to make room for it costs a 30–60s reload for no benefit on ≥16GB machines. When false, restore evict-then-load for <16GB hosts. The safety property — never two *large* models — holds either way.
- **Only this file may call Ollama's `/api/ps`, `/api/generate`, `/api/embeddings`.**

**3. `app/agents/llm_provider.py`**

- `LLMProvider` — `generate(prompt, system, json_mode=True, timeout=90)` and `embed(text)`. **Assumes the caller already holds the lock; it must not acquire one.** Any Ollama/HTTP failure is caught and re-raised as `ModelUnavailableError`. Timeout raises `asyncio.TimeoutError`. Nothing else escapes.
- `FakeLLMProvider` — same interface, no network. Returns deterministic, schema-valid JSON keyed off a hash of the prompt, so results are stable across runs. Selected when `settings.LLM_PROVIDER == "fake"`. **Log a WARNING on every fake call** — it must be impossible to use accidentally without noticing.

> `FakeLLMProvider` is a **test double, not a demo prop.** It unblocks the frontend from Phase 10 and makes tests run in milliseconds. If it is ever on screen in front of judges, say out loud that the model host is down and you're on fixtures. Demoing offline *and saying so* is engineering maturity; faking a live evaluation is disqualification territory.

**4. `GET /api/v1/admin/model/status`** — returns `health_check()` verbatim. `Makefile`: `model-status`, and `model-unlock` that deletes the lock key. Document `model-unlock` as the emergency 3am reset.

**5. `tests/test_core/test_model_queue.py`** using fakeredis: acquire and release · second acquire blocks then succeeds · timeout raises `ModelUnavailableError` · holder token prevents foreign release · priority ordering · **three concurrent requesters serialize** (assert no overlap using recorded timestamps).

### Constraints
- No agents, no pipeline this phase.
- No other module may import httpx to call Ollama. Grep and confirm before finishing.

### Verification gate
```
pytest tests/test_core/ -v          # green, paste output
make model-status                   # real live data, not a stub
```
Plus a manual two-terminal test: two processes acquiring, one visibly waiting then proceeding.

### Operator check
Watch the second acquirer wait. This is the demo's load-bearing wall — if serialization is wrong, you find out at hour 20 with an OOM.

### On completion
1. `PROGRESS.md`: Phase 3 → `DONE`. Record the `EMBED_COEXIST` value chosen **and why** in Decisions.
2. Commit: `feat(core): ModelQueueManager, LLM provider, deterministic fake provider`
3. Tag: `git tag demo-safe-3`

---

# PHASE 4 — Auth + hackathons + criteria

**H7–9 · Tier 0 · Requires: Phases 2, 3 · Tag: `demo-safe-4`**

### Read before building
- `PROGRESS.md`
- `docs/planning/01-PRD.md` Epic A
- `docs/planning/02-ARCHITECTURE.md` §8

### Scope
`backend/app/core/security.py` · `backend/app/dependencies.py` · `backend/app/schemas/*` · `backend/app/api/v1/{auth,hackathons}.py` · `backend/tests/test_api/` · `scripts/smoke_api.sh`

### Build

**1. `app/core/security.py`** — bcrypt via passlib, JWT create/decode via python-jose. **One long-lived access token (24h).** No refresh rotation — it is cut for MVP; add the line to `FUTURE_SCOPE.md` in this commit.

Also export `decode_token_from_query(token)` for SSE routes in Phase 5. `EventSource` cannot send an `Authorization` header, so SSE authenticates via query param. Build the decoder now so Phase 5 doesn't invent a second one.

**2. `app/dependencies.py`** — `get_current_user`, `require_admin`, `require_hackathon_owner(hackathon_id)`. **Authorization is a dependency, never an if-statement inside a handler.**

**3. Pydantic v2 schemas** for user, hackathon, criterion, participant. Separate `Create` / `Update` / `Response` models. Response models never leak `hashed_password` — assert this in a test.

**4. Endpoints**

```
POST   /auth/register              POST /auth/login          GET /auth/me
GET    /hackathons                 POST /hackathons                    [admin]
GET    /hackathons/{id}            PATCH /hackathons/{id}    DELETE /hackathons/{id}
PATCH  /hackathons/{id}/status     enforce draft→active→evaluating→finalized
GET    /hackathons/{id}/criteria
POST   /hackathons/{id}/criteria   add one criterion
PUT    /hackathons/{id}/criteria   bulk replace, transactional
POST   /hackathons/{id}/join
GET    /hackathons/{id}/participants                                   [admin, owner]
GET    /hackathons/{id}/submissions                                    [admin, owner]
GET    /admin/hackathons           all hackathons with stats           [admin]
```

`/auth/refresh` and `/auth/logout` appear in `07-SPEC-ORIGINAL.md` §6 and are **cut** — one long-lived token only. All list endpoints take `page` and `page_size`.

- Status transitions: no skips, no reversals, rejected with a message naming both the current and attempted state.
- Criteria: reject unless weights sum to 1.0 ± 0.001, **with a message naming the actual sum**.
- `hackathons.settings` defaults per `02-ARCHITECTURE.md` §5.1 — including `show_rankings_before_finalization: false` and `max_repo_size_mb: 50`, both read by later phases.
- Join: 409 with a clear message if already joined.
- slowapi rate limit on `/auth/*`: 10/min per IP.

**5. `tests/test_api/`** — register+login+me · participant blocked from creating a hackathon · non-owner blocked from editing · weight-sum rejection message · invalid status transition rejected · double join returns 409 · response model omits `hashed_password`.

**6. `scripts/smoke_api.sh`** — a curl script walking register → login → create → criteria → join, printing each status code. This becomes the fast manual check for every later phase.

### Constraints
- No submissions, no pipeline this phase.
- Every error response is `{"detail", "error_code"}`. No FastAPI default error body reaches the client for our own raises.

### Verification gate
```
pytest tests/test_api/ -v           # green
./scripts/smoke_api.sh              # clean against the seeded DB
```

### On completion
1. `PROGRESS.md`: Phase 4 → `DONE`, phase report block.
2. Commit: `feat(backend): jwt auth, hackathon and criteria management, authorization`
3. Tag: `git tag demo-safe-4`

---

# PHASE 5 — Event bus + SSE + ARQ

**H9–10.5 · Tier 0 · Requires: Phase 4 · Tag: `demo-safe-5`**

> **This phase exists on its own for one reason.** SSE built alongside its first consumer gets built three times. Build the transport, prove it with a dev-only emitter, and only then let real producers near it. Nothing in this phase depends on a repository existing.

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §6, §7
- `docs/planning/00-START-HERE.md` deltas 5, 6, 14

### Scope
`backend/app/core/events.py` · `backend/app/api/v1/{stream,dev}.py` · `backend/app/jobs/{worker,queue,tasks}.py` · `backend/tests/test_core/test_events.py`

### Build

**1. `app/core/events.py` — the bus. Nothing else until this works.**

```
publish_event(channel, event_type, data):
    RPUSH  evalon:events:{channel}
    LTRIM  to last 200
    EXPIRE 7200
    PUBLISH to the same channel for live subscribers
    every event carries a monotonic `seq` and an ISO timestamp

subscribe(channel) -> async generator:
    REPLAY the buffered list first, THEN subscribe to pub/sub
    a late-joining client must see the whole timeline
```

The worker and the API are **different containers**. The worker publishes; the API subscribes. This is why the bus goes through Redis and why the replay list exists.

**2. Dev emitter** — `POST /api/v1/dev/emit/{channel}`, guarded by `settings.DEBUG`. This is how the stream gets tested before any real producer exists.

**3. SSE endpoint** — `GET /api/v1/submissions/{id}/status?token=<jwt>`

- **Auth from the query param**, using `decode_token_from_query` from Phase 4. `EventSource` cannot set headers.
- Headers: `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`.
- Heartbeat comment `: ping\n\n` every 15s or proxies drop the connection.
- Close cleanly on terminal events (`completed`, `degraded`, `failed`).
- Reject auth failures **in the body of the stream**, never as a bare 401 the `EventSource` client cannot read.

**4. ARQ skeleton** — `app/jobs/`: `worker.py` with `WorkerSettings(max_jobs=3, job_timeout=900, retry_jobs=True, max_tries=3, keep_result=3600)`; `queue.py` for enqueueing; `tasks.py` with one no-op job that publishes three progress events so the transport is proven end to end, worker → Redis → API → browser.

**MANDATORY, and it applies to every job written from here on:** every job's first statement checks current status and returns early if the work already progressed.

```python
if submission.status not in ALLOWED_ENTRY_STATES:
    logger.info("job skipped, already progressed", extra={"submission_id": ...})
    return
```

Retries are on. Without this guard a retried pipeline writes a second set of agent results and rankings go wrong in a way you will not debug at hour 26.

**5. `tests/test_core/test_events.py`** — replay before subscribe · seq is monotonic · LTRIM caps the buffer · a late subscriber receives the full backlog.

### Constraints
- No submission endpoint, no cloning, no agents this phase.
- Do not build a second auth path for SSE. Reuse Phase 4's decoder.

### Verification gate
```
pytest tests/test_core/test_events.py -v
# terminal 1:
curl -N "http://localhost:8000/api/v1/dev/stream/testchannel"
# terminal 2:
curl -X POST localhost:8000/api/v1/dev/emit/testchannel -d '{"type":"progress","pct":40}'
# then reconnect terminal 1 and confirm the event replays
```

### Operator check
Reconnect the stream after events have fired. You must see the whole timeline, not just what arrives next. That property is what makes a mid-demo refresh safe.

### On completion
1. `PROGRESS.md`: Phase 5 → `DONE`, phase report block.
2. Commit: `feat(core): redis event bus, sse transport, arq worker skeleton`
3. Tag: `git tag demo-safe-5`

---

# PHASE 6 — Submissions + ingestion + file processing

**H10.5–12.5 · Tier 0 · Requires: Phase 5 · Tag: `demo-safe-6`**

### Read before building
- `PROGRESS.md` — the vetted demo repos are listed there
- `docs/planning/02-ARCHITECTURE.md` §4 (stages 0–2), §6.1 (event contract), §8
- `docs/planning/00-START-HERE.md` delta 7
- `docs/planning/07-SPEC-ORIGINAL.md` §7 stages 0–2 — the authoritative stage logic
- `docs/planning/01-PRD.md` Epic B

### Scope
`backend/app/api/v1/submissions.py` · `backend/app/pipeline/{ingestion,file_processor}.py` · `backend/app/jobs/tasks.py` · `backend/tests/test_pipeline/`

### Build

**1. `POST /api/v1/submissions`**
- Validate the GitHub URL by regex **and** an unauthenticated GitHub API existence check before any clone.
- Reject private/missing with exactly: *"That repository is private or doesn't exist."* Never "Invalid input."
- Confirm the hackathon is `active` and the user has joined.
- Create the record, enqueue `ingest_repository`, **return in under 500ms** with `submission_id`. All work is queued.
- Also: `GET /submissions/{id}`, `DELETE /submissions/{id}` (owner only, pre-evaluation).

**2. `app/pipeline/ingestion.py`**
- gitpython clone into `/workspace/repos/{submission_id}/` with `depth=1`, `single_branch`, no submodules, 120s timeout.
- Enforce **during the walk**: 50MB total, 5000 files. Skip `.git`, `node_modules`, `venv`, `__pycache__`, `dist`, `build`, binaries over 1MB, and **all symlinks**.
- Every path is resolved and checked against the clone root with `Path.resolve().is_relative_to(root)` **before any read**.
- Emit progress events at each step. Failures raise the typed exceptions from Phase 3, update status, emit a human-readable error event, and stop cleanly.

**3. `app/pipeline/file_processor.py`**
- File tree summary; language breakdown by extension and line count; project type from manifest files; dependency extraction.
- README parsing with a 0–100 quality score across: description, setup instructions, usage, demo link, architecture notes, license.
- `tech_stack` list persisted to `submissions.tech_stack`.

**4. Wire the ingest job** so status moves `pending → cloning → analyzing`, recording `clone_completed_at`, with progress events at each transition published to `evalon:progress:{submission_id}`.

Use the exact stage names and event shapes from `02-ARCHITECTURE.md` §6.1 — `cloning`, then `analyzing`. Do not invent stage names; the frontend's `ProgressStream` matches on them.

**5. `tests/test_pipeline/`** — URL validation accepts/rejects the right shapes · size cap trips · file-count cap trips · symlink skipped · path escape attempt blocked · README scorer against a fixture.

### Constraints
- **NEVER execute anything from the cloned repository.** No install, no build, no scripts. Read as text only. This is P4 and it is also the answer to "how do you handle malicious submissions."
- No static analysis, no AI agents this phase.

### Verification gate
```
pytest tests/test_pipeline/ -v
# submit a real small public repo (from PROGRESS.md's vetted list) and watch:
curl -N "http://localhost:8000/api/v1/submissions/{id}/status?token=..."
```
Confirm: ≥6 progress events with **monotonically increasing** `progress_pct`; a populated file/language/tech-stack summary in the logs; killing and reconnecting the stream mid-run replays with **no duplicates**.

### Operator check
`curl -N` the stream in one terminal while submitting in another. This is the demo's backbone — Act 1 is exactly this view.

### On completion
1. `PROGRESS.md`: Phase 6 → `DONE`. Record real clone + process timings per demo repo in Environment facts.
2. Commit: `feat(pipeline): submissions, repository ingestion, file processing`
3. Tag: `git tag demo-safe-6`

---

# PHASE 7 — Static analysis + RepoContext

**H12.5–14 · Tier 0 · Requires: Phase 6 · Tag: `demo-safe-7`**

> This report **is** the fallback scorer's only input. If the AI layer is dead, everything the participant sees comes from here. It must stand on its own.

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §4
- `docs/planning/00-START-HERE.md` deltas 9, 10
- `docs/planning/07-SPEC-ORIGINAL.md` §7 stage 3

### Scope
`backend/app/pipeline/{static_analysis,context_builder}.py` · `backend/rules/` · `backend/tests/test_pipeline/` · `backend/tests/fixtures/sample_repo/`

### Build

**1. `app/pipeline/static_analysis.py`** — all analyzers behind one orchestrator that **never propagates an exception**. A failed analyzer contributes nulls and a note.

| Analyzer | What it produces |
|---|---|
| **Python** | radon `cc` (per-function cyclomatic complexity, count over threshold 10), radon `mi` (maintainability index), docstring coverage via `ast` |
| **All languages** *(heuristic — this replaces ESLint, which is cut because it needs Node in the backend image)* | file length distribution, function length via brace/indent heuristics, max nesting depth, comment ratio, TODO/FIXME density, try/catch presence vs risky call sites (network, file, parse, db) |
| **Structure** | tests dir, CI config, Dockerfile, `.env.example`, `.gitignore` quality, LICENSE, README score from Phase 6 |
| **Secrets** | small local regex scanner: AWS keys, private key headers, long high-entropy strings assigned to a name containing key/token/secret |
| **Semgrep** *(optional)* | behind `settings.ENABLE_SEMGREP`, default **false**. **Local vendored rules only** under `backend/rules/` — never fetch the registry at runtime, hackathon wifi will fail. Hard 60s timeout, failure non-fatal. |

**2. `StaticAnalysisReport` as a Pydantic model.** Every metric carries its raw value **and a pre-rendered human-readable evidence string**, because the fallback scorer must emit evidence, not just numbers:

```python
complexity_over_threshold = 12
evidence = "12 functions exceed cyclomatic complexity 10 (worst: parse_config, 24)"
```

**3. `app/pipeline/context_builder.py` — `RepoContext`** assembling: file tree summary, language breakdown, dependencies, README content, `StaticAnalysisReport`, and 3–5 representative code samples.

Sampling rule: most significant non-test source files, max 500 lines each, max 5 files, hard-truncated to fit a **2048-token prompt budget**. Never load a whole file into memory — stream and truncate.

**4. Wire into the ingest job.** Static analysis runs inside the `analyzing` status set by Phase 6 — it does not introduce a new status. Emit a progress event per analyzer and record `analysis_completed_at` when the report is assembled.

**5. `tests/test_pipeline/`** — commit a synthetic fixture repo under `tests/fixtures/sample_repo/`, deliberately messy: one long complex function, no docstrings, a fake hardcoded secret, no tests directory. Assert the analyzers detect **each planted flaw**. This fixture is your fast pipeline test forever after — it means you never need a network clone to test the pipeline again.

### Constraints
- No analyzer failure may fail the pipeline. Timeout each one individually.
- No subprocess call to anything not vendored in the image.

### Verification gate
```
pytest tests/test_pipeline/ -v
# a real repo produces a populated report — paste it as JSON
```
**Every metric in that JSON must have a non-empty evidence string.** Grep the output for empty strings before claiming done.

### On completion
1. `PROGRESS.md`: Phase 7 → `DONE`, phase report block.
2. Commit: `feat(pipeline): static analysis, heuristic analyzers, RepoContext builder`
3. Tag: `git tag demo-safe-7`

---

# PHASE 8 — Agents + sequential graph + resilience

**H14–16.5 · Tier 0 · Requires: Phases 3, 7 · Tag: `demo-safe-8`**

The most intricate phase. Its real deliverable is not three agents — it is the proof that **no failure of any kind can crash the pipeline.**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §2, §3, §4
- `docs/planning/01-PRD.md` Epic B
- `docs/planning/00-START-HERE.md` delta 4
- `docs/planning/07-SPEC-ORIGINAL.md` §8 — the agent rubrics and calibration anchors are authoritative there

### Scope
`backend/app/agents/{base,repo_understanding,code_quality,innovation}.py` · `backend/app/agents/prompts/*.j2` · `backend/app/orchestration/{state,nodes,graph}.py` · `backend/tests/test_agents/`

### Build

**1. `app/agents/base.py`**

```python
EvidenceItem(finding, impact, file_ref)

class AgentResult(BaseModel):
    agent_id: str
    score_raw: float          # 0-100
    confidence: float         # 0-1
    evidence: List[EvidenceItem]
    top_evidence: List[str]   # two strings, for the Verdict component
    strengths: List[str]
    weaknesses: List[str]
    reasoning: str
    abstained: bool = False
    abstain_reason: Optional[str] = None
    fallback_used: bool = False

    @classmethod
    def abstain(cls, agent_id, reason, fallback_used=False) -> "AgentResult": ...
```

The constructor is a classmethod named **`abstain(...)`** — *not* `abstained`, which `07-SPEC-ORIGINAL.md` §8 uses and which is already a field. Pydantic v2 will not allow a method to shadow a field.

> **The `score_raw = 50.0` trap.** The spec's abstain constructor initialises `score_raw=50.0`, `confidence=0.0`, `top_evidence=[]`. Those are placeholders, not a score. **Phase 9's aggregator must overwrite both** — if it ever reads `score_raw` from an abstained result, every degraded evaluation silently returns 50 with no evidence. That is a plausible-looking number with nothing behind it, which is precisely what the product thesis exists to prevent. Leave a comment saying so at the constructor.

`BaseEvaluator.safe_evaluate()` wraps `evaluate()` with: 90s timeout → JSON parse → Pydantic validation → **one retry** with a "return valid JSON only" nudge → then abstain. **It returns an `AgentResult` on every path and raises nothing, ever.**

**2. Jinja2 prompts under `app/agents/prompts/`.** Each contains: the explicit output schema; the instruction *"describe only what you can directly observe in the provided material — do not invent features, files, or capabilities"*; one short worked example; and an instruction to fill `top_evidence` with the **two most specific, most quantified** findings.

- `repo_understanding.j2` — project goals, audience, technical approach, architecture pattern, key technologies, demo maturity, clarity score.
- `code_quality.j2` — receives the `StaticAnalysisReport`. Weights stated in the prompt: complexity 30, modularity 25, docs 20, error handling 15, anti-patterns 10. Explicit: *do not invent findings absent from the report; your job is to interpret the measurements, not produce new ones.*
- `innovation.j2` — problem originality 25, solution creativity 30, technical sophistication 25, execution 20, with the calibration anchor: **50 is a competent unremarkable CRUD app; 70+ needs genuine creativity; 90+ needs an approach a senior engineer would find impressive.**

**3. The three agents**, each subclassing `BaseEvaluator`.

**4. `app/orchestration/`** — `state.py` (`EvaluationState` TypedDict), `nodes.py`, `graph.py`. Strictly sequential per `02-ARCHITECTURE.md` §4.

Node order, exactly: `build_context → acquire_model_lock → repo_understanding → code_quality → innovation → release_model_lock → aggregate → generate_report → comparative → save_results → cleanup`. The comparative node runs **after** the lock is released — it needs no LLM.

- `acquire_model_lock_node` holds **P0 across all three agents** — acquire once before agent 1, release once after agent 3, not per agent. On lock timeout it does *not* fail: it marks all three agents abstained with `ModelUnavailableError` and skips to `aggregate`, emitting `stage=model_waiting`.
- `release_model_lock_node` runs on **every path, including failure**. Model the graph so this is structurally guaranteed, not merely hoped for.
- Every node writes `EvaluationState` per `07-SPEC-ORIGINAL.md` §7: `submission_id, hackathon_id, repo_context, agent_results, errors, completed_agents, model_lock_acquired, pipeline_start_time`.
- Status moves to `evaluating` on entry and `completed` (or `failed`) at `save_results`; set `degraded` + `degraded_reason` on the submission and `evaluations.agents_completed` / `agents_abstained` alongside.
- Every agent node catches `ModelUnavailableError`, `asyncio.TimeoutError`, and bare `Exception`, converting each into an abstained result with a **distinct human-readable reason**, emitting a degraded SSE event, and continuing.
- Log agent start and end with timestamps and duration. This is how sequential execution gets *proved* at the gate, and how judges see the pipeline is real.

> **TIMEBOX: if LangGraph fights you for more than 20 minutes, stop.** Implement the exact same node sequence as a plain `async def run_pipeline()` chain behind the same `(state) -> state` signatures, tell the operator, and record it in `PROGRESS.md` → Decisions for ADR-003. "We chose the simpler orchestration for a single linear path" is a better answer than a half-working graph. Do not burn an hour on graph API friction.

**5. `tests/test_agents/`** — valid result against `FakeLLMProvider` · malformed JSON retries once then abstains · timeout abstains · arbitrary exception abstains · **lock timeout abstains all three and the pipeline still reaches cleanup**.

### Constraints
- **No exception escapes an agent node.** Test this explicitly with an injected `raise`.
- No agent calls Ollama directly. Only via `LLMProvider`, only under the lock.
- Do not run agents in parallel — not with `asyncio.gather`, not with parallel graph branches. Concurrent inference means duplicate model loads means OOM.

### Verification gate
```
LLM_PROVIDER=fake pytest tests/test_agents/ -v      # green, under 10s
# then, against real Ollama, run one full evaluation and paste the agent log lines
```
Three things must be true and pasted:
1. Log timestamps show **zero overlap** between agents.
2. With a deliberate `raise` injected into `code_quality`, the evaluation still completes as `degraded` with a valid score.
3. The graph reaches `cleanup_node` on every path, including the lock-timeout path.

### Operator check
Read the timestamps yourself. Then break an agent on purpose and watch it survive. This is Act 3 of the demo, rehearsed early.

### On completion
1. `PROGRESS.md`: Phase 8 → `DONE`. Record **real per-agent timings** in Environment facts. If LangGraph was swapped out, record it in Decisions.
2. Commit: `feat(agents): sequential evaluation graph with graceful degradation`
3. Tag: `git tag demo-safe-8`

---

# PHASE 9 — Scoring, report, comparative, rankings, stats

**H16.5–19 · Tier 0 · Requires: Phase 8 · Tag: `demo-safe-9` — TIER 0 GATE**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §4 (fallback formula), §5.3–5.4 (report + comparative schemas)
- `docs/planning/01-PRD.md` Epics B, C, D
- `docs/planning/07-SPEC-ORIGINAL.md` §6 (compare + dashboard response shapes), §8 (ComparativeAgent reference implementation)

### Scope
`backend/app/scoring/{aggregator,normalizer,report_generator}.py` · `backend/app/agents/comparative.py` · `backend/app/jobs/tasks.py` · `backend/app/api/v1/{evaluations,rankings,dashboard}.py` · `scripts/seed.py` · `backend/tests/test_scoring/`

### Build

**1. `app/scoring/aggregator.py`** — weighted sum over criteria, with confidence weighting for completed agents.

**The fallback.** For any abstained agent, compute the criterion score purely from `StaticAnalysisReport` using **exactly** this formula:

```
complexity      30%   clamp(100 - 4 × functions_over_cc10, 0, 100)
modularity      25%   f(avg file length, dir depth, file count balance)
docs            20%   60 × docstring_ratio + 40 × (readme_score / 100)
error_handling  15%   clamp(100 × try_blocks / risky_call_sites, 0, 100)
antipattern     10%   clamp(100 - 10 × semgrep_findings, 0, 100)
```

Each component emits **its own evidence string**, so a fallback score is still evidence-backed. Put this formula in the module docstring verbatim — it goes into `ARCHITECTURE.md` unchanged and judges will ask about it. An auditable formula is a feature, not an admission.

**HARD RULE:** refuse to emit a criterion score with an empty evidence array. Raise in tests; log an error and synthesise from static analysis in production.

**Status rules:** any fallback → `degraded`. All three abstained → `failed` with a clear message and an admin retry path. **Never `failed` while any agent succeeded.** `final_score` is non-null for every `degraded` evaluation.

**2. `app/scoring/normalizer.py`** — `percentile = submissions_below / total × 100`. Handle: single submission, all-tied scores, empty pool. **No division by zero, no NaN reaching the API.**

**3. `app/agents/comparative.py`** — pure SQL and arithmetic, **no LLM**. Output shape is `ComparativeResult` per `02-ARCHITECTURE.md` §5.4; `07-SPEC-ORIGINAL.md` §8 has a reference implementation including the exact percentile tier thresholds. Covers: pool stats (average, median), rank, percentile with label, shared vs unique tech stacks, per-criterion comparison, template-generated summary, and `sufficient_data = pool >= 3`.

**4. `app/scoring/report_generator.py`** — the report JSON per `02-ARCHITECTURE.md` §5.3, with the `comparative` block from §5.4 nested under its `comparative` key. Follow those schemas exactly; the frontend types are generated from them in Phase 10.

Two fields on `scores.by_criterion` are additions to the original spec and are load-bearing: **`derivation`** (`ai` | `fallback`) drives the Verdict's colour, and **`top_evidence`** (exactly two strings) is what makes the Verdict's 2-tuple renderable at all. For an abstained agent both come from the fallback formula's per-component evidence strings — never leave them empty.

**5. Jobs** — `recompute_rankings` and `update_hackathon_stats` (score histogram in 10-point buckets, tech-stack frequency, average, top-5 preview), both emitting to `evalon:dashboard:{hackathon_id}`. Both idempotent, per the Phase 5 rule.

**6. Endpoints**

```
GET  /evaluations/{submission_id}                 owner or admin
GET  /evaluations/{submission_id}/agents
POST /evaluations/{submission_id}/retry           admin
GET  /rankings/{hackathon_id}                     enforce the finalization gate
GET  /rankings/{hackathon_id}/me
POST /hackathons/{id}/finalize                    only when all evaluations settled
GET  /dashboard/{hackathon_id}                    admin
GET  /dashboard/{hackathon_id}/stream             admin SSE, ?token= auth
GET  /compare/{hackathon_id}?submission_ids=a,b,c max 3
GET  /admin/queue/status                          admin — ARQ job state
```

Response shapes for `/compare` and `/dashboard` are specified in `07-SPEC-ORIGINAL.md` §6 — match them.

**Finalization lives on `rankings`, not on `hackathons`.** `POST /hackathons/{id}/finalize` sets `finalized = true`, `finalized_at`, and `finalized_by` on every ranking row for that hackathon, in one transaction, and only once every evaluation has settled (`completed` or `failed`). With `hackathons.settings.show_rankings_before_finalization = false` and `finalized = false`, `GET /rankings/{id}` returns **403 for participants, 200 for the owning admin**.

Populate `rankings.computation_metadata` with how the rank was derived — pool size, tie handling, the score used. This is the column that makes a disputed result answerable, which is Priya's whole reason for using Evalon.

**7. Extend `scripts/seed.py` with `--with-evaluations`** — three fully evaluated submissions using `FakeLLMProvider`, so the frontend has real data from H19 without waiting on the model. **Print clearly that these are seeded fixtures.**

> This flag is what unblocks Phases 10–13. Do not skip it, and do not let it produce data that looks different in shape from a real evaluation — the frontend is built against it.

**8. `tests/test_scoring/`** — weighted math against hand-computed values · fallback formula exactness · degraded status rules · percentile edge cases (pool of 1, 2, 3, 47; all-tied) · `sufficient_data` false below 3 · finalization gate blocks participants before and allows after.

### Verification gate — **TIER 0**
```
pytest tests/test_scoring/ -v
make seed -- --with-evaluations
curl -s localhost:8000/api/v1/evaluations/{id} | jq
```
Three things must be true and pasted:
1. A complete report with scores, **evidence on every criterion**, and comparative data.
2. A degraded evaluation has a non-null `final_score` and evidence on every criterion.
3. Participants get 403 on rankings pre-finalization, 200 after.

### Operator check
**This is the Tier 0 gate.** The backend is now fully demo-able via curl. If you are behind schedule, this is the point at which you still have a defensible story with no frontend at all. Do not proceed to Phase 10 until all three gate conditions are pasted.

### On completion
1. `PROGRESS.md`: Phase 9 → `DONE`. Mark **TIER 0 REACHED** with the timestamp.
2. Commit: `feat(scoring): aggregation with deterministic fallback, reports, rankings, stats`
3. Tag: `git tag demo-safe-9`

---

# PHASE 10 — Design system, Verdict, shell, auth pages

**H19–21 · Tier 0 · Requires: Phase 4 · Tag: `demo-safe-10`**

> `docs/planning/03-DESIGN-SYSTEM.md` is **binding** for this phase and every frontend phase after it. Do not substitute your own visual judgement for it. If something in it seems wrong, say so and wait — do not quietly improve it.

### Read before building
- `PROGRESS.md`
- `docs/planning/03-DESIGN-SYSTEM.md` **IN FULL**

### Scope
`frontend/` (initialize) · `frontend/src/app/globals.css` · `tailwind.config.js` · `frontend/src/lib/{types,api}.ts` · `frontend/src/store/auth.ts` · `frontend/src/components/evaluation/Verdict.tsx` · `frontend/src/components/degradation/*` · `frontend/src/app/{page,auth/*,dev/kitchen-sink}/`

### Build

**1. Next.js 14 App Router**, TypeScript, Tailwind, shadcn/ui initialized. Inter and JetBrains Mono via `next/font`.

**2. `globals.css`** — every token from §2 of the design system, **verbatim**. `font-variant-numeric: tabular-nums` on the mono family, globally. A `prefers-reduced-motion` block setting all durations to 1ms. `tailwind.config.js` extended exactly per the mapping in that doc.

**3. `lib/types.ts`** generated from the backend response shapes (`02-ARCHITECTURE.md` §5.3). `lib/api.ts` — **one** typed fetch wrapper: attaches the token, parses `{detail, error_code}`, maps every `error_code` to a human string in **one place**. `store/auth.ts` — Zustand, token + user, persisted.

**4. THE VERDICT COMPONENT** (`components/evaluation/Verdict.tsx`) — build this **before any page**. Spec is §4 of the design system. Non-negotiable API:

```tsx
interface VerdictProps {
  label: string;
  score: number;
  evidence: [string, string];        // tuple — exactly two, by type
  derivation: 'ai' | 'fallback';
  size?: 'hero' | 'default' | 'compact';
  onExpand?: () => void;
}
```

`evidence` is a **2-tuple** so the type system makes an evidence-free score impossible to render. **Do not relax it to `string[]`.** If the API returns fewer than two items, the aggregator is at fault — the fix belongs in the backend, never in the component.

The measurement rule: 2px tall (3px for hero), **square caps**, fill width = score%, animating from 0 over 700ms after a 100ms delay, instant under reduced motion. Score counts up over 900ms. Tabular figures so the width never shifts.

**5. Degradation components**, all four, exactly per §5 and the copy table in §11: `DegradedBanner`, `AgentAbstainedBadge`, `ModelQueueIndicator`, and the empty/failure state components.

**6. App shell** — 56px top bar, EVALON wordmark in mono 500 with 0.18em tracking, one hairline beneath, user menu. Admin routes get the 200px label-styled rail.

**7. Pages** — landing (hero line: *"Every score traces to evidence in the repository."*), `/auth/login`, `/auth/register`, role-based redirect after login.

**8. `/dev/kitchen-sink`** — a dev-only page rendering **every component in every state** from the §6 degradation matrix. This is how the degradation states get confirmed without triggering each one for real, and it is the fastest way to catch a token that was mistyped.

### Constraints
- No localStorage for anything but the auth token.
- **No component invents a color.** Tokens only. Grep for hex literals before finishing.
- Do not scaffold the evaluation or dashboard pages this phase.

### Verification gate
```
npm run build                      # clean
npm run dev
```
Then, in a browser: `/dev/kitchen-sink` shows every row of the §6 matrix with correct colors · `Verdict` renders at all three sizes with the rule animating · login works end to end against the seeded admin and redirects by role · zero console errors.

### Operator check
Open `/dev/kitchen-sink` and **look at it**. This is your first real read on whether the design lands. If it reads as a generic dark AI dashboard, say so now — it is far cheaper to fix here than at Phase 12.

### On completion
1. `PROGRESS.md`: Phase 10 → `DONE`, phase report block.
2. Commit: `feat(frontend): design tokens, Verdict component, degradation states, app shell`
3. Tag: `git tag demo-safe-10`

---

# PHASE 11 — Submit flow + progress stream

**H21–22.5 · Tier 0 · Requires: Phases 10, 6 · Tag: `demo-safe-11`**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §6.1 — the event contract this hook consumes
- `docs/planning/03-DESIGN-SYSTEM.md` §5 (ProgressStream), §6, §8, §11
- `docs/planning/01-PRD.md` Epic B

### Scope
`frontend/src/hooks/useEvaluationStream.ts` · `frontend/src/components/evaluation/ProgressStream.tsx` · `frontend/src/app/participant/{hackathons,submit}/`

### Build

**1. `hooks/useEvaluationStream.ts`** — `EventSource` against the **backend origin directly**, not through a Next rewrite (rewrites buffer and break SSE in dev). Token in the query string. Reconnect with exponential backoff capped at 10s. **Dedupe by `seq`.** Tear down on terminal events. Never throw into a render.

**2. `/participant/hackathons`** — list of joinable/joined hackathons with status.

**3. `/participant/submit/[hackathonId]`** — GitHub URL field with live format validation and a repository preview (name, description, language, size) pulled from the public GitHub API. Submit → **immediate redirect** to the evaluation route. No blocking spinner.

**4. `ProgressStream.tsx`** — exactly per design system §5.
- Numbered rows, mint checks for done, pulsing signal for active, graphite for pending, elapsed time right-aligned and tabular.
- Stage rows map to the stage names in `02-ARCHITECTURE.md` §6.1. Render a human label per stage; never render the raw stage key.
- `model_waiting` turns the active row amber: *"AI is finishing another evaluation. You're next in queue."*
- The commit animation: 4px rise + fade over 160ms, staggered 60ms.
- On completion the whole thing collapses to `EVALUATED IN 2m 34s · 6 STAGES · 0 DEGRADED` behind a caret.
- `aria-live="polite"` on the region; `assertive` on completion.

**5. A minimal evaluation route** at `/participant/evaluation/[submissionId]` that renders **only** the `ProgressStream` plus a placeholder for the report. Phase 12 fills it in. This keeps the redirect target real without pulling the whole report page into this context.

### Constraints
- Do not build the report page, the radar, or the popover this phase.
- Do not touch admin pages.

### Verification gate
Submit a real repo in the browser and watch the stream advance stage by stage to completion. Then: refresh mid-run — the stream **replays** and shows correct state. Kill the network briefly — it reconnects within 3s with **no duplicated timeline entries**. Zero console errors.

### On completion
1. `PROGRESS.md`: Phase 11 → `DONE`, phase report block.
2. Commit: `feat(frontend): submission flow, live progress stream`
3. Tag: `git tag demo-safe-11`

---

# PHASE 12 — Evaluation page

**H22.5–24.5 · Tier 1 · Requires: Phases 11, 9 · Tag: `demo-safe-12` — TIER 1 GATE**

**The most important frontend phase. This page is the demo.**

### Read before building
- `PROGRESS.md`
- `docs/planning/03-DESIGN-SYSTEM.md` §4, §5, §6, §7, §10
- `docs/planning/01-PRD.md` Epic C

### Scope
`frontend/src/app/participant/evaluation/[submissionId]/` · `frontend/src/components/evaluation/{EvidencePopover,ScoreRadarChart,AgentResultCard,CompareCard}.tsx`

### Build

Layout per design system §7:

**1. `DegradedBanner`** when the evaluation is degraded — names the affected agents, explains the consequence, offers a next step, does not apologize.

**2. Hero `Verdict`** with the overall score and its top-2 evidence strings.

**3. `ScoreRadarChart`** — Recharts, **two overlays** (this submission solid `--signal`, field average dashed `--warn`), exact theming from design system §5. Axis labels clickable. 600px max desktop; full-width 320px tall on mobile with 3-character axis labels. A visually-hidden `<table>` twin carries the same numbers.

**4. `EvidencePopover`** — **one component, mounted on both** radar axes and criterion rows. Hover after 200ms on desktop, tap on touch. Shows criterion name, score, and **exactly the top 2 evidence strings**. When `fallback_used`, the header gains an amber `AgentAbstainedBadge` and the section reads `MEASURED SIGNALS` instead of `TOP FINDINGS`.

**5. "How You Compare" cards** — rank, percentile label, delta vs pool average, tech-stack diff. When `sufficient_data` is false: a **neutral graphite card** explaining comparison unlocks at three evaluations. No zeros, no empty chart, no error.

**6. Collapsed `ProgressStream` summary** from Phase 11.

**7. Tabs** — Overview / one per agent / Recommendations, each an `AgentResultCard` with evidence, strengths, weaknesses, file refs, and collapsed full reasoning.

**8. The color legend** from design system §1, rendered once on this page. It converts a color choice into an explainability feature.

**9. Every render path assumes null.** Optional chaining and defaults everywhere. No `NaN`, no `undefined`, no empty axis, no zero-state chart. **A `TypeError` in front of judges is identical to a 500.**

### Constraints
- **No score renders anywhere except through `Verdict`.** Grep at the end and delete any raw score render you find.
- Do not touch admin pages this phase.

### Verification gate — **TIER 1**
Submit a real repo in the browser and land on a complete report. Then verify and report each of:
1. Every criterion opens a popover with exactly 2 findings — desktop hover **and** mobile tap.
2. The radar shows both overlays and is legible at 375px wide.
3. With `LLM_PROVIDER=fake` and an injected agent failure: the page shows the `DegradedBanner` and an abstained badge, and **nothing else looks broken**.
4. Full keyboard path: submit → progress → report → popover.
5. Zero console errors across the whole path.

### Operator check
**This is the Tier 1 gate — the demo now works end to end.** Hand your phone to someone who has never seen Evalon and watch where they hesitate. Fix *that*, not what you assumed was confusing.

**If you are behind schedule at H24.5, stop feature work here.** A polished Tier 1 demo beats a broken Tier 2 one, every time. Cut per §C and spend the remaining time on Phase 15.

### On completion
1. `PROGRESS.md`: Phase 12 → `DONE`. Mark **TIER 1 REACHED** with the timestamp.
2. Commit: `feat(frontend): evaluation report, radar, evidence popover, comparison`
3. Tag: `git tag demo-safe-12`

---

# PHASE 13 — Admin dashboard, rankings, comparison

**H24.5–26.5 · Tier 1 · Requires: Phase 12 · Tag: `demo-safe-13`**

### Read before building
- `PROGRESS.md`
- `docs/planning/03-DESIGN-SYSTEM.md` §5
- `docs/planning/01-PRD.md` Epic D

### Scope
`frontend/src/app/admin/**` · `frontend/src/app/participant/leaderboard/` · `frontend/src/hooks/useDashboardStream.ts` · `frontend/src/components/dashboard/*`

### Build

**1. `/admin/dashboard` — `LiveDashboard.tsx`** with `hooks/useDashboardStream.ts`, same SSE discipline as Phase 11.

| Region | Content |
|---|---|
| Top row | Five `StatCard`s — submitted, completed, in progress, queued, failed. Values count up over 400ms, tabular, **no icons**. |
| Middle left | Score histogram, Recharts `BarChart`, 10-point buckets, signal-colored bars, hairline grid, no gridlines on the value axis. |
| Middle right | Tech-stack frequency as horizontal bars sorted by count. |
| Bottom left | Top-5 preview, live. |
| Bottom right | `ModelQueueIndicator` **expanded** — current model, lock holder, queue depth, estimated wait. |

> Keep the model queue indicator visible during the demo. It is the only place judges can see the resource architecture — the hardest engineering in the project — actually working.

**2. `/admin/hackathons/[id]`** — status badge with guarded transition buttons; submission table (repo, participant, status, score, view report); **"Finalize rankings" disabled until every evaluation has settled**, with a tooltip naming what's still outstanding.

**3. `/admin/hackathons/[id]/rankings`** — ranked table, per-criterion columns as **compact `Verdict`s**, percentile chips, CSV export, row checkboxes feeding compare.

**4. `/participant/leaderboard/[hackathonId]`** — gated by finalization. Current user's row highlighted with `--signal-wash` and a 2px left border, percentile chip. When not yet finalized: the **locked state** from the §6 matrix, not an error.

**5. IF AND ONLY IF ahead of schedule** — `/admin/hackathons/[id]/compare`: 2–3 columns per design system §5, sticky headers, horizontal scroll on mobile, difference highlighting where one submission's strength is another's weakness. **If behind, skip it and write the cut into `FUTURE_SCOPE.md` now**, in this commit.

### Constraints
- Reuse `StatCard`, `Verdict`, `EvidencePopover`. Build **no new score rendering**.
- SSE reconnects silently. A dropped dashboard stream shows the amber `Reconnecting…` strip, never an error page.

### Verification gate
The dashboard updates live while an evaluation runs in another tab, with **no reload and no layout flash** · finalize flips participant leaderboard access immediately · CSV export opens correctly in a spreadsheet · zero console errors.

### On completion
1. `PROGRESS.md`: Phase 13 → `DONE`. If compare was cut, record it in Known broken / deferred.
2. Commit: `feat(frontend): admin live dashboard, rankings, finalization`
3. Tag: `git tag demo-safe-13`

---

# PHASE 14 — Mentor chatbot *(cuttable)*

**H26.5–28 · Tier 2 · Requires: Phase 12 · Tag: `demo-safe-14`**

> **DECISION GATE — read this before starting.**
> If anything in Phases 10–13 is rough, **skip this phase entirely.** Mark it `CUT` in `PROGRESS.md`, write it into `FUTURE_SCOPE.md` as *"RAG mentor — designed and specified, deferred to protect demo reliability,"* and spend the 90 minutes on polish and rehearsal instead. A judge reading that sentence sees engineering judgement. A judge watching a chatbot hang sees the opposite. **This phase is the schedule's only buffer — spending it is a choice, not a default.**

### Read before building
- `PROGRESS.md`
- `docs/planning/02-ARCHITECTURE.md` §2, §5.5 (mentor prompt + lock choreography), §8
- `docs/planning/03-DESIGN-SYSTEM.md` §6
- `docs/planning/01-PRD.md` Epic C3
- `docs/planning/07-SPEC-ORIGINAL.md` §9 — authoritative on mentor behaviour

### Scope
`backend/app/embedding/*` · `backend/app/chatbot/*` · `backend/app/api/v1/chat.py` · `frontend/src/app/participant/mentor/`

### Build

**1. `app/embedding/`** — chunker (README, file tree summary, per-agent findings, report sections; overlapping windows), embedder using the **embedding lock**, retriever doing pgvector cosine search.

**RETRIEVAL IS SCOPED IN SQL:** `WHERE submission_id = :caller_submission_id`. Enforce it **in the query, never in application logic.** This is a privacy boundary — a participant's chatbot context must never contain another participant's code.

ARQ job `generate_embeddings` runs after the pipeline. If the embedding lock times out: log a warning, skip, leave the mentor gracefully unavailable. **Never crash.**

**2. `app/chatbot/`** — context assembly using the system prompt in `02-ARCHITECTURE.md` §5.5 verbatim, last 10 messages of history, top-5 retrieved chunks.

```
POST /chat/{submission_id}/sessions      create or get session
POST /chat/{submission_id}/messages      SSE token stream
GET  /chat/{submission_id}/history
GET  /chat/{session_id}/pending          polled after a 202
```

**Lock choreography, in this order** (§5.5) — getting it wrong deadlocks the mentor behind an evaluation:
embedding lock → embed the query (~200ms) → **release** → pgvector retrieval (no lock needed) → inference lock at **P3** → stream → release.

Inference lock unavailable within 30s → HTTP **202** `{status: "queued", retry_after: 30}` with a human message; the frontend polls `/pending`. Never a 500, never a hang, and never time out the SSE connection.

**Availability checks before the mentor opens:** evaluation complete · at least one `repo_embedding` row exists. Embeddings missing → *"Your mentor is being prepared."* Evaluation degraded → the mentor still works, with *"Your mentor has limited context due to a partial evaluation. It can still help you."*

Streaming format: `data: {"token": "...", "done": false}`, final event `data: {"token": "", "done": true, "message_id": "uuid"}`. Persist the complete response to `chat_messages` after streaming, with `retrieved_chunks` populated — that column is what makes P5 inspectability real.

**3. `/participant/mentor/[submissionId]`** — left panel: condensed evaluation summary + comparative card. Right panel: chat with the `ModelQueueIndicator` inline. Suggested openers: *"Why did I score lower on Innovation?"* · *"What did teams above me do differently?"* · *"What should I fix first?"* Not-ready state: `MentorUnavailableState` per the §6 matrix. Queued state: composer disabled with *"Mentor is waiting for the model."*

### Verification gate
1. A message sent **during an active evaluation** shows the queued state and is answered afterwards, with no error.
2. With embeddings absent, the page shows the preparing state.
3. Answers reference the participant's **actual findings**, not generic advice.
4. A participant cannot retrieve another submission's chunks — **write a test that asserts this.**

### On completion
1. `PROGRESS.md`: Phase 14 → `DONE` or `CUT`.
2. Commit: `feat(chatbot): embeddings, scoped rag retrieval, queue-aware mentor`
3. Tag: `git tag demo-safe-14`

---

# PHASE 15 — Documentation, ADRs, rehearsal, freeze

**H28–30 · Requires: Phase 12 · Tag: `v1.0-demo`**

Judges read README and ADRs. Most teams have neither. This phase is what makes the build read as engineering rather than a weekend hack.

### Read before building
- `PROGRESS.md` **in full, including the phase report log** — this is the raw material for the phase reports and ADRs
- `docs/planning/07-SPEC-ORIGINAL.md` §12 — the authoritative list of what each document must contain
- the rest of `docs/planning/`

### Scope
`README.md` · `SETUP.md` · `ARCHITECTURE.md` · `RESEARCH.md` · `FUTURE_SCOPE.md` · `DEBUGGING_GUIDE.md` · `docs/decisions/ADR-00{1..6}.md` · `docs/reports/`

### Write

**1. `README.md`** — opens with the thesis: *"Every score traces to evidence in the repository."* Then: the problem in three sentences, what Evalon does, screenshot placeholders with captions describing what each shows, feature list, tech stack table, quick start, env reference, license. **Do not bury the thesis under a badge wall.**

**2. `SETUP.md`** — prerequisites and true minimum hardware (16GB minimum / 24GB recommended). A prominent section: **why Ollama runs natively, not in Docker**, with the Metal explanation. Model pull instructions. First-run expectations (cold load 30–60s). Cloud notes. Troubleshooting.

**3. `ARCHITECTURE.md`** — Mermaid diagrams: system overview, evaluation sequence, ER diagram, model queue state machine. Technology justifications. **The fallback scoring formula verbatim** from the aggregator docstring. Data flow narrative.

**4. `RESEARCH.md`** — honest comparisons, each with a stated conclusion: FastAPI vs Django vs NestJS · Postgres+pgvector vs Mongo vs Qdrant · ARQ vs Celery vs RQ · LangGraph vs CrewAI vs custom · Ollama vs vLLM vs hosted API · radon/semgrep/ESLint. Say what you'd choose differently at scale.

**5. `docs/decisions/ADR-001..006`** — Status | Context | Decision | Consequences.

| ADR | Decision |
|---|---|
| 001 | FastAPI over Django/NestJS |
| 002 | PostgreSQL + pgvector over Mongo/Qdrant |
| 003 | LangGraph over CrewAI/custom *(record honestly if the escape hatch was taken)* |
| 004 | ARQ over Celery/RQ |
| 005 | Static-analysis-grounded scoring |
| 006 | ModelQueueManager + sequential execution |

**006 is the strongest one.** Write it carefully, **including the negative consequences.** Judges trust documents that admit costs.

**6. `FUTURE_SCOPE.md`** — every cut, each with the reason and how it would be built: nginx, Vercel, refresh rotation, weasyprint, ESLint, private repos, security agent, UI/UX agent, multi-tenancy, Kubernetes, plus everything in `PROGRESS.md` → Known broken / deferred. **Frame as roadmap, not apology.**

**7. `DEBUGGING_GUIDE.md`** — common failure modes with their **real log lines**, how to inspect ARQ job status, how to read pipeline logs, how to run one agent in isolation, how to add a new evaluator agent, how to check which model is loaded, how to manually unload one (`keep_alive: 0`), how to diagnose OOM from Docker stats, how to force-release a stuck lock (`make model-unlock`), what `degraded` means and how to retry, and useful database debugging queries.

**7b. `CHANGELOG.md`** — one entry per demo-safe tag, from the `PROGRESS.md` phase log.

**8. `docs/reports/PHASE-N-REPORT.md`** for each phase, generated from the `PROGRESS.md` phase log: what was built, decisions made, deviations and why, debt introduced, results.

### Then
- Run the full test suite. **Fix only genuine failures. Do not refactor.**
- Run the complete demo path **three times**, timing each. Include the degradation drill.
- Verify `make up && make migrate && make seed` from a clean clone.

### CODE FREEZE
**Nothing merges after H28 except a fix for a bug found during rehearsal.** Every hackathon loss came from a change made at hour 29.

### Verification gate
```
make test                                        # green
git clone <repo> /tmp/fresh && cd /tmp/fresh && make up && make migrate && make seed
```
Plus: three timed rehearsal runs, each under 4 minutes, recorded in `PROGRESS.md`.

### On completion
1. `PROGRESS.md`: Phase 15 → `DONE`, final state, rehearsal times.
2. Commit: `docs: complete evalon documentation suite and architecture decision records`
3. Tag and push: `git tag v1.0-demo && git push --tags`

---
---

# §F — Definition of done

The ship checklist. Every line gets ticked by running it, not by remembering it.

**Backend**
- [ ] `make up && make migrate && make seed` clean from empty state, twice
- [ ] Three submissions evaluate end to end unattended
- [ ] Killing Ollama mid-run yields `degraded`, non-null score, evidence intact
- [ ] Logs prove agents never overlap
- [ ] `/workspace/repos/` empty after every evaluation
- [ ] No bare `except:`, no synchronous I/O in async paths

**Frontend**
- [ ] Every score renders through `Verdict` — grep for a raw score render and delete it
- [ ] Every criterion opens a popover with exactly 2 findings
- [ ] Radar shows both overlays, on mobile too
- [ ] Every row of design system §6 has been triggered and looks right
- [ ] Zero console errors during the full demo path
- [ ] Reduced-motion honoured; keyboard path complete

**Story**
- [ ] README opens with the thesis, has screenshots, has the tech table
- [ ] 6 ADRs, `ARCHITECTURE.md` with Mermaid, `FUTURE_SCOPE.md` with every cut and its reason
- [ ] Demo rehearsed three times, under 4 minutes, including the degradation drill
- [ ] `git tag v1.0-demo` pushed
