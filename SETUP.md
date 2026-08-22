# Setup

## Prerequisites

- Docker Desktop (or a compatible Docker Engine + Compose v2)
- [Ollama](https://ollama.com), installed **natively on the host** — see "Why Ollama runs natively" below before you reach for a container
- `git`
- ~6GB free disk for the two Ollama models, plus room for Docker images/volumes

### Minimum hardware

| Tier | RAM | Notes |
|---|---|---|
| Minimum | 16GB | 8GB for the OS + Docker Desktop, 8GB for the inference model. Works, but the embedding model evicts the inference model on every switch (`EMBED_COEXIST=false`) — expect a 30–60s reload cost around chatbot/embedding activity. |
| Recommended | 24GB | Both models coexist in memory (`EMBED_COEXIST=true`, the default). No reload cost between evaluation and chatbot activity. This is what the reference build was verified on. |
| Apple Silicon (M-series) | any of the above | Fully supported — native Ollama uses Metal for GPU acceleration. This is the reference platform. |
| NVIDIA GPU (Linux) | any of the above | Supported. Uncomment the GPU block in `docker-compose.yml`'s Ollama service if you choose to containerize Ollama instead of running it natively (not the default path — see below). |
| CPU-only | 16GB+ | Supported but slow — expect roughly 5–10 minutes per evaluation instead of ~45–75 seconds. |

## Why Ollama runs natively, not in Docker

**This is the single most important fact in this file.** Docker Desktop on macOS runs containers inside a Linux VM with no Metal GPU passthrough. A 7B parameter model running inside that VM falls back to CPU-only inference — 5 to 15× slower than native. An evaluation that takes 45–75 seconds on native Ollama would take 10+ minutes containerized, which breaks both the demo and the whole point of a fast local-first pipeline.

So: install Ollama as a native macOS/Linux/Windows process (`brew install ollama`, or the desktop app, or your platform's package), not as a `docker-compose` service. The backend and worker containers reach it over `http://host.docker.internal:11434` — Docker Desktop's built-in host-loopback DNS name, already set as `OLLAMA_BASE_URL` in `.env.example`. No `OLLAMA_HOST` configuration is required on macOS; Ollama listens on all interfaces by default.

`docker-compose.yml` keeps a **commented-out** Ollama service definition for Linux hosts with an NVIDIA GPU, where container GPU passthrough does work and containerizing Ollama is a reasonable choice. It's off by default because the reference platform for this build is Apple Silicon.

## 1. Clone and configure

```bash
git clone <repo-url> evalon && cd evalon
cp .env.example .env
```

The defaults in `.env.example` work as-is for local development. The one you should change before anything beyond a local demo: `JWT_SECRET_KEY`.

## 2. Pull the models

Evalon uses exactly two models — never a third:

```bash
ollama pull qwen2.5-coder:7b     # ~4.7GB — all agent inference
ollama pull nomic-embed-text     # ~274MB — all embeddings (chatbot RAG retrieval)
```

Verify Ollama is reachable and both models are present:

```bash
curl -s localhost:11434/api/version
ollama list
```

## 3. Start the stack

```bash
make up
```

This builds and starts all 5 containers (`postgres`, `redis`, `backend`, `worker`, `frontend`) under the isolated Compose project name `evalon-mvp` (see `.env.example`'s comment on why this is pinned rather than left to the directory-name default — it avoids colliding with any pre-existing, unrelated Docker state on the same machine).

Confirm everything is healthy:

```bash
docker compose ps
curl -s localhost:8000/api/v1/health | jq
# {"status":"ok","postgres":true,"redis":true,"ollama":true,"version":"0.1.0"}
```

`ollama: true` confirms the backend container can reach native Ollama over `host.docker.internal`. If it's `false`, Ollama isn't running, or isn't listening on all interfaces — see Troubleshooting.

## 4. Initialize the database

```bash
make migrate      # alembic upgrade head — creates all 12 tables + the pgvector extension
make seed         # demo admin, 3 participants, one active hackathon with weighted criteria
```

`make seed` is idempotent — running it twice never duplicates rows. The first admin account it creates is `admin@evalon.dev` / `admin123`; participants are `participant1@evalon.dev` .. `participant3@evalon.dev` / `test123`.

To seed fully-evaluated fixture submissions (useful for exploring the report/dashboard UI without waiting on real inference — these are clearly labelled as fixtures, never real AI output):

```bash
make seed -- --with-evaluations
```

## 5. Run a demo hackathon, step by step

1. Open `http://localhost:3000` and log in as `admin@evalon.dev` / `admin123`.
2. In a second browser (or incognito tab), register a new participant account.
3. As the participant, go to `/participant/hackathons`, open the seeded active hackathon, and submit a small public GitHub repo URL (2–15MB, under 2000 files — see `PROGRESS.md` §3 for a pre-vetted example).
4. Watch the live progress stream: clone → static analysis → three agents, each completing in order.
5. On completion, the full evaluation report renders: hero score, radar chart, per-criterion evidence popovers, and — once at least 3 submissions exist — comparative standing against the pool.
6. As the admin, open `/admin/hackathons/{id}/dashboard` to watch the same submission's progress reflected live in the aggregate stats, then `/admin/hackathons/{id}` → **Finalize rankings** to publish the leaderboard.
7. Back as the participant, `/participant/leaderboard/{hackathonId}` is now visible.

### Expected first-run timing

The **first** evaluation after a fresh Ollama install is slower than every subsequent one — the model has to load into memory for the first time (typically 30–60 seconds beyond the model's normal generation time; the exact number depends on disk speed and whether the model was already cached by the OS). Model *downloads* (`ollama pull`, step 2) are one-time and not part of this — do them before you start timing anything.

Once warm, a full 3-agent evaluation against a small repo takes roughly 45–75 seconds end to end on Apple Silicon with `qwen2.5-coder:7b` (measured: `repo_understanding` ~16s, `code_quality` ~19s, `innovation` ~8s, plus clone/analysis overhead — see `PROGRESS.md` §3 for the exact reference numbers).

### Monitoring the model queue

Evalon serializes all inference through one Redis-backed lock — never two models loaded at once, never two agents calling Ollama in parallel. To see its live state at any point:

```bash
make model-status
```

Returns real-time JSON: whether Ollama is reachable, which model is currently loaded, who holds the inference lock (if anyone), and the queue depth of anything waiting behind it.

## Troubleshooting

**`ollama: false` in the health check, but `ollama list` works fine locally.** Ollama is bound to `127.0.0.1` only. On macOS this shouldn't happen by default, but if it does, restart Ollama and confirm `curl http://localhost:11434/api/version` responds, then confirm the *container* can reach it: `docker run --rm curlimages/curl -s http://host.docker.internal:11434/api/version`.

**Postgres auth fails immediately after `make up`, even with a fresh `.env`.** Almost always a stale Docker volume from an earlier, differently-configured project reusing the same Compose project name. Confirm `COMPOSE_PROJECT_NAME=evalon-mvp` is actually set in your `.env` (not just `.env.example`) — `docker compose up` silently reuses whatever volume already exists under the active project name, baked-in credentials and all.

**`docker compose exec backend pytest` finds nothing to collect.** The image is built via `COPY . .` from `backend/` at build time — editing anything under `backend/app/`, `backend/alembic/`, or `backend/tests/` requires an image rebuild (`docker compose up -d --build backend worker`, or just `make up` again) before the containers see it. `scripts/` is the one directory that's live-mounted read-only, so `make seed` picks up edits immediately.

**A submission is stuck at `evaluating` with no progress.** Check `make model-status` — if `holder` is non-null and hasn't changed in several minutes, the lock may be stuck (a crashed process that never hit its `finally` release, though this is defended against). Force-release it:

```bash
make model-unlock
```

Then retry the submission via `POST /api/v1/evaluations/{submission_id}/retry` (or the UI's retry action on a `failed` submission).

**An evaluation completed but shows a `degraded` amber banner.** This is not a bug — it means at least one agent abstained (timeout, lock contention, or a malformed response) and its criterion fell back to a deterministic, still-evidence-backed score computed straight from static analysis. See `DEBUGGING_GUIDE.md` for what to check if this happens on every submission rather than occasionally.

**`npm install` warns about a Next.js CVE.** Known and tracked — `next@14.2.18` was pinned in Phase 1 before the advisory; see `FUTURE_SCOPE.md`. Not a setup problem on your end.

**Running in a cloud VM / no Apple Silicon available.** Everything above still applies — install Ollama natively on whatever host you're using (Linux native install, not containerized, unless you have GPU passthrough configured — see "Why Ollama runs natively"). Expect CPU-only timing (5–10 min/evaluation) unless the VM has GPU passthrough.
