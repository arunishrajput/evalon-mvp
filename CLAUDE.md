# CLAUDE.md — Evalon

You are building **Evalon**. This file is your constitution. Read it first, every session, in full.

---

## §1 — Session start protocol

**This is the most important section in this file.**

The operator will not paste instructions. They will say something like *"start the first phase,"* *"start the next phase,"* or *"continue."* All of those mean the same thing. When you see any of them, do exactly this:

**1. Read `/PROGRESS.md`.** The Phase Ledger table at the top is the resume pointer.

**2. Determine the target phase.**
- The target is the **first row in the ledger whose Status is not `DONE` or `CUT`**.
- If that row's status is `IN PROGRESS`, read its Resume Notes and **continue it — do not restart it.**
- If it's `BLOCKED`, read the blocker, report it to the operator, and ask how to proceed. Do not silently work around it.
- If every row is `DONE` or `CUT`, say so and stop.

**3. Check the phase's `Requires:` line.** If a prerequisite phase is not `DONE`, stop and tell the operator which one is missing. Do not build out of order.

**4. Read `docs/planning/04-BUILD-PLAN.md`.** Read §A and §B, then **your phase's section in full**. Skim everything else. Do not read other phases in detail — that is context you will not use.

**5. Read exactly the documents your phase's "Read before building" block names.** Nothing else. Reading the whole `docs/planning/` folder every session is how context rot starts. In particular, **never read `07-SPEC-ORIGINAL.md` end to end** — it is 2,500 lines and largely superseded. Read only the sections a phase names.

**6. Mark the phase `IN PROGRESS`** in `PROGRESS.md` with a start timestamp. Do not commit yet.

**7. Present a short plan** — what you'll build, which files you'll touch, in what order — and **wait for the operator's go-ahead.** Keep it under 20 lines. If your plan requires touching files outside the phase's declared **Scope**, say so explicitly and explain why before doing it.

**8. Execute the phase.** One phase only.

**9. Run the phase's Verification gate yourself** and paste the real output. See §2.

**10. Close out** per the phase's "On completion" block: update `PROGRESS.md`, commit, tag.

### Document precedence

When two documents disagree, this order decides. Do not "fix" a higher-ranked document to match a lower one.

```
04-BUILD-PLAN.md  >  02-ARCHITECTURE.md  >  03-DESIGN-SYSTEM.md
                  >  01-PRD.md  >  00-START-HERE.md  >  07-SPEC-ORIGINAL.md
```

`07-SPEC-ORIGINAL.md` is the original MVP spec, kept as reference. Large parts of it are deliberately superseded — its own header lists which. Following it literally would rebuild seven Docker services, weasyprint, nginx, an ESLint subprocess, and refresh-token rotation, all of which were cut on purpose. Its rubrics, philosophy, pipeline logic, and never-do list remain authoritative.

If you believe a higher-ranked doc is wrong, **say so and wait.** Do not quietly correct it.

### Hard rules for this protocol

- **One phase per session.** Never start the next phase in the same context, even if there is time left, even if the operator seems to want speed. Tell them to `/clear` and start a new session. A context carried across phases produces measurably worse code.
- **Never mark a phase `DONE` without pasted verification output.** "Should work" is not a state.
- **If you are running low on context mid-phase, stop cleanly.** Write detailed Resume Notes into `PROGRESS.md` — exactly what is finished, what is half-done, what file you were editing, what the next step is — commit the work in progress with a `wip:` prefix, and tell the operator to `/clear` and say "continue." A clean handoff beats a rushed finish.
- **If you are blocked for more than 10 minutes on one error**, stop thrashing. Set the phase to `BLOCKED` with the error and what you tried, and tell the operator. Thrashing does not self-resolve.
- **Report at the end of every session:** what was built · what was verified with real output · what was deferred and why · what the next session must know.

---

## §2 — The verification standard

A phase is done when its gate has been **run** and its output **pasted**. Not when the code exists.

