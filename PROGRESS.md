# PROGRESS.md — Evalon build ledger

**This file is the only context carried between sessions.** Claude Code reads it at the start of every session to work out where to resume, and writes to it at the end of every phase. If a fact isn't here, the next session doesn't know it.

Statuses: `TODO` · `IN PROGRESS` · `DONE` · `BLOCKED` · `CUT`

---

## §1 — Phase ledger *(the resume pointer — read this first)*

**The next phase to run is the first row below that is not `DONE` or `CUT`.**

| # | Phase | Status | Tag | Completed |
|---|---|---|---|---|
| 0 | Recon spike + scaffold | DONE | `phase-0-scaffold` | 2026-08-22 |
| 1 | Infrastructure + health | DONE | `demo-safe-1` | 2026-08-22 |
| 2 | Data layer + seed | DONE | `demo-safe-2` | 2026-08-22 |
| 3 | Model queue + LLM provider | DONE | `demo-safe-3` | 2026-08-22 |
| 4 | Auth + hackathons + criteria | TODO | | |
| 5 | Event bus + SSE + ARQ | TODO | | |
| 6 | Submissions + ingestion | TODO | | |
| 7 | Static analysis + RepoContext | TODO | | |
| 8 | Agents + graph + resilience | TODO | | |
| 9 | Scoring + report + rankings | TODO | | |
| 10 | Design system + Verdict + shell | TODO | | |
| 11 | Submit flow + progress stream | TODO | | |
| 12 | Evaluation page | TODO | | |
| 13 | Admin dashboard + rankings | TODO | | |
| 14 | Mentor chatbot *(cuttable)* | TODO | | |
| 15 | Docs, ADRs, rehearsal, freeze | TODO | | |

**Tier 0 reached:** *(not yet)* — target H19, after Phase 9
**Tier 1 reached:** *(not yet)* — target H24.5, after Phase 12

---

## §2 — Current phase

**Phase:** *(none in progress — Phase 3 complete, Phase 4 next)*
**Started:** —
**Elapsed clock:** H7

### Resume notes
*Filled only if a phase was interrupted mid-way. Say exactly: what is finished, what is half-done, which file was open, what the next step is. Delete when the phase completes.*

—

---

## §3 — Environment facts

*Filled in Phase 0. **Never delete a row** — these are re-verified, not re-discovered.*

| Fact | Value |
|---|---|
| Ollama reachable natively (`localhost:11434`) | Yes — `{"version":"0.30.10"}` |
| Reachable from container via `host.docker.internal` | Yes — `docker run --rm curlimages/curl -s http://host.docker.internal:11434/api/version` → `{"version":"0.30.10"}`, no `OLLAMA_HOST` fix needed |
| `qwen2.5-coder:7b` present | Yes — 4.7 GB |
| `nomic-embed-text` present | Yes — 274 MB |
| **Median 7B JSON generation** | **0.78 s** (final gate run — 2.89s, 0.78s, 0.75s; all JSON-parsed; an earlier run measured 0.96s median) — far under the 25s warning threshold ← everything downstream assumes this |
| `EMBED_COEXIST` value + why | `true` — host has 24 GB RAM (≥16 GB threshold), so evicting the 4.5 GB inference model to make room for the 274 MB embedding model isn't worth the 30–60s reload cost |
| Host RAM | 24.0 GB |
| Per-agent timings (measured, Phase 8) | — |
| `COMPOSE_PROJECT_NAME` must be set explicitly | `evalon-mvp` — this dev machine already had unrelated Docker volumes/containers (`evalon_nginx`, `evalon_ollama`, old `postgres_data`/`redis_data` volumes, dated 2026-08-08 / 08-13) under the default project name `evalon` (derived from the directory name). Left unset, `docker compose up` silently reuses the old Postgres volume, which has different baked-in credentials than `.env` — Postgres skips re-init on a non-empty data dir and auth fails. `.env.example` now pins `COMPOSE_PROJECT_NAME=evalon-mvp` so this project's volumes never collide with that old state. Old state was left untouched, not deleted. |

