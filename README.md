# Evalon

> **Every score traces to evidence in the repository.**

"Good code quality" is a failure mode for a hackathon evaluation tool. "12 functions exceed cyclomatic complexity 10, 0% docstring coverage in core modules" is the standard Evalon is built to. Every number a participant sees is either computed directly from static-analysis output, or is an AI interpretation that cites the specific finding it's interpreting — never an LLM inventing a score.

## The problem

Hackathon judging doesn't scale. A handful of judges skim dozens of repos in a weekend, scoring on gut feel against loosely-defined criteria, and participants get a number with no explanation. Good submissions get missed for being under-demoed; bad ones get through on a slick pitch. Nobody — not the participant, not the organizer, not an auditor after the fact — can point at *why* a score landed where it did.

## What Evalon does

Organizers create a hackathon with weighted judging criteria (code quality, innovation, repository understanding — configurable, must sum to 1.0). Participants submit a public GitHub repository URL. Evalon:

1. Clones the repo (read-only, shallow, size- and file-count-capped)
2. Runs deterministic static analysis — cyclomatic complexity, docstring coverage, structural heuristics, secret-pattern scanning
3. Feeds that analysis, not the raw code, to three specialized LLM agents (`repo_understanding`, `code_quality`, `innovation`), each producing a score **and** an evidence array
4. Aggregates into a weighted final score with full per-criterion evidence, comparative standing against the rest of the pool, and a live progress stream the participant watches in real time
5. Lets the participant ask a RAG-grounded mentor chatbot follow-up questions about their own result — never another participant's

If an LLM agent fails or times out, its criterion falls back to a deterministic formula computed straight from the static-analysis numbers — never a guess, never a crash. The evaluation still completes, marked `degraded`, with a real score and real evidence.

## Screenshots

*(Populate at demo time — each capture the live app, not mockups.)*

| Screenshot | Shows |
|---|---|
| `docs/screenshots/evaluation-report.png` | Hero `Verdict` score, radar chart with field-average overlay, evidence popover open on a criterion |
| `docs/screenshots/progress-stream.png` | Live SSE progress stream mid-evaluation — clone → analysis → three agents, in order |
| `docs/screenshots/admin-dashboard.png` | Live-updating admin dashboard: stat cards, score histogram, tech-stack frequency, top-5 preview |
| `docs/screenshots/degraded-state.png` | A degraded evaluation — amber banner, abstained-agent badge, still-evidence-backed fallback score |
| `docs/screenshots/mentor-chat.png` | The mentor chatbot answering with a citation to a specific static-analysis finding |
| `docs/screenshots/rankings-compare.png` | Admin rankings table with per-criterion `Verdict` columns and side-by-side comparison |

## Features

- **Weighted, evidence-backed scoring.** Every criterion score — AI-derived or fallback — carries a non-empty evidence array. A score with no evidence is treated as a bug, not shipped.
- **Three specialized evaluation agents**, run strictly sequentially against a single local LLM (`repo_understanding`, `code_quality`, `innovation`), plus a fourth pure-SQL comparative agent with no LLM involved at all.
- **Live progress streaming** over Server-Sent Events — clone, static analysis, and each agent's completion, with reconnect-safe replay so a page refresh mid-evaluation never loses the timeline.
- **Graceful degradation.** Agent timeout, lock contention, or a malformed response never crashes the pipeline — the affected criterion falls back to a deterministic, still-evidence-backed formula and the evaluation completes as `degraded`.
- **Comparative standing.** Rank, percentile, and per-criterion comparison against the rest of the hackathon's evaluated pool, once enough submissions exist for it to be meaningful.
- **Admin console.** Live dashboard, per-criterion rankings table, side-by-side comparison, CSV export, and a gated finalization step that flips participant-visible rankings on.
- **RAG-grounded mentor chatbot.** Participants can ask follow-up questions about their own evaluation; retrieval is scoped to their own submission at the SQL level, never leaked across submissions.
- **One model at a time.** A Redis-backed queue manager serializes every call to the local LLM — no parallel inference, no OOM on consumer hardware.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11 · FastAPI (async) · SQLAlchemy 2.0 async + Alembic · Pydantic v2 |
| Async jobs | ARQ + Redis |
| AI orchestration | LangGraph (sequential graph, single linear path) |
| LLM runtime | Ollama, native on host · `qwen2.5-coder:7b` (inference) · `nomic-embed-text` (embeddings) |
| Database | PostgreSQL 16 via `pgvector/pgvector:pg16` |
| Cache / queue / pub-sub | Redis 7 |
| Frontend | Next.js 14 (App Router) · TypeScript · Tailwind CSS · shadcn/ui · Recharts · Zustand · SWR · `EventSource` (SSE) |
| Infra | Docker Compose — 5 services: `postgres`, `redis`, `backend`, `worker`, `frontend` |

See `RESEARCH.md` for the comparisons behind each of these choices, and `docs/decisions/` for the formal ADRs.

## Quick start

Full instructions, hardware requirements, and troubleshooting are in `SETUP.md`. The short version:

```bash
cp .env.example .env
# pull both models on the host — see SETUP.md for why Ollama runs natively, not in Docker
ollama pull qwen2.5-coder:7b
ollama pull nomic-embed-text

make up            # build + start postgres, redis, backend, worker, frontend
make migrate       # alembic upgrade head
make seed          # demo admin + participants + one active hackathon
```

Then open `http://localhost:3000`. Seeded accounts: `admin@evalon.dev` / `admin123` (organizer), `participant1@evalon.dev` / `test123` (participant).

To seed fully-evaluated fixture data (fake LLM output, clearly labelled, useful for a frontend-only demo without waiting on real inference):

```bash
make seed -- --with-evaluations
```

## Environment reference

See `.env.example` for the full annotated list. The load-bearing ones:

| Variable | Meaning |
|---|---|
| `COMPOSE_PROJECT_NAME` | Isolates this project's Docker volumes from any unrelated ones on the same machine |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` — Ollama runs on the host, not in a container |
| `EMBED_COEXIST` | `true` on ≥16GB hosts (keep both models loaded); `false` evicts the inference model before embedding |
| `LLM_PROVIDER` | `real` talks to Ollama; `fake` selects deterministic fixtures for tests — never demo on `fake` without saying so out loud |
| `DATABASE_URL` | `postgresql+asyncpg://...` against the `pgvector/pgvector:pg16` image, not plain `postgres:16-alpine` |
| `JWT_SECRET_KEY` | Change before any deployment beyond local demo |
| `DEBUG` | Guards `/api/v1/dev/*` routes; `false` in a real deployment |

## License

MIT.