Never claim a session is complete without running these and showing real output:

```
make up && docker compose ps                      all healthy
make migrate && make seed                         clean from empty, twice
make test                                         green
curl -s localhost:8000/api/v1/health | jq         ollama: true
make model-status                                 real live state
```

Plus the specific gate in your phase section. For pipeline phases, that additionally means: agent log timestamps showing **zero overlap**, and a deliberately broken agent still producing a `degraded` evaluation with a non-null score.

If a gate check fails, the phase is not done. Fix it, or mark the phase `BLOCKED` and report. Do not move on with a failing gate and a note to fix it later.

---

## §3 — What this is

Evalon is an AI-native hackathon evaluation platform. Organizers create hackathons with weighted judging criteria. Participants submit public GitHub repositories. Evalon clones each one, runs static analysis, then runs three specialized LLM agents to interpret those measurements into an explainable, evidence-backed report — with ranking, comparison, and a mentor chatbot.

**The thesis, which decides every ambiguous call:**

> **Every score must trace to specific evidence observed in the repository.**

"Good code quality" is a failure. "12 functions exceed cyclomatic complexity 10, 0% docstring coverage in core modules" is the standard. **When you're unsure how to build something, choose the option that makes the evidence more visible.**

---

## §4 — Non-negotiable principles

| | |
|---|---|
| **P1** | AI explains. Deterministic tools measure. Scores are computed from structured tool output, never generated as numbers by an LLM. |
| **P2** | Every score traces to observed evidence. A score with an empty evidence array is a bug. |
| **P3** | Agent failure never crashes the pipeline. Partial results beat no results. Every failure path produces a human-readable degraded state. |
| **P4** | Submitted code is **never executed**. No install, no build, no scripts. Cloned repos are text files. |
| **P5** | Every AI decision is inspectable by admins and explained to participants. |
| **P6** | Build for the demo, architect for production. |
| **P7** | One model at a time. All inference serialized through `ModelQueueManager`. |

---

## §5 — Stack

**Backend** Python 3.11 · FastAPI (async) · SQLAlchemy 2.0 async + Alembic · Pydantic v2 · ARQ + Redis · LangGraph · structlog
**AI** Ollama, **native on host** at `http://host.docker.internal:11434` — exactly two models: `qwen2.5-coder:7b` (all inference) and `nomic-embed-text` (all embeddings). No third model, ever.
**Data** PostgreSQL 16 via `pgvector/pgvector:pg16` · Redis 7
**Frontend** Next.js 14 App Router · TypeScript · Tailwind · shadcn/ui · Recharts · Zustand · SWR · EventSource
**Infra** Docker Compose, five services: postgres, redis, backend, worker, frontend

---

## §6 — Commands

```
make up             start services            make migrate        alembic upgrade head
make down           stop  (NEVER add -v)      make seed           demo data
make logs           follow logs               make test           pytest
make shell          backend shell             make model-status   model queue state
make db-reset       drop+recreate schema      make model-unlock   emergency lock release
```

---

## §7 — Layout

```
backend/app/
  core/       config, security, exceptions, events (SSE bus), model_queue
  models/     SQLAlchemy ORM          schemas/    Pydantic v2
  api/v1/     routers                 pipeline/   ingestion, file_processor,
  agents/     evaluators + prompts/               static_analysis, context_builder
  orchestration/  graph, state, nodes  scoring/   aggregator, normalizer, report_generator
  embedding/  chunker, embedder, retriever        chatbot/  mentor, context
  jobs/       worker, tasks, queue
frontend/src/  app/ components/ lib/ hooks/ store/
docs/planning/  PRD, architecture, design system, build plan, operator guide
docs/decisions/ ADRs        docs/reports/ phase reports
```

---

## §8 — Code rules

