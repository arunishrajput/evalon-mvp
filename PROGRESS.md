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
| 4 | Auth + hackathons + criteria | DONE | `demo-safe-4` | 2026-08-22 |
| 5 | Event bus + SSE + ARQ | DONE | `demo-safe-5` | 2026-08-22 |
| 6 | Submissions + ingestion | DONE | `demo-safe-6` | 2026-08-22 |
| 7 | Static analysis + RepoContext | DONE | `demo-safe-7` | 2026-08-22 |
| 8 | Agents + graph + resilience | DONE | `demo-safe-8` | 2026-08-22 |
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

**Phase:** *(none in progress — Phase 8 complete, Phase 9 next)*
**Started:** —
**Elapsed clock:** H16.5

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
| Per-agent timings (measured, Phase 8) | Real end-to-end run against `psf/requests` on live Ollama: `repo_understanding` 16.5s, `code_quality` 18.5s, `innovation` 8.3s — total pipeline (lock acquire → cleanup) 43.4s. Zero timestamp overlap confirmed (each `agent_started` >= the prior agent's `agent_finished`). |
| `COMPOSE_PROJECT_NAME` must be set explicitly | `evalon-mvp` — this dev machine already had unrelated Docker volumes/containers (`evalon_nginx`, `evalon_ollama`, old `postgres_data`/`redis_data` volumes, dated 2026-08-08 / 08-13) under the default project name `evalon` (derived from the directory name). Left unset, `docker compose up` silently reuses the old Postgres volume, which has different baked-in credentials than `.env` — Postgres skips re-init on a non-empty data dir and auth fails. `.env.example` now pins `COMPOSE_PROJECT_NAME=evalon-mvp` so this project's volumes never collide with that old state. Old state was left untouched, not deleted. |

### Vetted demo repos

| URL | MB | Files | Clone time | Notes |
|---|---|---|---|---|
| `https://github.com/psf/requests` | 7.8 | 128 | ~2.2s (shallow, depth=1) | Real Python project — root `pyproject.toml`/`setup.py`, README, tests, LICENSE. `ingest_repository` end-to-end: readme_score=55, tech_stack=`["Python"]`, full job (clone+process) 2.30s. Vetted 2026-08-22 in Phase 6, since operator's §E parallel-track item hadn't been done yet — network access confirmed available for both the GitHub API check and `git clone`. |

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
- [x] `docker compose exec backend pytest tests/test_api/ -v` — 14/14 green (register/login/me, wrong-password, duplicate-email, no-token, no-leaked-hashed_password, participant-blocked-from-create, non-owner-blocked-from-edit, weight-sum-rejected-with-actual-sum, weight-sum-accepted-at-1.0, invalid-status-transition-rejected, valid-status-transition-accepted, double-join-409, 404-on-missing-hackathon, admin-only-on-/admin/hackathons)
- [x] `docker compose exec backend pytest -v` (full suite, Phase 3 + Phase 4) — 20/20 green
- [x] `./scripts/smoke_api.sh` — clean run against the live seeded stack: register→201, login→200, create hackathon→201, PUT criteria (sum=1.0)→200, register participant→201, join→201
- [x] Manual curl walk of every endpoint not covered above: `PATCH /hackathons/{id}` (title + settings), `DELETE /hackathons/{id}` (204, then GET→404 confirms cascade), `GET /hackathons` and `GET /admin/hackathons` pagination envelopes, `GET .../participants` with nested user
- [x] Error-shape guarantee verified against FastAPI's own defaults, not just our raises: malformed body → `{"detail":"Invalid request data.","error_code":"validation_error"}` (422), unknown route → `{"detail":"Not Found","error_code":"http_error"}` (404), wrong method → `{"detail":"Method Not Allowed","error_code":"http_error"}` (405)
- [x] Seed data integrity re-checked after every manual/smoke run (`users=4, hackathons=1, criteria=3, hackathon_participants=3`, unchanged) — proves the rollback-per-test fixture and manual cleanup never touched seeded rows
- [x] `docker compose exec backend pytest tests/test_core/test_events.py -v` — 4/4 green: monotonic `seq` per channel, replay-before-subscribe delivers the full backlog in order, LTRIM caps the buffer at 200 (oldest surviving `seq=51` after 250 publishes), a late subscriber gets the buffered event then a genuinely live one with no duplication
- [x] `docker compose exec backend pytest -v` (full suite, Phase 3–5) — 24/24 green
- [x] Literal gate curl dance: `curl -N .../dev/stream/testchannel` (terminal 1, connected first) received `POST .../dev/emit/testchannel -d '{"type":"progress","pct":40}'` (terminal 2) live, `id: 1` / `event: progress`; reconnecting terminal 1 *after* the emit replayed the same buffered event from the top — the mid-demo-refresh property the phase exists to prove
- [x] ARQ end-to-end: `POST /api/v1/dev/trigger/{channel}` enqueued `demo_progress_job`; worker log showed it picked up and finished in ~3s; a stream connected to that channel received all 3 `progress` events (`cloning`→`analyzing`→`aggregating`, seq 1-3) — worker → Redis → API → browser, no shared process
- [x] Real SSE auth path (`GET /submissions/{id}/status?token=`): missing token → `HTTP 200` with `event: error` / `"Missing authentication token."` in the body (never a bare 401 `EventSource` can't read); valid JWT (seeded admin login) on channel `evalon:progress:test-sub-1` → event delivered correctly
- [x] `settings.debug` guard verified directly: `_require_debug` raises `HTTPException(404)` when `debug=False`, passes through when `debug=True` — the dev router's protection actually works, not just wired
- [x] `docker compose exec backend pytest tests/test_pipeline/ -v` — 31/31 green: URL shape accept/reject (10 parametrized cases), GitHub existence check accept/reject (missing, private, public — against a fake `httpx.AsyncClient`), size cap trips, file-count cap trips, symlink-to-outside-file skipped, path escape via symlinked directory blocked, excluded dirs (`.git`/`node_modules`/`__pycache__`) skipped, large binary skipped but small binary kept, language breakdown line/file counts, project-type detection (Python/Node.js/none), dependency extraction (`requirements.txt`, `package.json`), tech-stack display-name mapping and language fallback, README find + score (0, partial, 100)
- [x] `docker compose exec backend pytest -v` (full suite, Phase 3–6) — 55/55 green
- [x] Real end-to-end submission against the live seeded stack: `POST /submissions` with `psf/requests` (a real, network-vetted public repo) returned `201` in 613ms with `repo_name`/`repo_description` populated from the live GitHub API; `curl -N` on `/submissions/{id}/status?token=...` showed **7** `progress` events (≥6 required) with monotonically increasing `progress_pct` (5→15→18→22→26→30→34), correct stage names (`cloning` then `analyzing`), a 15s heartbeat (`: ping`) once idle; reconnecting produced the **identical 7 events, no duplicates**; worker log showed a clean 2.30s job (`files=128 readme_score=55 tech_stack=['Python']`); the clone persisted under `/workspace/repos/{submission_id}/` (7.8MB, matching `du`); DB row showed `status=analyzing`, `tech_stack=["Python"]`, `clone_completed_at` populated
- [x] Negative paths against the live stack: private/missing repo → exactly `"That repository is private or doesn't exist."` / `repository_not_accessible` (400, never "Invalid input"); malformed URL shape → `"That doesn't look like a valid GitHub repository URL."` / `invalid_repository_url` (400); second submission attempt while the first is still non-failed → `"You've already submitted to this hackathon."` / `already_submitted` (409)
- [x] `GET /submissions/{id}` (owner) → `200` with full detail; `DELETE /submissions/{id}` (owner, pre-evaluation status) → `204`, confirmed both the DB row and the on-disk clone directory (`/workspace/repos/{id}/`) were gone afterward, and a follow-up `GET` on the same id → `404`
- [x] Seed data integrity re-checked after the full manual walk: `users=4, hackathons=1, criteria=3, hackathon_participants=3, submissions=0` — the one test submission was deleted via the API and the one test-only participant account was removed directly, restoring the exact seeded baseline
- [x] `docker compose exec backend pytest tests/test_pipeline/ -v` (Phase 7) — 55/55 green, including 20 new tests: every analyzer (complexity/docstrings/heuristics/structure/secrets/semgrep) unit-tested standalone, the orchestrator's exception-resilience path (a monkeypatched analyzer failure still returns a full report + an `analyzer_notes` entry, never raises), and 5 tests against the committed `tests/fixtures/sample_repo/` fixture asserting every planted flaw is caught (high-complexity undocumented function, hardcoded secrets, missing tests/CI/Dockerfile/LICENSE)
- [x] `docker compose exec backend pytest -v` (full suite, Phase 3–7) — 79/79 green
- [x] Real end-to-end run against the live seeded stack: submitted `psf/requests` again, SSE stream showed **10** monotonically increasing `progress` events (5→15→18→22→26→30→34→38→46→50) with the 4 new Phase 7 events (`Running static analysis...` → `Static analysis complete — 13 complex function(s), 4 potential secret(s) flagged.` → `Analysis report assembled — 5 code sample(s) selected.`); DB showed `status=analyzing`, `analysis_completed_at` populated
- [x] Full `StaticAnalysisReport` dumped as JSON against that real clone (see phase report below) — radon found 638 functions, 13 over complexity 10 (worst: `_encode_files`, complexity 21); docstring ratio 36%; heuristics found 81 try blocks vs 145 risky call sites; structure found tests/CI/LICENSE present but no Dockerfile; secrets scanner correctly flagged 4 real PEM test-certificate files under `tests/certs/`; every one of the 6 sub-reports' `evidence` field verified non-empty by a grep-equivalent script (see phase report)
- [x] Function-length/file-length code-rule check via an AST walk over `app/pipeline/`: initially found one 58-line function (`analyze_heuristics`), split into `_accumulate` + `analyze_heuristics`, re-checked clean — every function ≤50 lines, every file ≤300 lines (largest is `analyzers/heuristics.py` at 162)
- [x] Cleanup: test submission deleted via API (204), clone directory removed from `/workspace/repos/`, seed data re-confirmed unchanged (`users=4, hackathons=1, criteria=3, participants=3, submissions=0`)
- [x] `docker compose exec backend pytest tests/test_agents/ -v` with `LLM_PROVIDER=fake` — 9/9 green in 0.67s: valid-response path, malformed-JSON-retries-once-then-succeeds, malformed-JSON-twice-abstains (with `score_raw=50.0`/`evidence=[]` placeholder confirmed, never leaked as real), timeout-abstains-without-retry, `ModelUnavailableError`-abstains, arbitrary-exception-abstains, full pipeline completes via `FakeLLMProvider` with all 3 agents + evidence-backed `agent_results` rows, a deliberate `raise` injected into `CodeQualityAgent._build_prompt` still completes as `degraded` with a non-null fallback-derived score, and a held lock (simulated via `fakeredis`) makes all three agents abstain while the graph still reaches `cleanup_node` and removes the clone directory
- [x] `docker compose exec backend pytest -v` (full suite, Phase 3–8) — 88/88 green
- [x] Real end-to-end evaluation against the live seeded stack and real Ollama: submitted `psf/requests` again, SSE stream delivered `agent_complete` for all three agents (`repo_understanding=85`, `code_quality=68`, `innovation=62`) then `completed` with `final_score=70.15`; worker log showed `agent_started`/`agent_finished` timestamps with **zero overlap** (`repo_understanding` 10:58:42→10:58:58 (16.5s), `code_quality` 10:58:58→10:59:17 (18.5s, starting only after the prior agent's finish), `innovation` 10:59:17→10:59:25 (8.3s)); DB showed `evaluations.status=completed`, `agents_abstained=[]`, and all 3 `agent_results` rows with real, quantified evidence (e.g. `"13 of 638 functions exceed complexity threshold 10"`, matching Phase 7's own static-analysis numbers on the same repo); `/workspace/repos/` was empty afterward, confirming `cleanup_node` ran; `make model-status` afterward showed `holder: null`, `current: null` — no stuck lock left behind
- [x] Cleanup: test submission deleted via direct SQL (API blocks deleting `completed` submissions by design), seed data re-confirmed unchanged (`users=4, hackathons=1, criteria=3, participants=3, submissions=0`)

---

## §5 — Known broken / deferred

*Anything half-done, every `TODO(evalon)`, every cut. **Each entry needs a matching `FUTURE_SCOPE.md` line in the same commit.***

- [ ] `backend/app/jobs/tasks.py` has a dev-only `demo_progress_job` (`TODO(evalon):`), triggered only via `POST /api/v1/dev/trigger/{channel}`, proving the SSE transport before any real pipeline producer exists. Phase 6+ registers the real jobs and this one is deleted. See `FUTURE_SCOPE.md`.
- [ ] `frontend/` is a bare Next.js 14 App Router skeleton (one placeholder page, no styling/design system) — just enough to build and serve. Phase 10 owns the real shell.
- [ ] Old, unrelated Docker state on this dev machine (`evalon_nginx`, `evalon_ollama` containers; pre-`evalon-mvp` volumes dated 2026-08-08/08-13) was left in place, not cleaned up — operator's call whether to `docker rm`/`docker volume rm` it manually.
- [ ] `GET /submissions/{id}/status` (SSE) still has no ownership check (flagged in Phase 5, not resolved here since `stream.py` isn't in Phase 6's scope) — any authenticated user who knows a submission's UUID can watch its progress channel. Only stage names, generic messages, and tech-stack strings ever flow over it (never code or evidence), so this is low-severity for the demo but should close before any real multi-tenant deployment. See `FUTURE_SCOPE.md`.
- [ ] Dependency extraction (`extract_dependencies` in `file_processor.py`) only reads root-level manifests (`package.json`, `requirements.txt`, `pyproject.toml`, `Cargo.toml`, `go.mod`) and the tech-stack display-name map (`_DEPENDENCY_DISPLAY_NAMES`) is a small curated list (~15 entries) — a monorepo with nested manifests, or a repo whose real dependencies aren't in that list, will under-report tech stack (e.g. `psf/requests` itself only ever shows `["Python"]`, since none of its actual deps — `urllib3`, `certifi`, `idna`, `charset_normalizer` — are in the curated map). Acceptable heuristic depth for the MVP timebox; not a `TODO(evalon):` since it's not a stub, just a shallow-by-design heuristic.
- [ ] `backend/app/pipeline/analyzers/semgrep_runner.py`'s `analyze_semgrep` is a stub — gated by `settings.enable_semgrep` (default `False`), never invokes a real semgrep binary even when enabled (`TODO(evalon):`, see `FUTURE_SCOPE.md`). The pip package and vendored `backend/rules/` rule pack are cut per the build plan's cut ladder item 5; the four other analyzers (radon complexity/MI, ast docstrings, cross-language heuristics, regex secrets) carry code-quality scoring alone, matching the build plan's own fallback framing ("radon + heuristics carry code quality alone" if semgrep is cut).
- [ ] `backend/app/orchestration/nodes.py`'s `comparative_node` is a no-op stub (`TODO(evalon):`, see `FUTURE_SCOPE.md`) — `evaluations.report["comparative"]` is always `null` until Phase 9's `app/agents/comparative.py` exists, since real comparative analytics need pool data across a hackathon's other submissions.
- [ ] `backend/app/orchestration/fallback_scoring.py` is a whole module built one phase early — Phase 9's `app/scoring/aggregator.py` was meant to own the deterministic fallback formula, but Phase 8 needed it immediately (an abstained agent's criterion score would otherwise have no evidence, violating I3). `modularity_score` uses `avg_file_length` alone, not the full "file length + dir depth + file count balance" formula, since no analyzer tracks the latter two. Phase 9 should extract/refine this module, not duplicate it. `generate_report_node`'s report dict is likewise minimal, not the full `02-ARCHITECTURE.md` §5.3 schema.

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
| 4 | `EvalonError` gained a `status_code` class attribute, plus new subclasses (`InvalidCredentialsError`, `InactiveUserError`, `EmailAlreadyExistsError`, `PermissionDeniedError`, `NotFoundError`, `InvalidStatusTransitionError`, `InvalidCriteriaWeightsError`, `AlreadyJoinedError`), all registered on one `@app.exception_handler(EvalonError)` in `main.py` | The build plan's constraint ("every error response is `{detail, error_code}`, no FastAPI default body reaches the client for our own raises") has no home in Phase 3's `EvalonError` (which had no HTTP status concept — it predates the API layer). Extending the same base class, rather than inventing a parallel hierarchy, keeps one exception type per failure mode and one place that maps it to a response. |
| 4 | Also registered handlers for `RequestValidationError`, `StarletteHTTPException`, and `RateLimitExceeded` (not just `EvalonError`) | The "no FastAPI default error body" rule covers more than our own raises — FastAPI/Starlette generate their own bodies for malformed request bodies (422), unmatched routes (404), wrong HTTP methods (405), and slowapi's rate-limit rejection (429). Verified all four reshape correctly; see §4. |
| 4 | Registration accepts a self-declared `role` field (`admin` or `participant`), defaulting to `participant` | Neither `01-PRD.md` nor `02-ARCHITECTURE.md` specifies how the first organizer account is created outside the seed script. Self-service registration with a chosen role is the simplest mechanism that lets Priya (organizer persona) create an account without an invite/approval flow the MVP doesn't otherwise have. |
| 4 | `email` fields use `str` + a hand-rolled regex (`_EMAIL_PATTERN` in `schemas/user.py`), not Pydantic's `EmailStr` | `EmailStr` requires the `email-validator` package, which isn't in `requirements.txt` and wasn't part of Phase 4's plan — confirmed missing (`ModuleNotFoundError`) before writing the schema. Adding it would be an undeclared new dependency per §10 rule 12. A basic shape check is sufficient for the MVP; noted here rather than silently added. |
| 4 | Criteria weight-sum validation (±0.001 of 1.0) is enforced only on `PUT /hackathons/{id}/criteria` (bulk replace), not on `POST .../criteria` (single add) | A2/the build plan's wording ("save is blocked until the sum is exactly 1.0", "PUT ... bulk replace, transactional") both point at one atomic "save" action. Enforcing it on every single `POST` would make it impossible to build a criteria set up incrementally (weights necessarily don't sum to 1.0 until the last one is added). |
| 4 | `require_hackathon_owner` grants access to *either* the specific hackathon's `admin_id` *or* any user with the global `admin` role | The endpoint list marks some routes `[admin, owner]` together (e.g. `.../participants`) and separately gives admins a cross-hackathon view (`GET /admin/hackathons`). Since this MVP has no staff/judge role below `admin`, the two are consistent only if any admin can manage any hackathon, not just their own. Tested via a *participant* (not another admin) being blocked, which holds under either reading. |
| 4 | No `from __future__ import annotations` in `app/api/v1/auth.py` (present in every other new module) | Reproduced and root-caused a real crash: combined with slowapi's `@limiter.limit()` decorator, postponed annotation evaluation made FastAPI misclassify `UserCreate`/`UserLogin` as **query** parameters instead of the request body (`PydanticUserError: TypeAdapter[...ForwardRef('UserCreate')...Query...] is not fully defined`) — OpenAPI generation crashed with a 500. Fixed by dropping the import in just this one file; documented inline since it's non-obvious and would look like an accidental omission otherwise. |
| 4 | Test isolation uses a dedicated `NullPool`-backed engine (`tests/conftest.py`), not the app's module-level `engine` from `app/database.py` | There's no separate test database in this stack, so tests run against the same Postgres as dev/seed data, isolated per-test via a rolled-back transaction (`join_transaction_mode="create_savepoint"`). The app's real engine uses a pooled connection class; pytest-asyncio gives every test function its own event loop, and a pooled asyncpg connection handed from one test's (closed) loop to the next test's loop crashes with `RuntimeError: ... attached to a different loop`. A `NullPool` test-only engine never keeps a connection alive across a checkout boundary, so this can't happen — the app's real engine and its pool settings are untouched. |
| 4 | `session.refresh(hackathon)` (whole-object refresh, not `attribute_names=["criteria"]`) after every `UPDATE` that touches a hackathon | Reproduced a second real crash: `hackathons.updated_at` has `onupdate=text("now()")`, a server-side value the client doesn't know post-flush. SQLAlchemy marks just that attribute expired after an UPDATE (independent of `expire_on_commit`); refreshing only `criteria` left `updated_at` expired, and Pydantic's synchronous `model_validate` attribute access crashed with `MissingGreenlet` trying to lazy-load it outside an async context. A full refresh reloads every expired/configured attribute (including the `selectin`-loaded `criteria`) in one awaited call. |
| 5 | Added `debug: bool = True` to `Settings` (plus `DEBUG=true` in `.env`/`.env.example`), beyond Phase 5's literal Scope file list | The build plan says the dev emitter is "guarded by `settings.DEBUG`" but no such field existed yet (nothing before Phase 5 needed a debug/production distinction). Defaulting `True` keeps the dev routes usable out of the box on this dev-only demo stack; `.env.example` documents that a real deployment should set it `false`. |
| 5 | `POST /dev/emit/{channel}` reads the body via `Request.json()` instead of a Pydantic/`dict`-typed parameter | The phase's own verification gate calls it with plain `curl -d '{"type":"progress","pct":40}'` — no `Content-Type: application/json` header. FastAPI's body parsing for a typed (`dict`/Pydantic) parameter 422s without that header even though the bytes are valid JSON; `Request.json()` calls `json.loads(await self.body())` directly and doesn't care about the header, matching the gate's literal command instead of requiring an undocumented header. |
| 5 | `EventBus.publish_event` injects `seq` and an ISO `timestamp` into every event's `data`, not just `progress` (the only type the architecture doc's example JSON shows them on) | The doc's prose says "every event carries a monotonic `seq` and an ISO timestamp" as a bus-level guarantee, and dedup-on-reconnect (the reason `seq` exists at all) applies equally to `completed`/`degraded`/`error` — an SSE client reconnecting mid-terminal-event needs the same protection. Implemented once in the bus rather than requiring every future producer to remember to add it. |
| 5 | `EventBus.subscribe` subscribes to Redis pub/sub *before* reading the replay list, then dedupes live messages against the replay's last `seq` | Reading the list first and subscribing after leaves a gap where an event published in between is lost entirely (never in the list snapshot, never delivered live since the subscription started after it was published). Subscribing first means that gap event arrives twice — once via replay, once live — and `seq` dedup on the consumer side (also needed for reconnects) already collapses it for free. |
| 5 | `demo_progress_job` publishes exactly three `progress` events and no terminal event | The phase text says "publishes three progress events" literally, and it's a transport proof, not a real pipeline — there's no `completed` state for a channel that doesn't correspond to a real submission. The SSE endpoint still closes correctly on genuine terminal events (verified separately); this job just doesn't produce one, so a stream connected to it stays open until the client disconnects or the 15s heartbeat cycle continues indefinitely, which is correct for a manual test aid. |
| 6 | Vetted `psf/requests` as the demo repo myself (7.8MB, 128 files, ~2.2s shallow clone) rather than waiting on the operator's §E parallel-track item | PROGRESS.md's §3 table was still empty at the start of this phase and the Verification gate requires submitting "a real small public repo (from PROGRESS.md's vetted list)." Network access to both `api.github.com` and `github.com` was confirmed available, so I picked and timed one myself rather than blocking the phase on it. Recorded in §3 with real numbers, same as the operator would have. |
| 6 | Touched `app/jobs/worker.py`, `app/jobs/queue.py`, `app/api/v1/dev.py`, `app/config.py`, `app/core/exceptions.py`, `app/schemas/submission.py`, and `app/main.py` — none are in Phase 6's literal Scope line (`submissions.py` · `pipeline/{ingestion,file_processor}.py` · `jobs/tasks.py` · `tests/test_pipeline/`) | Flagged to the operator before building, approved. `worker.py`/`queue.py`/`dev.py` were unavoidable: Phase 5's own debt note said `demo_progress_job` (referenced by all three) would be deleted and replaced this phase, and `WorkerSettings.functions` referencing a deleted function would crash-loop the worker container. `config.py` needed new settings (`workspace_root`, `max_repo_files`, `clone_timeout_seconds`, `max_binary_file_mb`, `github_api_timeout_seconds`) per the "zero hardcoded literals" code rule — same precedent as Phase 5's `settings.debug`. `exceptions.py`/`schemas/submission.py`/`main.py` needed the new exception types, request/response schemas, and router registration that `submissions.py` (in-scope) depends on — same precedent as Phase 4's extension of `exceptions.py` beyond its own scope line. |
| 6 | `POST /submissions` validation order: hackathon-active → joined → duplicate-submission dedupe → GitHub URL regex+existence check (network call last) | The build plan's prose lists URL validation first, but doing an unauthenticated GitHub API call (rate-limited to 60/hr) before checking anything free is wasteful — a doomed request (wrong hackathon state, not joined, already submitted) shouldn't spend that budget. Every check still runs synchronously before the record is created and the job is queued, satisfying "before any clone." Verified live: duplicate-submission correctly short-circuits before reaching the GitHub check. |
| 6 | `ingest_repository` is one ARQ job covering both Stage 1 (clone) and Stage 2 (file processing), ending at `status=analyzing` with no further transition | `02-ARCHITECTURE.md`'s status table explicitly groups both stages under `analyzing` ("Phase 6 ingestion... Phase 6 file processing *and* Phase 7 static analysis both sit here"), and the build plan's bullet 4 only asks to wire `pending → cloning → analyzing`. Splitting into two ARQ jobs would need an extra idempotency boundary and a second `submission.status` read/write round trip for no architectural benefit at this size. The idempotency guard (`_ALLOWED_ENTRY_STATES = {pending, cloning}`) covers a crash-and-retry mid-job. |
| 6 | Removed `demo_progress_job`, `enqueue_demo_progress`, and `POST /dev/trigger/{channel}` entirely rather than leaving them alongside the real job | Phase 5's `FUTURE_SCOPE.md` entry already described this as the plan ("will itself be replaced ... in Phase 6+"), and `WorkerSettings.functions` can only reference registered functions — keeping the dead code would mean either a second dummy job or a route that 500s. `GET /dev/emit` and `GET /dev/stream` (channel-agnostic, not tied to the demo job) were kept since they're still useful generic SSE testing aids. |
| 6 | README quality scorer (`score_readme`) uses heading-regex heuristics (`^#+\s*(install\|setup\|...)`) against six weighted categories (20/20/20/15/15/10, summing to 100) rather than an LLM call | P1 ("AI explains, deterministic tools measure... scores are computed from structured tool output, never generated as numbers by an LLM") applies here even though README scoring isn't agent output — it's static-analysis input that later feeds the docs-score fallback formula (`02-ARCHITECTURE.md` §4). Verified against a full-marks fixture (exactly 100) and an empty one (exactly 0). |
| 7 | Split `static_analysis.py`'s implementation into a private `app/pipeline/analyzers/` subpackage (`complexity.py`, `heuristics.py`, `structure.py`, `secrets.py`, `semgrep_runner.py`), beyond Phase 7's literal two-file Scope line | Flagged to the operator before building, approved. Five analyzers each with their own Pydantic report model and resilient function would have pushed `static_analysis.py` well past the 300-line file cap and individual analyzer functions past the 50-line cap if kept in one file. `static_analysis.py` remains the single public orchestrator Phase 8 imports from (`run_static_analysis`, `StaticAnalysisReport`); the subpackage is an implementation detail. |
| 7 | Touched `app/jobs/tasks.py` and `app/config.py`, neither in Phase 7's literal Scope line | Flagged before building, approved. The build plan's own Build step 4 says "Wire into the ingest job," which necessarily touches `tasks.py` — same precedent as Phase 6 touching files outside its Scope line for an explicit build instruction. `config.py` needed seven new settings (`enable_semgrep`, `semgrep_timeout_seconds`, `semgrep_rules_dir`, `complexity_threshold`, `max_code_samples`, `max_sample_lines`, `prompt_budget_tokens`) per the "zero hardcoded literals" code rule — same precedent as Phases 5/6. |
| 7 | Semgrep is gated (`settings.enable_semgrep`, default `False`) but **not wired to a real semgrep invocation** — no `semgrep` pip dependency was added this phase | Flagged to the operator before building, approved. Semgrep needs a real binary, vendored rule packs (never fetch the registry at runtime, per `00-START-HERE.md` delta 10), and is explicitly the build plan's own cut-ladder item 5 ("radon + heuristics carry code quality alone"). Adding an unused, heavy dependency for a feature that's off by default and cuttable would violate §10 rule 12 ("add a dependency ... without flagging it first") for no phase-gate benefit. `analyze_semgrep` returns a clean, evidence-backed disabled/not-configured report either way — turning it on later is a config + one dependency change, documented step-by-step in `backend/rules/README.md`. |
| 7 | `run_static_analysis` and every analyzer function are synchronous, called directly (not via `asyncio.to_thread`) from the async `ingest_repository` job | Matches the established Phase 6 precedent — `file_processor.py`'s Stage-2 functions (`detect_language_breakdown`, `extract_dependencies`, etc.) are already called the same way despite doing file I/O, accepted without a to_thread wrapper since demo repos are capped small (2–15MB). Verified live against `psf/requests` (128 files, 638 Python functions analyzed): the whole static-analysis stage completed in well under a second between SSE events 8 and 9. If semgrep is ever wired for real, its subprocess call (up to a 60s timeout) should be wrapped in `asyncio.to_thread` individually — noted in `backend/rules/README.md` — rather than reintroducing a blanket wrapper around the fast analyzers. |
| 7 | `_safe()`'s per-analyzer catch is `except Exception as exc` (not a narrower exception list) | The phase's own constraint is explicit: "all analyzers behind one orchestrator that never propagates an exception. A failed analyzer contributes nulls and a note." Analyzer input is hostile, arbitrary repository content (malformed UTF-8, pathological regex backtracking, radon/ast internals raising on edge-case syntax) — no fixed exception list can be exhaustive. `07-SPEC-ORIGINAL.md`'s own Stage-4 agent-resilience pattern uses the identical `except Exception as e` catch-all for the same reason (an unpredictable-failure boundary), cited as precedent in the module docstring. |
| 8 | LangGraph used as-is; the 20-minute escape hatch to a plain `async def run_pipeline()` chain was never needed | The graph is strictly linear with no conditional routing — a lock-acquisition timeout doesn't skip nodes structurally, it makes each agent node's own `model_lock_acquired` check short-circuit to an immediate abstention (see below), so `StateGraph.add_edge` in a straight chain was all `graph.py` ever needed. `LLM_PROVIDER=fake pytest tests/test_agents/ -v` ran in 0.67s with no API friction. |
| 8 | Lock-timeout handling is a runtime flag (`state["model_lock_acquired"]`) checked by each agent node, not a conditional graph edge that skips nodes | `acquire_model_lock_node` catches its own `ModelUnavailableError` internally (never lets it propagate) and returns `model_lock_acquired=False`; every subsequent agent node checks that flag and abstains immediately without calling the LLM. This makes `release_model_lock_node` — and every node after it — trivially reached on *every* path through the graph, satisfying "structurally guaranteed" more simply than conditional edges would. |
| 8 | Added a public `EvaluationPipeline.force_release_lock_if_held()` plus a top-level `try/except` around `compiled.ainvoke(...)` in `graph.py` | Every agent node is guaranteed non-raising (`BaseEvaluator.safe_evaluate` catches everything, including a deliberately injected `raise` — proven by `test_injected_exception_in_code_quality_still_completes_degraded`), so the only remaining risk is a bug in `nodes.py`'s own orchestration code (DB errors, etc.) between `acquire_model_lock_node` and `release_model_lock_node`. This safety net forces the lock released, the submission to `failed`, and the clone directory removed, so such a bug can never leave a stuck Redis lock or an orphaned clone — belt-and-suspenders on top of the structural guarantee above, not a substitute for it. |
| 8 | `run_evaluation` is a **second, separate ARQ job**, not folded into `ingest_repository` (unlike Phases 6/7's own precedent of extending that same job) | `ingest_repository`'s idempotency guard only allows re-entry from `pending`/`cloning` — once status reaches `analyzing`, a crash mid-evaluation would never be retried if evaluation lived in the same job. `run_evaluation` re-derives `RepoContext` from the still-on-disk clone (`walk_and_enforce_caps` + `run_static_analysis`, both fast — no re-clone) rather than serializing it through Redis, which keeps a second job cheap and makes a crash mid-evaluation cleanly retryable (`_EVAL_ALLOWED_ENTRY_STATES = {analyzing, evaluating}`). `ingest_repository` enqueues it via `ctx["redis"].enqueue_job(...)` at its own end; `worker.py` registers both. |
| 8 | Interim deterministic fallback formula (`app/orchestration/fallback_scoring.py`) implemented in Phase 8, not deferred to Phase 9's `app/scoring/aggregator.py` as the build plan literally scopes it | Flagged to the operator before building, approved. I3 ("a score without evidence is a bug") applies the moment any agent can abstain — which Phase 8 itself makes possible — so a criterion whose agent abstained needs a real, evidence-backed score *now*, not a TODO. Implemented verbatim from `02-ARCHITECTURE.md` §4, with `modularity_score` narrowed to `avg_file_length` alone (no analyzer tracks dir depth or file-count balance). Logged in `FUTURE_SCOPE.md` for Phase 9 to extract/refine rather than reinvent. |
| 8 | Added `AgentResult.structured_data: dict` beyond the spec's literal field list | `07-SPEC-ORIGINAL.md` §8 gives `innovation`'s input as "project understanding (from repo_understanding agent output)" — but `AgentResult`'s common shape has no field for `repo_understanding`'s extra structured output (`project_goals`, `architecture_pattern`, etc.). A single generic dict field carries any agent's extra fields without special-casing per-agent result types; empty on abstention, and `innovation`'s node falls back to a generic "unknown" understanding when `repo_understanding` abstained, rather than skipping innovation entirely. |
| 8 | Rewrote `FakeLLMProvider.generate()`'s canned JSON shape (`app/agents/llm_provider.py`, built in Phase 3, before any agent schema existed) | Its original shape (`score`, `summary`, `evidence: [str]`) doesn't match any of the three real agents' `_parse_result` schemas — every fake-mode call would have failed parsing and abstained, silently defeating `LLM_PROVIDER=fake` mode (and Phase 9's planned `seed.py --with-evaluations`, which depends on it producing real-looking varied data). Discovered while writing `test_full_pipeline_completes_with_fake_provider`; fixed to return one superset JSON shape valid against all three agents' parsers at once — extra keys a given agent doesn't need are simply ignored. Deterministic-per-prompt and warn-on-use behavior (Phase 3's own verified properties) both preserved. |
| 8 | `BaseEvaluator.safe_evaluate`'s own bug, found by its own test: `_build_prompt(...)` was originally called *outside* the try block, so an exception there (e.g. a Jinja2 template error, or the deliberately injected `raise` in `test_injected_exception_in_code_quality_still_completes_degraded`) escaped uncaught | Fixed by wrapping `_build_prompt` in its own try/except that abstains immediately (no retry — a broken prompt-builder won't produce a different result on retry, unlike a bad *model response*, which still gets the one-retry-with-nudge treatment). This is exactly the class of bug I2 ("no exception escapes an agent node") exists to catch, and the gate's own "inject a deliberate raise" requirement caught it before Ollama ever saw it. |
| 8 | Touched `app/config.py` (`agent_timeout_seconds`, `model_lock_timeout_seconds`), `app/jobs/tasks.py` (`run_evaluation`, `_derive_repo_context`, `_load_evaluation_targets`, plus wiring `ingest_repository`'s enqueue call), and `app/jobs/worker.py` (registering `run_evaluation`) — none in Phase 8's literal Scope line | Flagged to the operator before building, approved. Same precedent as Phases 5–7: `config.py` needed new settings per the zero-hardcoded-literals rule; `tasks.py`/`worker.py` needed the actual call site since nothing else in the codebase invokes the evaluation graph — Phase 8's own build steps require "wiring into the ingest job" just as Phase 7's did. |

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

### Phase 4 — Auth + hackathons + criteria
**Completed:** 2026-08-22 · **Clock:** H9 · **Tag:** `demo-safe-4`

**Built:** `app/core/security.py` (bcrypt hash/verify via the same `CryptContext` pattern as `seed.py`, JWT create/decode via python-jose, `decode_token_from_query()` staged for Phase 5's SSE auth). Extended `app/core/exceptions.py` with a `status_code` on `EvalonError` and eight new API-layer subclasses. `app/core/rate_limit.py` (the shared slowapi `Limiter`). `app/dependencies.py` — `get_current_user`, `require_admin`, `require_hackathon_owner(hackathon_id)` (the last returns the loaded `Hackathon` so handlers don't re-query). Six new Pydantic v2 schema modules under `app/schemas/` (user, hackathon, criterion, participant, submission, common/pagination) with strict Create/Update/Response separation. `app/api/v1/auth.py` (register/login/me, rate-limited) and `app/api/v1/hackathons.py` (full CRUD, status-transition enforcement, single-add + bulk-replace criteria, join, participants/submissions listing, `/admin/hackathons` with stats) — 288 lines, under the 300-line file cap. Wired both routers plus four new exception handlers (`EvalonError`, `RequestValidationError`, `StarletteHTTPException`, `RateLimitExceeded`) into `main.py`. `backend/tests/conftest.py` (per-test rolled-back-transaction isolation on a dedicated `NullPool` engine) and 14 tests across `tests/test_api/test_auth.py` + `test_hackathons.py`. `scripts/smoke_api.sh`.

**Verified:** every gate command run with real output — see §4 for the full list. Highlights: `pytest tests/test_api/ -v` 14/14 green covering every case the build plan names (register/login/me, wrong-password, duplicate-email, no-leaked-`hashed_password`, participant-blocked-from-create, non-owner-blocked-from-edit, weight-sum-rejected-with-actual-sum-in-message, invalid-status-transition-rejected, double-join-409); full suite (Phase 3 + 4) 20/20 green; `./scripts/smoke_api.sh` clean end-to-end against the live seeded stack; manual curl coverage of every remaining endpoint (PATCH, DELETE + cascade, pagination envelopes, nested participant/user); the `{"detail","error_code"}` error-shape guarantee verified against FastAPI's *own* defaults (422 validation, 404 unmatched route, 405 wrong method), not just our raises; seed data (`users=4, hackathons=1, criteria=3, participants=3`) re-confirmed unchanged after every manual/smoke run.

**Deviated:** Hit and fixed two real crashes, both logged in §6 with root cause: (1) `from __future__ import annotations` + slowapi's `@limiter.limit()` decorator made FastAPI misclassify `UserCreate`/`UserLogin` as query params instead of request bodies, crashing OpenAPI generation — fixed by dropping that import in `auth.py` only. (2) `hackathons.updated_at`'s `onupdate=text("now()")` left that attribute expired after any UPDATE; refreshing only `criteria` post-commit left `updated_at` expired and crashed Pydantic's synchronous serialization with `MissingGreenlet` — fixed by refreshing the whole object. Also hit and fixed a test-infra-only issue: pytest-asyncio's function-scoped event loops don't mix with the app's pooled async engine (`RuntimeError: attached to a different loop`) — tests use a dedicated `NullPool` engine instead, the app's real engine/pool settings are untouched. Interpreted two spec ambiguities (documented in §6): registration accepts a self-declared `role`; criteria weight-sum validation lives only on the bulk-replace endpoint, not single-add. Used a hand-rolled email regex instead of Pydantic's `EmailStr` to avoid an undeclared new dependency (`email-validator` isn't installed).

**Debt:** none new — no `TODO(evalon):` placeholders introduced this phase, so no `FUTURE_SCOPE.md` entry needed. Refresh-token rotation was already logged as cut in Phase 0/1's `FUTURE_SCOPE.md`; this phase just implements the one-long-lived-token design it describes.

**Next session must know:** Phase 5 (event bus + SSE + ARQ) can now build on real auth — `decode_token_from_query()` in `app/core/security.py` is already staged for SSE's `?token=` auth pattern per the architecture doc, don't reinvent it. `require_hackathon_owner` treats *any* `admin`-role user as authorized on *any* hackathon (not just their own) — intentional per §6, keep this in mind if Phase 13's admin dashboard needs a stricter per-hackathon staff concept later. The `backend/tests/` directory is baked into the image at build time (same as `backend/app/`) — editing test files requires `docker compose up -d --build backend worker` before `make test` sees them, exactly like app code (Phase 2's note about `alembic/`/`app/` applies equally to `tests/`).

---

### Phase 5 — Event bus + SSE + ARQ
**Completed:** 2026-08-22 · **Clock:** H10.5 · **Tag:** `demo-safe-5`

**Built:** `app/core/events.py` — `EventBus` (Redis-backed `publish_event`/`subscribe`: RPUSH + LTRIM 200 + EXPIRE 2h + PUBLISH, monotonic per-channel `seq` and ISO timestamp injected into every event's `data`, replay-list-then-pub/sub with `seq`-based dedup so a gap between the two never loses an event). `app/jobs/queue.py` (API-side ARQ pool + `enqueue_demo_progress`). `app/jobs/tasks.py` — `demo_progress_job`, a dev-only job publishing three `progress` events, replacing the Phase 1 `_noop` placeholder. `app/jobs/worker.py` — registers the real job and fills in the `WorkerSettings` the build plan specifies (`job_timeout=900, retry_jobs=True, max_tries=3, keep_result=3600`). `app/api/v1/stream.py` — the real `GET /submissions/{id}/status?token=` SSE endpoint (`decode_token_from_query`, in-body auth rejection, `: ping` heartbeat every 15s, closes on `completed`/`degraded`/`failed`) plus the shared `sse_event_stream`/`format_sse` helpers. `app/api/v1/dev.py` — `POST /dev/emit/{channel}`, `GET /dev/stream/{channel}` (unauthenticated), `POST /dev/trigger/{channel}` (enqueues the ARQ job), all guarded by a new `settings.debug` (defaults `True`). Wired both routers into `main.py`. `backend/tests/test_core/test_events.py` (4 tests, fakeredis-backed, including a genuine async pub/sub late-subscriber test).

**Verified:** every gate command run with real output — see §4 for the full list. Highlights: `pytest tests/test_core/test_events.py -v` 4/4 green; full suite 24/24 green; the literal gate curl dance (`dev/stream` connected first, `dev/emit` fired from a second terminal, delivered live, then a *reconnect* replayed the same event from the top — the property that makes a mid-demo refresh safe); the ARQ job proven end to end (`dev/trigger` → worker log shows pickup/finish → all 3 `progress` events arrived on the SSE stream, worker and API never sharing a process); the real auth-gated endpoint rejecting a missing token as `HTTP 200` + `event: error` in the body (never a bare 401) and accepting a real seeded-admin JWT on the real `evalon:progress:{id}` channel naming; the `settings.debug` guard checked directly (404 when off, passes when on).

**Deviated:** Added `settings.debug` (not in Phase 5's literal Scope) since the build plan requires a debug guard that didn't yet exist. Changed the dev emit endpoint's body parsing from a typed parameter to raw `Request.json()` after the literal gate curl command (no `Content-Type` header) 422'd against FastAPI's normal typed-body parsing — root-caused and fixed, not worked around. Standardized `seq`/`timestamp` injection across every event type, not just `progress`, since the dedup property they exist for applies equally to terminal events. All four logged in §6 with reasoning.

**Debt:** `demo_progress_job` is intentionally dev-only (`TODO(evalon):` marked, `FUTURE_SCOPE.md` updated) — Phase 6+ replaces it with the real `ingest_repository`/`run_evaluation_pipeline` jobs and it goes away then, same lifecycle the old `_noop` placeholder had.

**Next session must know:** Phase 6 (submissions + ingestion) is the first real producer on this transport — it should publish onto `evalon:progress:{submission_id}` using `get_event_bus().publish_event(...)` directly (no new bus needed) and must follow the idempotency guard from `02-ARCHITECTURE.md` §7 (check `submission.status` first, return early if already progressed) before writing anything, since ARQ retries are on. The real SSE endpoint in `stream.py` does **not** check that a submission exists or that the caller owns it — Phase 6 should decide whether to add that check there once submissions are real (currently just proves the transport, per this phase's explicit "nothing depends on a repository existing" constraint). `app/core/events.py`'s `get_event_bus()` opens its own Redis connection (same `@lru_cache` singleton pattern as `model_queue.py`'s `get_model_queue_manager()`) — don't construct `EventBus` directly outside tests.

---

### Phase 6 — Submissions + ingestion + file processing
**Completed:** 2026-08-22 · **Clock:** H12.5 · **Tag:** `demo-safe-6`

**Built:** `app/api/v1/submissions.py` — `POST/GET/DELETE /submissions`, all four Stage-0 checks (hackathon active, joined, not-already-submitted with delta-D2 `attempt` incrementing, GitHub URL regex+existence) run synchronously before queueing. `app/pipeline/ingestion.py` — GitHub URL parsing/existence check, `git.Repo.clone_from(depth=1, single_branch=True)` off the event loop via `asyncio.to_thread` with a wait-for timeout, and `walk_and_enforce_caps` (path-contained via `resolve().is_relative_to(root)`, symlinks/excluded-dirs skipped, binaries >1MB skipped, 50MB/5000-file caps enforced mid-walk). `app/pipeline/file_processor.py` — language breakdown by extension+line count, project-type detection from root manifests, dependency extraction (`package.json`/`requirements.txt`/`pyproject.toml`/`Cargo.toml`/`go.mod`), tech-stack display names, and the 0-100 six-category README scorer. `app/jobs/tasks.py` — the real `ingest_repository` ARQ job, replacing `demo_progress_job`, publishing 7 `progress` events across `cloning`→`analyzing` and ending at `status=analyzing`. `backend/tests/test_pipeline/` (31 tests). Necessarily touched `worker.py`/`queue.py`/`dev.py` (demo job removal), `config.py` (new settings), `exceptions.py`/`schemas/submission.py`/`main.py` (new types/schemas/routing) — all flagged to the operator before building, per §6.

**Verified:** every gate command run with real output — see §4 for the full list. Highlights: `pytest tests/test_pipeline/ -v` 31/31 green; full suite (Phase 3-6) 55/55 green; a real submission of `psf/requests` (network-vetted this phase, see §3) returned `201` in 613ms with GitHub metadata populated; the SSE stream showed **7** monotonically-increasing `progress` events (5→15→18→22→26→30→34, ≥6 required) with correct `cloning`/`analyzing` stage names; reconnecting replayed the identical 7 events with **zero duplicates**; the worker log showed a clean 2.30s job with no overlap; the clone persisted on disk and was removed on `DELETE`; both exact-wording rejections (`"That repository is private or doesn't exist."`, never "Invalid input") and the duplicate-submission 409 were verified live; seed data integrity re-confirmed unchanged after cleanup.

**Deviated:** Vetted a demo repo myself (`psf/requests`) since the operator's §3 table was still empty and the gate requires one — logged with real numbers in §3/§6. Reordered Stage-0 checks to put the network-bound GitHub call last (resource-conscious, not a spec violation — clone still only happens in the background job either way). Combined Stage 1+2 into one ARQ job ending at `analyzing`, matching the architecture doc's own grouping of both stages under that status. Removed the dev-only `demo_progress_job`/`enqueue_demo_progress`/`POST /dev/trigger` entirely rather than leaving them dangling, per Phase 5's own stated plan. All reasoning in §6.

**Debt:** SSE ownership-gating on `/submissions/{id}/status` remains open (flagged in Phase 5, not resolved here — `stream.py` isn't in this phase's scope); low-severity since only stage names/messages/tech-stack ever flow over it. Dependency extraction is root-manifest-only with a small curated display-name map — acceptable heuristic depth for the timebox, not a stub. Both noted in §5/`FUTURE_SCOPE.md`.

**Next session must know:** Phase 7 (static analysis + RepoContext) continues from `status=analyzing` — it does **not** introduce a new status, just runs radon/heuristics/semgrep and eventually transitions to `evaluating` once Phase 8's agents exist. It should record `analysis_completed_at` when its report is assembled (Phase 6 only ever set `clone_completed_at`). The clone directory (`/workspace/repos/{submission_id}/`) is still on disk at the end of `ingest_repository` — Phase 7 can read directly from `clone_result`-equivalent paths without re-cloning; only `cleanup_node` (Phase 8/9's graph) or a `DELETE` before evaluation removes it. `walk_and_enforce_caps`/`FileEntry` in `ingestion.py` and every function in `file_processor.py` are pure and already unit-tested — Phase 7's static analysis can reuse the same `FileEntry` list from `CloneResult.files` rather than re-walking the tree.

---

### Phase 7 — Static analysis + RepoContext
**Completed:** 2026-08-22 · **Clock:** H14 · **Tag:** `demo-safe-7`

**Built:** `app/pipeline/static_analysis.py` — `StaticAnalysisReport` (Pydantic) and the `run_static_analysis` orchestrator, which never propagates an exception (`_safe()` catches per-analyzer, contributing nulls + an `analyzer_notes` entry on failure). Five analyzers under a new `app/pipeline/analyzers/` subpackage: `complexity.py` (radon `cc_visit`/`mi_visit` + `ast`-based docstring coverage, Python only), `heuristics.py` (file/function length, brace/indent nesting depth, comment ratio, TODO/FIXME density, try-block-vs-risky-call-site ratio — all languages), `structure.py` (tests dir, CI config, Dockerfile, `.env.example`, `.gitignore` quality, LICENSE, README score passed in from Phase 6), `secrets.py` (regex scanner for AWS keys/private-key headers/generic secret-shaped assignments, with a placeholder-value filter, never echoes the matched value itself), `semgrep_runner.py` (stub, gated by new `settings.enable_semgrep`, default `False`). `app/pipeline/context_builder.py` — `RepoContext` and `CodeSample` Pydantic models; code sampling selects the top 5 non-test source files by size, streams each up to 500 lines (never loads a whole file), then hard-truncates the combined sample set to a 2048-token (≈8192-char) prompt budget. `backend/rules/README.md` documenting the exact steps to wire real semgrep later. Wired into `app/jobs/tasks.py`'s `ingest_repository`: static analysis runs after tech-stack detection (still inside `status=analyzing`), emits progress events framing the stage, and sets `analysis_completed_at`. `backend/tests/fixtures/sample_repo/` — a deliberately messy two-file fixture (one 21-line-branching, docstring-free function; two hardcoded-secret-shaped constants; no tests/CI/Dockerfile/LICENSE/`.gitignore`) plus 24 new tests across `test_static_analysis.py` and `test_context_builder.py`.

**Verified:** every gate command run with real output — see §4 for the full list. Highlights: `pytest tests/test_pipeline/ -v` 55/55 green (24 new); full suite (Phase 3–7) 79/79 green; a real submission of `psf/requests` produced 10 monotonically increasing SSE `progress` events including the 3 new Phase 7 events, and `analysis_completed_at` was populated in the DB; the full `StaticAnalysisReport` was dumped as real JSON against that live clone —
```json
{
  "complexity": {"functions_analyzed": 638, "over_threshold_count": 13, "worst_function": "_encode_files",
    "worst_complexity": 21, "average_complexity": 2.9, "maintainability_index": 67.02,
    "evidence": "13 function(s) exceed cyclomatic complexity 10 out of 638 analyzed (worst: _encode_files in src/requests/models.py, complexity 21). Average maintainability index: 67.0."},
  "docstrings": {"definitions_total": 807, "definitions_documented": 292, "docstring_ratio": 0.362,
    "evidence": "292/807 functions and classes have docstrings (36% coverage)."},
  "heuristics": {"files_analyzed": 37, "avg_file_length": 325.2, "max_file_length": 3094,
    "longest_file": "tests/test_requests.py", "avg_function_length": 14.7, "max_nesting_depth": 8,
    "comment_ratio": 0.067, "todo_count": 18, "try_block_count": 81, "risky_call_site_count": 145,
    "error_handling_ratio": 0.559,
    "evidence": "37 source file(s) analyzed. Longest: tests/test_requests.py (3094 lines, avg 325). Max nesting depth 8. 18 TODO/FIXME marker(s). 81 try block(s) against 145 risky call site(s)."},
  "structure": {"has_tests_dir": true, "has_ci_config": true, "has_dockerfile": false, "has_env_example": false,
    "has_gitignore": true, "gitignore_quality_pct": 50, "has_license": true, "readme_score": 55,
    "evidence": "tests/: present. CI config: present. Dockerfile: missing. .env.example: missing. .gitignore: 50% common patterns covered. LICENSE: present. README score: 55/100."},
  "secrets": {"findings_count": 4,
    "findings": ["Private key header in tests/certs/valid/server/server.key:1", "... 3 more"],
    "evidence": "4 potential secret(s) detected (e.g., Private key header in tests/certs/valid/server/server.key:1)."},
  "semgrep": {"enabled": false, "findings_count": 0, "findings": [],
    "evidence": "Semgrep is disabled for this evaluation (ENABLE_SEMGREP=false); antipattern scoring falls back to 0 findings.", "error": null},
  "analyzer_notes": []
}
```
— code samples selected: `src/requests/{models,utils,sessions,adapters,cookies}.py`. A grep-equivalent script confirmed all 6 sub-reports' `evidence` fields non-empty. An AST-based function/file-length check over `app/pipeline/` found one 58-line function, split it, re-checked clean (all functions ≤50 lines, all files ≤300, largest `analyzers/heuristics.py` at 162). Base gate (`make up`, `docker compose ps`, health, `make migrate`, `make seed`, `make model-status`) all re-confirmed after every rebuild. Cleanup verified: test submission deleted (204→404), clone directory removed, seed data unchanged.

**Deviated:** Split the two-file Scope line into a private `analyzers/` subpackage to respect the file/function length code rules — flagged and approved before building. Touched `tasks.py`/`config.py` outside the literal Scope line, both directly required by the phase's own build instructions (same precedent as Phases 5/6). Did not add the `semgrep` pip dependency — implemented the gate/hook structurally but left `analyze_semgrep` a stub, since semgrep needs a real binary + vendored rules + network-free operation and is explicitly cut-ladder item 5; flagged and approved. Analyzer functions are synchronous, called directly (not `asyncio.to_thread`-wrapped) from the async job, matching the established Phase 6 `file_processor.py` convention rather than introducing thread-safe SSE-callback complexity for sub-second work. All five reasoned out in §6.

**Debt:** `semgrep_runner.py`'s `analyze_semgrep` is a labelled stub (`TODO(evalon):`, `FUTURE_SCOPE.md` updated) — turning it on is a config + one dependency change per `backend/rules/README.md`. Dependency-extraction shallowness (Phase 6 debt) and the SSE ownership gap (Phase 5/6 debt) are unchanged, still open.

**Next session must know:** Phase 8 (agents + graph + resilience) is the next status transition (`analyzing` → `evaluating`) — it should call `app.pipeline.context_builder.build_repo_context(...)` fresh inside its `build_context_node` (re-reading the still-on-disk clone directory and re-running `run_static_analysis`), matching `07-SPEC-ORIGINAL.md`'s own framing of that node ("assembles final RepoContext from DB and file system"); there is no DB column that persists `StaticAnalysisReport`/`RepoContext` between Phase 7's ingest job and Phase 8's evaluation job by design — recompute, don't try to read one back. `StaticAnalysisReport`'s five sub-reports map directly onto `02-ARCHITECTURE.md` §4's fallback formula fields (`complexity.over_threshold_count`→30%, heuristics avg-file-length/nesting/file-count→25% modularity, `docstrings.docstring_ratio` + `structure.readme_score`→20% docs, `heuristics.error_handling_ratio`→15%, `semgrep.findings_count` — currently always 0, disabled — →10% antipattern); Phase 9's aggregator should read those fields directly rather than re-deriving them.

---

### Phase 8 — Agents + sequential graph + resilience
**Completed:** 2026-08-22 · **Clock:** H16.5 · **Tag:** `demo-safe-8`

**Built:** Three real agents (`repo_understanding`, `code_quality`, `innovation`) subclassing `BaseEvaluator`, whose `safe_evaluate()` guarantees an `AgentResult` on every path (timeout, lock unavailability, malformed JSON with one retry, or any other exception — never a raise). Jinja2 prompts per `07-SPEC-ORIGINAL.md` §8's rubrics/weights/calibration anchor. A LangGraph `StateGraph` (`orchestration/{state,nodes,graph}.py`) running the exact node order — `build_context → acquire_model_lock → repo_understanding → code_quality → innovation → release_model_lock → aggregate → generate_report → comparative → save_results → cleanup` — with the inference lock held once across all three agents via manual `__aenter__`/`__aexit__` (not a single `async with` block, since the lock must span multiple discrete node calls). A second ARQ job, `run_evaluation`, wired after `ingest_repository`. An interim deterministic fallback-scoring module (`orchestration/fallback_scoring.py`), implemented one phase early (see Decisions) so I3 holds the moment any agent abstains.

**Verified:** every gate command run with real output.
```
$ LLM_PROVIDER=fake pytest tests/test_agents/ -v
9 passed in 0.67s   (valid path, retry-then-succeed, retry-then-abstain, timeout-abstain,
                      lock-unavailable-abstain, arbitrary-exception-abstain, full pipeline
                      via FakeLLMProvider, injected-raise-in-code_quality → degraded with a
                      valid score, lock-timeout → all 3 abstain → still reaches cleanup)

$ docker compose exec backend pytest -v      # full suite, Phase 3-8
88 passed in 6.78s

# Real end-to-end run against psf/requests, live Ollama:
agent_started  repo_understanding  10:58:42.402850
agent_finished repo_understanding  10:58:58  duration=16.514s
agent_started  code_quality        10:58:58.921140   <- starts only after repo_understanding finished
agent_finished code_quality        10:59:17  duration=18.537s
agent_started  innovation          10:59:17.461949   <- starts only after code_quality finished
agent_finished innovation          10:59:25  duration=8.303s
evaluation_pipeline_finished        duration=43.42s

DB: evaluations.status=completed, final_score=70.150, agents_abstained=[]
agent_results: 3 rows, all with real evidence, e.g.
  "13 of 638 functions exceed complexity threshold 10" (code_quality)
  "Only 36% of functions and classes have docstrings" (code_quality)
/workspace/repos/ empty afterward (cleanup_node ran); model-status showed holder:null, current:null (no stuck lock)
```
All three gate requirements met: (1) zero timestamp overlap between agents, live-proven above; (2) a deliberate `raise` injected into `code_quality` still completes `degraded` with a non-null score, proven by `test_injected_exception_in_code_quality_still_completes_degraded`; (3) the graph reaches `cleanup_node` on every path including lock-timeout, proven by `test_lock_timeout_abstains_all_three_and_reaches_cleanup` (fakeredis-simulated) and live-confirmed by the real run's empty `/workspace/repos/`.

**Deviated:** LangGraph's 20-minute escape hatch was never triggered — the graph's strict linearity meant no conditional-edge friction. A lock-acquisition timeout is handled as a per-node runtime check (`state["model_lock_acquired"]`) rather than a graph-structural skip, which is simpler and still makes every downstream node's reachability trivially guaranteed. `RepoContext` re-derivation happens in `run_evaluation` (tasks.py) before the graph starts, not inside `build_context_node` itself as Phase 7's handoff note suggested — functionally the same "recompute, don't persist" principle, just placed at the job boundary so the graph's own nodes stay pure evaluation logic. Full reasoning for every out-of-scope touch and design call is in §6.

**Debt:** `comparative_node` is a no-op stub; `fallback_scoring.py` and `generate_report_node`'s report shape are both intentionally minimal, pre-empting Phase 9's `app/scoring/` and `app/agents/comparative.py`. All three are `TODO(evalon):`-marked with `FUTURE_SCOPE.md` entries. `FakeLLMProvider`'s canned JSON shape was rewritten to match the real agent schemas (a Phase 3 file, necessarily touched — see Decisions); no test previously depended on its old shape, so nothing broke.

**Next session must know:** Phase 9 owns `app/scoring/{aggregator,normalizer,report_generator}.py` and `app/agents/comparative.py` — when building the real aggregator, read `orchestration/fallback_scoring.py` first and extract/refine rather than reimplement; the formula is already verbatim from `02-ARCHITECTURE.md` §4 and already wired into `nodes.py`'s `aggregate_node`/`save_results_node`. The `criteria.agent_id` → agent mapping (`code_quality`, `innovation`, `repo_understanding`) is load-bearing for `AgentResult` persistence — any hackathon whose criteria don't map 1:1 to those three agent_ids will silently skip persisting that agent's row (logged as a warning), which Phase 9's aggregator should probably surface more visibly.

---

## §8 — Rehearsal log *(Phase 15)*

| Run | Duration | Degradation drill | What broke | Fixed |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

Target: under 4 minutes, three clean runs including the drill.