### Vetted demo repos

| URL | MB | Files | Clone time | Notes |
|---|---|---|---|---|
| | | | | |

*Must be 2–15MB and under 2000 files. Never `vercel/next.js` or anything over 50MB — it exceeds the ingestion caps.*

---

## §4 — Verified working

*Only what was **run and seen to pass**. Not what should work. Each line names the command.*

- [x] `make up` — builds and starts all 5 containers (`postgres`, `redis`, `backend`, `worker`, `frontend`) under isolated project `evalon-mvp`
- [x] `docker compose ps` — postgres and redis report `healthy`; backend, worker, frontend report `Up`
- [x] `curl -s localhost:8000/api/v1/health | jq` → `{"status":"ok","postgres":true,"redis":true,"ollama":true,"version":"0.1.0"}`
- [x] `docker compose exec postgres psql -U evalon -c "\dx"` → lists `vector 0.8.5`
- [x] `docker compose logs worker` — `_noop` registered, connects to Redis, no crash loop
- [x] `curl -s -o /dev/null -w "%{http_code}" localhost:3000` → `200`
- [x] `make migrate` — clean from empty, runs `0001_initial_schema` then `0002_hnsw_index`
- [x] `alembic downgrade base && alembic upgrade head` — clean both directions, re-run twice
- [x] `docker compose exec postgres psql -U evalon -c "\dt"` → 12 app tables + `alembic_version` (13 rows)
- [x] `docker compose exec postgres psql -U evalon -c "\d repo_embeddings"` → `embedding vector(768)`, HNSW index present
- [x] `make seed && make seed` — twice, no error; `users=4, hackathons=1, criteria=3, hackathon_participants=3` both times (no duplicates)
- [x] `make db-reset` — drops/recreates `public` schema, re-migrates clean, `evalon-mvp_evalon_postgres_data` volume untouched
- [x] `make test` (`pytest tests/test_core/ -v`) — 6/6 green: acquire/release, second-acquirer-blocks-then-succeeds, timeout→`ModelUnavailableError`, foreign-token release rejected, priority ordering, three-way serialization with no timestamp overlap
- [x] `make model-status` — real live data: `reachable: true`, both models present, `holder`/`current` correctly populated during a live lock hold and cleared after release
- [x] Two independent OS processes (`docker compose exec` ×2, backgrounded) contending on the real Redis lock — process B visibly requested at `07:54:21` while A held the lock, and only acquired at `07:54:23`, immediately after A's release
- [x] `LLMProvider.generate()`/`.embed()` against live Ollama through the real lock — valid JSON returned, 768-dim embedding vector (matches `repo_embeddings.vector(768)` from Phase 2)
- [x] `FakeLLMProvider` — deterministic across repeated calls with the same prompt, logs a WARNING on every call
- [x] `keep_alive:0` eviction call — confirmed against live Ollama (`done_reason: "unload"`, `/api/ps` empty afterward)

---

## §5 — Known broken / deferred

*Anything half-done, every `TODO(evalon)`, every cut. **Each entry needs a matching `FUTURE_SCOPE.md` line in the same commit.***

- [ ] `backend/app/jobs/worker.py` has a placeholder `_noop` ARQ task (`TODO(evalon):`) so the worker container has something to run before Phase 5 registers real tasks. See `FUTURE_SCOPE.md`.
- [ ] `frontend/` is a bare Next.js 14 App Router skeleton (one placeholder page, no styling/design system) — just enough to build and serve. Phase 10 owns the real shell.
- [ ] Old, unrelated Docker state on this dev machine (`evalon_nginx`, `evalon_ollama` containers; pre-`evalon-mvp` volumes dated 2026-08-08/08-13) was left in place, not cleaned up — operator's call whether to `docker rm`/`docker volume rm` it manually.

---

## §6 — Decisions log

*Deviations from the docs, and why. Written at the time, not at hour 29 — this is the raw material for the six ADRs in Phase 15.*