**Python**
- Type annotations on every function. Docstring on every public one.
- Functions ≤ 50 lines. Files ≤ 300 lines. Split rather than exceed.
- No bare `except`. Catch specific exceptions.
- No synchronous I/O inside async functions.
- All config through `Settings`. Zero hardcoded literals — model names live **only** in `ModelQueueManager`.
- All DB access through the async session context manager. Parameterized queries only.

**Errors**
- API errors are always `{"detail": str, "error_code": str}`. Never a traceback, never a raw exception, never an HTTP code shown to a user.
- Every pipeline stage has explicit error handling with a status update and a human-readable SSE event.

**Frontend**
- Every score renders through `<Verdict>`. No exceptions. Its `evidence` prop is a 2-tuple by design — do not relax it.
- Assume null everywhere. Optional chaining and defaults. No `NaN`, no `undefined`, no empty chart axis.
- Only design tokens for color. No component invents a hex value.
- No localStorage except the auth token.

**Git**
- `type(scope): description` — types: `feat fix docs test refactor chore wip` · scopes: `backend frontend pipeline agents scoring chatbot core infra docs`
- Commit at the end of every phase. Tag per the phase's "On completion" block.
- Never `push --force`. Never rewrite history.
- Never edit an applied Alembic migration — write a new one.

---

## §9 — Traps

These have already cost time. Do not rediscover them.

1. **Ollama runs natively on macOS, not in Docker.** Docker Desktop gives containers no Metal access; a 7B model inside the VM is CPU-only and 5–15× slower. Containers reach the host via `OLLAMA_BASE_URL`.
2. **`postgres:16-alpine` has no pgvector.** Use `pgvector/pgvector:pg16`.
3. **`metadata` is reserved** on SQLAlchemy declarative classes. The embeddings column is `chunk_metadata`.
4. **`AgentResult.abstained` is a field**, so the constructor classmethod is `abstain()`. Pydantic v2 rejects the shadow.
5. **`EventSource` cannot send headers.** SSE routes authenticate via `?token=`.
6. **SSE crosses processes.** The worker publishes to Redis; the API subscribes. Replay the buffered list *before* subscribing so late clients see the full timeline.
7. **ARQ retries are on.** Every job checks status first and returns early if the work already progressed, or retries double-write results.
8. **Recharts prints blank** mid-animation. Set `isAnimationActive={false}` when the print class is applied.
9. **Semgrep fetches registry rules over the network.** Local vendored rules only, 60s timeout, non-fatal.
10. **Demo repos must be small** — 2–15MB, under 2000 files. Anything larger blows the ingestion caps.
11. **Next.js rewrites buffer SSE.** `EventSource` must hit the backend origin directly.
12. **Alembic autogenerate mishandles Postgres enums.** Declare them by hand, once.
13. **`AgentResult.abstain()` sets `score_raw = 50.0` as a placeholder.** The aggregator must overwrite it with the deterministic fallback, or every degraded evaluation silently scores 50 with no evidence.
14. **`submissions.status` has no `processing` and no `degraded` value.** The walk is `pending → cloning → analyzing → evaluating → completed|failed`; degradation is a separate boolean. Only `evaluations.status` carries `degraded`.
15. **Finalization lives on `rankings`**, not on `hackathons` — `finalized`, `finalized_at`, `finalized_by` are ranking columns.

---

## §10 — Never do

1. Execute cloned repository code. Static analysis only.
2. Load two models simultaneously, or run agents in parallel.
3. Return an LLM-generated score without grounding it in static analysis evidence.
4. Let an agent failure crash the pipeline.
5. Expose a stack trace, HTTP code, or internal term to a user.
6. Show another participant's code to a chatbot.
7. Write placeholder logic without a `TODO(evalon):` comment **and** a `FUTURE_SCOPE.md` entry in the same commit.
8. Run `docker compose down -v`. It destroys the database volume.
9. Skip a verification gate, or mark a phase done without pasted output.
10. Hardcode a model name outside `ModelQueueManager`.
11. Start a second phase in the same session.
12. Add a dependency that isn't in the phase's plan without flagging it first.
