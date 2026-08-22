# Phase 1 — Infrastructure + health

**Completed:** 2026-08-22 · **Clock:** H3 · **Tag:** `demo-safe-1`

## What was built

`docker-compose.yml` (5 services: `postgres` on `pgvector/pgvector:pg16`, `redis`, `backend`, `worker`, `frontend`, plus a commented-out Ollama block for Linux/NVIDIA users), `backend/Dockerfile`, pinned `backend/requirements.txt`, `backend/app/{config,database,main}.py`, `GET /api/v1/health` probing Postgres/Redis/Ollama concurrently, a working `Makefile` (`up`/`down`/`logs`/`shell`/`ps`), a Postgres init script creating the `vector` extension, a placeholder ARQ `worker.py` so the worker container has a function to run at all, and a minimal Next.js 14 skeleton so the `frontend` service builds.

## Architectural decisions made

`COMPOSE_PROJECT_NAME=evalon-mvp` pinned in `.env.example`, isolating this project's Docker volumes from any pre-existing unrelated state on the same dev machine (see Deviations).

## Deviations from plan and why

Hit a real collision: this dev machine already had unrelated Docker state (stopped `evalon_nginx`/`evalon_ollama` containers, Postgres/Redis volumes from an older, defunct attempt) under the default Compose project name `evalon`. The first `make up` started cleanly but the health check returned `postgres: false` with `InvalidPasswordError` — Postgres was reusing the old volume's baked-in credentials instead of re-initializing with `.env`'s. Resolved by pinning an isolated project name rather than deleting the old state. Also built a minimal `frontend/` skeleton and `worker.py`'s placeholder `_noop` task beyond the phase's literal scope line — both directly implied by the 5-service Compose table (ARQ's `WorkerSettings` needs at least one registered function to start without crash-looping).

## Known issues / technical debt introduced

`worker.py`'s `_noop` task and the bare frontend skeleton are intentional, `TODO(evalon):`-marked placeholders — both replaced in later phases (Phase 5 and Phase 10 respectively). Old unrelated Docker state is still on disk, left for the operator to clean up manually.

## Testing results

```
$ make up && docker compose ps
postgres  Up (healthy)   redis  Up (healthy)   backend  Up   worker  Up   frontend  Up

$ curl -s localhost:8000/api/v1/health | jq
{"status":"ok","postgres":true,"redis":true,"ollama":true,"version":"0.1.0"}

$ docker compose exec postgres psql -U evalon -c "\dx"
vector | 0.8.5 | public | vector data type and ivfflat and hnsw access methods
```
`ollama: true` confirmed `host.docker.internal:11434` reachability from inside the backend container.

## What to build next

Phase 2 (data layer + seed): always `cp .env.example .env` (or verify `COMPOSE_PROJECT_NAME=evalon-mvp` is set) before `make up` on this machine — the volume collision above is silent and produces a confusing Postgres auth error, not an obvious "wrong volume" message.