| Phase | Decision | Reason |
|---|---|---|
| 1 | Pinned `COMPOSE_PROJECT_NAME=evalon-mvp` in `.env.example` rather than the Compose default | This dev machine had pre-existing, unrelated Docker volumes/containers under the default project name `evalon` (from an older, defunct attempt that still had nginx and containerized Ollama — both cut in this architecture). Without pinning, `docker compose up` silently reused the old Postgres volume and auth failed against `.env`'s credentials. |
| 1 | Added a minimal Next.js skeleton (`frontend/package.json`, `layout.tsx`, `page.tsx`, `Dockerfile`) beyond Phase 1's named file list | The Build Plan's 5-service Compose table requires a buildable `frontend` service depending on `backend`. Phase 10 owns the real design system/shell; this is a placeholder just so the container builds and serves 200. |
| 1 | Added `backend/app/jobs/worker.py` with a placeholder `_noop` ARQ task, beyond Phase 1's named file list | ARQ's `WorkerSettings` needs `functions` to be non-empty to start; without it the `worker` container (required by the 5-service Compose spec) would crash-loop before Phase 5 registers real tasks. Marked `TODO(evalon):` with a `FUTURE_SCOPE.md` entry. |
| 1 | Added `postgres-init/001-init-extensions.sql` mounted to `/docker-entrypoint-initdb.d` | Explicitly required by the Build Plan's postgres row ("init script running `CREATE EXTENSION IF NOT EXISTS vector;`") but not itself a named file in Phase 1's Scope line. |
| 2 | Pinned `bcrypt==4.0.1` in `requirements.txt`, beyond `passlib[bcrypt]==1.7.4`'s unpinned transitive dependency | `passlib` 1.7.4's bcrypt backend probes `bcrypt.__about__.__version__`, which bcrypt removed in 4.1+; the newest bcrypt (pip installed 5.0.0) also enforces the 72-byte secret limit strictly, which broke passlib's internal self-test on import. `seed.py`'s `pwd_context.hash()` call crashed immediately. Pinning to the last version passlib's shim actually supports fixes it without dropping passlib (needed again in Phase 4 for `verify()`). |
| 2 | Added two read-only volume mounts to the `backend` service in `docker-compose.yml`: `./scripts:/app/scripts:ro` and `./PROGRESS.md:/app/PROGRESS.md:ro` | `scripts/seed.py` (Phase 2's named scope) needs the app's real dependency stack (SQLAlchemy models, `passlib`) — those only exist inside the backend container, which only bakes in `backend/`'s contents via `COPY . .` from build context `./backend`. Mounting `scripts/` in lets `docker compose exec backend python -m scripts.seed` resolve both the `app.*` and `scripts.*` namespace packages from `/app`. Mounting `PROGRESS.md` lets the seed script read the (currently empty) §3 "Vetted demo repos" table live, instead of hardcoding repo suggestions that would go stale. |
| 2 | Migration 0001 creates/drops the five Postgres enum types via SQLAlchemy's `postgresql.ENUM(...).create()/.drop()` rather than hand-built `CREATE TYPE ...` strings | The Build Plan's Phase 2 constraint is "no raw SQL string interpolation anywhere." The enum values are static and internal so an f-string here was never unsafe, but the SQLAlchemy-native form avoids the pattern entirely and is the more idiomatic Alembic approach for delta D3 (hand-declared enums, never autogenerated). |
| 3 | `EMBED_COEXIST` confirmed `true` (unchanged from Phase 0/1's 24GB-host reasoning), now actually load-bearing | With coexist=true, `embedding_lock` uses a *separate* Redis key (`evalon:model:embed_lock`) so embedding calls serialize only against each other, not against `inference_lock` — matching the architecture doc's "keep the lock strictly for inference serialization." With coexist=false, `embedding_lock` falls back to the *same* key as `inference_lock` and calls a new `_evict()` helper (`/api/generate` with `keep_alive:0`) before proceeding, and `inference_lock` symmetrically evicts the embedding model — this is the "evict-then-load" path for <16GB hosts, verified against live Ollama (`done_reason: "unload"`) but not exercised by this host's default config. |
| 3 | Split which module calls which Ollama endpoint: `model_queue.py` owns `/api/ps` (status) and `/api/generate` with `keep_alive:0` only (eviction, never real generation); `llm_provider.py` owns real `/api/generate` and `/api/embeddings` calls | The build plan's literal wording ("Only this file may call Ollama's `/api/ps`, `/api/generate`, `/api/embeddings`") read ambiguously against `LLMProvider`'s own job description of calling those same endpoints for real inference. Resolved via the Phase 3 Constraints line ("No *other* module may import httpx to call Ollama") — the real restriction is that no module *outside* these two designated files touches Ollama, not that `LLMProvider` can't. `health.py` (Phase 1) also calls `/api/version` only, which is outside the restricted set. |
| 3 | `_acquire()` uses a Redis zset (`evalon:model:waiting`) with `score = priority × 10^13 + arrival_ms` and only lets the rank-0 (lowest-score) waiter attempt `SET NX` | Plain polling-with-backoff can't respect priority ordering — whoever's poll happens to land first wins, regardless of priority. Self-throttling non-first waiters (checked via `ZRANK`) gives deterministic priority ordering while true mutual exclusion still comes from `SET NX` itself, so correctness never depends on exact poll timing. |
| 3 | Removed `tests/` from `backend/.dockerignore` (added in Phase 0 scaffold) | The image is built via `COPY . .`; with `tests/` ignored, `docker compose exec backend pytest` had nothing to collect (`ERROR: file or directory not found: tests/test_core/`). |
| 3 | Added `backend/pytest.ini` with `pythonpath = .` beyond Phase 3's literal Scope file list | Without it, pytest's rootdir-insertion put `/app/tests/test_core` on `sys.path` (no `__init__.py` files under `tests/`), not `/app` — `from app.core.exceptions import ...` failed with `ModuleNotFoundError: No module named 'app'`. `pythonpath = .` explicitly prepends the rootdir (`/app`) instead. Also set `asyncio_mode = auto` and `asyncio_default_fixture_loop_scope = function` so async tests need no decorators and pytest-asyncio's scope-deprecation warning doesn't show. |

---

## §7 — Phase reports

*Append-only. One block per completed phase, newest at the bottom. Phase 15 turns these into `docs/reports/PHASE-N-REPORT.md`.*

<!--
Template — copy this block for each completed phase:

### Phase N — <name>
**Completed:** <date/time> · **Clock:** H__ · **Tag:** `<tag>`

**Built:** one or two sentences.
**Verified:** the gate commands run, and what their output showed.
**Deviated:** anything built differently from the plan, and why.
**Debt:** anything left rough, with its FUTURE_SCOPE.md line.
**Next session must know:** the one or two things that would otherwise cost an hour to rediscover.
-->

### Phase 0 — Recon spike + scaffold
**Completed:** 2026-08-22 · **Clock:** H0 · **Tag:** `phase-0-scaffold`

**Built:** `scripts/spike_ollama.py` (stdlib-only Ollama timing/eviction spike), the full empty directory tree per `02-ARCHITECTURE.md` §12, `.gitignore`, `.env.example`, a stubbed `Makefile`, and root placeholder docs (`README.md`, `SETUP.md`, `ARCHITECTURE.md`, `RESEARCH.md`, `FUTURE_SCOPE.md`, `DEBUGGING_GUIDE.md`, `CHANGELOG.md`).

**Verified:** all five gate commands run with real output — native Ollama version check, the spike script (median 0.96s generation, eviction confirmed), container→host reachability via `curlimages/curl`, `tree -L 3`, and clean `git status` after commit. Full spike table:

| Check | Result | Timing | Action required |
|---|---|---|---|
| Native Ollama reachable | PASS | v0.30.10 | none |
| Both models present | PASS | qwen2.5-coder:7b 4.7GB, nomic-embed-text 274MB | none |
| 3x structured JSON generation | PASS | final gate run: 2.89s / 0.78s / 0.75s, median 0.78s, all parsed (earlier run: median 0.96s) | none — well under 25s threshold |
| Load/unload control (`keep_alive:0`) | PASS | eviction confirmed within ~1s via polling | eviction is asynchronous — script polls `/api/ps` rather than checking once; note this for `ModelQueueManager` in Phase 3 |
| Container → host reachability | PASS | `host.docker.internal:11434` resolved immediately | none, `OLLAMA_HOST` already correct |

**Deviated:** `.git` was already initialized (empty, branch `main`) when this session started, ahead of Part B's `git init` step — used as-is, no separate init needed. Root docs (`README.md`, `SETUP.md`, etc.) and empty leaf directories got lightweight placeholders / `.gitkeep` files, since the build plan says "Phase 0 scaffolds this [tree]" but Part B's scope line only names `.gitignore`/`.env.example`/`Makefile` explicitly — no Dockerfiles, dependency manifests, or application source files (`main.py`, `config.py`, etc.) were created, per the "no business logic, no dependencies installed" constraint; those are left for the phases that own them.

**Debt:** none new. Vetted demo repos table in §3 is still empty — that's explicitly operator parallel-track work (§E of the build plan), not this phase's gate.

**Next session must know:** median generation time is fast (0.96s) — no need to consider a smaller model. `EMBED_COEXIST=true` is the right default on this 24GB host. Ollama's `/api/ps` eviction after `keep_alive:0` is asynchronous (~1-2s delay) — anything in `ModelQueueManager` (Phase 3) that checks load state right after an unload call must poll, not check once.

---

### Phase 1 — Infrastructure + health
**Completed:** 2026-08-22 · **Clock:** H3 · **Tag:** `demo-safe-1`

**Built:** `docker-compose.yml` (5 services: postgres on `pgvector/pgvector:pg16`, redis, backend, worker, frontend, plus a commented-out Ollama block), `backend/Dockerfile`, pinned `backend/requirements.txt`, `backend/app/{config,database,main}.py`, `GET /api/v1/health` probing all three dependencies concurrently, a working `Makefile` (`up`/`down`/`logs`/`shell`/`ps`), a Postgres init script creating the `vector` extension, a placeholder ARQ `worker.py` so the worker container has a function to run, and a minimal Next.js 14 skeleton so the `frontend` service builds.

**Verified:** all four gate commands run with real output.
```
$ make up && docker compose ps
NAME                    IMAGE                    SERVICE    STATUS
evalon-mvp-backend-1    evalon-mvp-backend       backend    Up
evalon-mvp-frontend-1   evalon-mvp-frontend      frontend   Up
evalon-mvp-postgres-1   pgvector/pgvector:pg16   postgres   Up (healthy)
evalon-mvp-redis-1      redis:7-alpine           redis      Up (healthy)
evalon-mvp-worker-1     evalon-mvp-worker        worker     Up

$ curl -s localhost:8000/api/v1/health | jq
{"status":"ok","postgres":true,"redis":true,"ollama":true,"version":"0.1.0"}

$ docker compose exec postgres psql -U evalon -c "\dx"
 vector | 0.8.5 | public | vector data type and ivfflat and hnsw access methods
```
`ollama: true` confirms `host.docker.internal:11434` reachability from inside the backend container, per the Operator check.

**Deviated:** hit a real collision — this dev machine already had unrelated Docker state (stopped `evalon_nginx`/`evalon_ollama` containers, Postgres/Redis volumes dated 2026-08-08/08-13) sitting under the default Compose project name `evalon`. First `make up` attempt started cleanly but `/api/v1/health` returned `postgres: false` with `InvalidPasswordError` — traced to Postgres reusing the old volume's baked-in credentials instead of re-initializing with `.env`'s. Asked the operator how to resolve it; they chose isolation over deletion, so `COMPOSE_PROJECT_NAME=evalon-mvp` is now pinned in `.env.example`, and old state was left untouched. Also built a minimal `frontend/` skeleton and `worker.py`/`postgres-init/` beyond Phase 1's literal Scope file list — both directly implied by the Build section's 5-service table, not scope creep; logged in §6.

**Debt:** `worker.py`'s `_noop` task and the bare frontend skeleton are intentional placeholders — `TODO(evalon):` marked, `FUTURE_SCOPE.md` updated. Old unrelated Docker state (§5) is still on disk; operator can clean it up manually whenever convenient.

**Next session must know:** always `cp .env.example .env` (or verify `.env` has `COMPOSE_PROJECT_NAME=evalon-mvp`) before `make up` on this machine — the collision in §3/§6 is silent and produces a confusing Postgres auth error, not an obvious "wrong volume" message.

---

### Phase 2 — Data layer + seed
**Completed:** 2026-08-22 · **Clock:** H5 · **Tag:** `demo-safe-2`

**Built:** All 12 SQLAlchemy 2.0 async models (`backend/app/models/`) exactly per `02-ARCHITECTURE.md` §5.1, plus `enums.py` with the five hand-declared Postgres enum types (`user_role`, `hackathon_status`, `submission_status`, `evaluation_status`, `chat_role`) bound via `create_type=False`. Two hand-written Alembic migrations: `0001_initial_schema` (extension, enums, all 12 tables, every index from §5.2 except HNSW) and `0002_hnsw_index` (the HNSW index alone, deferred per the doc's own reasoning). `scripts/seed.py`, idempotent, creating the admin, 3 participants, one active hackathon, and its three criteria (weights 0.40/0.35/0.25, summing to 1.0) — it also reads PROGRESS.md's §3 "Vetted demo repos" table live and prints up to 3 suggestions, or a fallback note if that table is still empty. `Makefile`'s `migrate`, `seed`, and `db-reset` targets wired to real commands.

**Verified:** every gate command run with real output.
```
$ make migrate
Running upgrade  -> 0001, initial schema
Running upgrade 0001 -> 0002, hnsw index on repo_embeddings

$ docker compose exec backend alembic downgrade base && docker compose exec backend alembic upgrade head
Running downgrade 0002 -> 0001, hnsw index on repo_embeddings
Running downgrade 0001 -> , initial schema
Running upgrade  -> 0001, initial schema
Running upgrade 0001 -> 0002, hnsw index on repo_embeddings

$ docker compose exec postgres psql -U evalon -c "\dt"
 (13 rows: 12 app tables + alembic_version)

$ docker compose exec postgres psql -U evalon -c "\d repo_embeddings"
 embedding | vector(768) |
 Indexes: ... "ix_repo_embeddings_embedding_hnsw" hnsw (embedding vector_cosine_ops) ...

$ make seed && make seed
Seed complete. (both runs, identical output, no errors)

$ docker compose exec postgres psql -U evalon -c "SELECT count(*) FROM users;" # etc.
users=4  hackathons=1  criteria=3  hackathon_participants=3   (same after both seed runs — no duplicates)
```
Also ran `make db-reset` and confirmed the `public` schema was dropped/recreated, re-migration succeeded, and `evalon-mvp_evalon_postgres_data` still existed in `docker volume ls` afterward (schema-only reset, volume untouched). Base gate (`make up`, `docker compose ps`, health curl) re-confirmed all-healthy/`ollama: true` after the mid-phase image rebuilds.

**Deviated:** Hit a real dependency break — `passlib[bcrypt]==1.7.4` pulled an unpinned `bcrypt` (resolved to 5.0.0), which dropped the `__about__` attribute passlib's backend detection reads and now hard-enforces the 72-byte secret limit passlib's internal self-test violates; `seed.py` crashed on the first `pwd_context.hash()` call. Fixed by pinning `bcrypt==4.0.1`. Also added two volume mounts to the `backend` service (`./scripts`, `./PROGRESS.md`) beyond Phase 2's literal scope line — without them `scripts/seed.py` has no way to reach the app's real dependency stack, which only exists inside the container. Both logged in §6 with reasoning, following the Phase 1 precedent for justified out-of-scope infra additions.

**Debt:** none new — no `TODO(evalon):` placeholders introduced this phase, so no `FUTURE_SCOPE.md` entry needed. The §3 "Vetted demo repos" table is still empty (operator parallel-track work per Build Plan §E); `seed.py` handles that gracefully with a fallback message rather than failing.

**Next session must know:** `docker-compose.yml`'s `backend` service now mounts `./scripts` and `./PROGRESS.md` read-only — the `worker` service does not have these mounts (it doesn't need them; only `make seed` execs into `backend`). Editing anything under `backend/alembic/` or `backend/app/` requires an image rebuild (`docker compose up -d --build backend worker` or `make up`) before it's visible inside the containers — those directories are baked in via `COPY . .` at build time, not live-mounted, unlike `scripts/`.

---

### Phase 3 — Model queue + LLM provider
**Completed:** 2026-08-22 · **Clock:** H7 · **Tag:** `demo-safe-3`

**Built:** `app/core/exceptions.py` (`EvalonError` base + `ModelUnavailableError`, `RepositoryTooLargeError`, `CloneFailedError`, `EvaluationFailedError`). `app/core/model_queue.py` — `ModelQueueManager` with Redis-backed `inference_lock`/`embedding_lock` async context managers (SET NX PX holder token, WATCH/MULTI compare-and-delete release, a priority zset that makes only the highest-priority waiter attempt acquisition), `health_check()`, and a `_evict()` helper for the `EMBED_COEXIST=false` evict-then-load path. `app/agents/llm_provider.py` — `LLMProvider` (real Ollama calls, assumes caller holds the lock) and `FakeLLMProvider` (deterministic hash-keyed JSON fixtures, WARNING-logged every call), selected via new `settings.llm_provider`. `GET /api/v1/admin/model/status`. `backend/tests/test_core/test_model_queue.py` (6 tests, fakeredis-backed). Real `Makefile` `test`/`model-status`/`model-unlock` targets.

**Verified:** every gate command run with real output — see §4 for the full list. Highlights: `pytest tests/test_core/ -v` 6/6 green; `make model-status` returned live Ollama state (`reachable: true`, both models); a genuine two-OS-process test against the real Redis lock showed process B requesting at `07:54:21` while A held the lock and only acquiring at `07:54:23`, right after A's release; `LLMProvider.generate()`/`.embed()` verified end-to-end against live Ollama (valid JSON, 768-dim embedding vector); the `keep_alive:0` eviction call verified against live Ollama (`done_reason: "unload"`).

**Deviated:** Interpreted an ambiguous line in the build plan (which single file may call which Ollama endpoint) by cross-referencing the phase's Constraints section — see §6 for the reasoning. Removed `tests/` from `backend/.dockerignore` (it was blocking the whole test directory from reaching the image) and added `backend/pytest.ini` (`pythonpath = .`, `asyncio_mode = auto`) — neither was in Phase 3's literal Scope line but both are required for `pytest` to run inside the container at all. Implemented the `EMBED_COEXIST=false` evict-then-load path in full (a separate embed lock key when coexisting, `_evict()` calls when not) even though this 24GB host never exercises it, since the build plan marks it "mandatory."

**Debt:** none new — no `TODO(evalon):` placeholders introduced this phase, so no `FUTURE_SCOPE.md` entry needed.

**Next session must know:** `admin.py`'s `/model/status` endpoint has no auth guard yet — that's correct sequencing (Phase 4 owns auth), not an oversight. `get_model_queue_manager()` and `get_llm_provider()` are both `@lru_cache`d process-wide singletons — don't construct `ModelQueueManager`/`LLMProvider` directly outside tests. Any new module that needs Ollama must NOT import `httpx` directly for it — go through `LLMProvider` (real work) or extend `ModelQueueManager` (status/eviction); a `grep -rln "import httpx" app/` should only ever show `model_queue.py`, `llm_provider.py`, and `health.py` (which only hits `/api/version`).

---

## §8 — Rehearsal log *(Phase 15)*

| Run | Duration | Degradation drill | What broke | Fixed |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

Target: under 4 minutes, three clean runs including the drill.
