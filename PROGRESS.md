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
| 2 | Data layer + seed | TODO | | |
| 3 | Model queue + LLM provider | TODO | | |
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

**Phase:** *(none in progress — Phase 1 complete, Phase 2 next)*
**Started:** —
**Elapsed clock:** H3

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

## §8 — Rehearsal log *(Phase 15)*

| Run | Duration | Degradation drill | What broke | Fixed |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

Target: under 4 minutes, three clean runs including the drill.
