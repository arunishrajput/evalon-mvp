# EVALON — Documentation Set

**Version:** 3.0
**Purpose:** ship a demo-proof, judge-winning build of Evalon with Claude Code inside a fixed timebox.

---

## How this set works now

There is **no session-prompt file.** You do not paste build instructions into Claude Code. The workflow is:

```
new Claude Code session  →  "start the next phase"  →  plan  →  approve  →  build  →  verify  →  /clear
```

Claude Code reads `/CLAUDE.md`, which tells it to find the first unfinished row in `/PROGRESS.md` and execute exactly that phase from `04-BUILD-PLAN.md`. It then writes its own progress back. Sixteen phases, one session each.

---

## The set

| File | What it's for | Who reads it |
|---|---|---|
| `/CLAUDE.md` | **Repo constitution + session-start protocol.** Root level. | Claude Code, every session |
| `/PROGRESS.md` | **The build ledger and resume pointer.** Root level. | Claude Code reads and writes it, every session |
| `00-START-HERE.md` | This file. Spec deltas and orientation. | You, once |
| `01-PRD.md` | Users, scope tiers, user stories, acceptance criteria, risks. | You + judges |
| `02-ARCHITECTURE.md` | System design, **full data model**, report schema, pipeline and resilience contracts. | You + Claude Code |
| `03-DESIGN-SYSTEM.md` | Tokens, type, components, state matrix, chart and print theming. **Binding.** | Claude Code, frontend phases |
| `04-BUILD-PLAN.md` | **The entire executable build plan.** 16 phases, self-contained. | Claude Code, every session |
| `05-OPERATOR-GUIDE.md` | How to run a session, when to intervene, what only you can do. | You |
| `06-DEMO-RUNBOOK.md` | Demo script, judge Q&A, failure drills, pitch. | You |
| `07-SPEC-ORIGINAL.md` | The original MVP-1.0 spec, verbatim. **Reference, not instructions** — see its header. | Claude Code, named sections only |

**Setup:** create the repo, put `CLAUDE.md` and `PROGRESS.md` at its root, put `00`–`07` in `docs/planning/`, commit. Then open a Claude Code session and say *"start the first phase."*

### Document precedence

```
04-BUILD-PLAN  >  02-ARCHITECTURE  >  03-DESIGN-SYSTEM  >  01-PRD  >  00-START-HERE  >  07-SPEC-ORIGINAL
```

The original spec is kept because its product philosophy, agent rubrics, pipeline logic, and never-do list are the best statements of intent in the whole set. But it also specifies seven Docker services, weasyprint, nginx, an ESLint subprocess, refresh-token rotation, and Vercel — all cut below. **Its header lists exactly which of its sections are superseded and by what.** Claude Code is instructed never to read it end to end, only the sections a phase names.

The one place this matters most: **the database schema.** `02-ARCHITECTURE.md` §5 is the reconciled version with three deliberate deltas applied. Build from there, never from `07-SPEC-ORIGINAL.md` §5.

---

## Read this before anything else: 14 corrections to the original spec

The original spec's resilience philosophy (P1–P7) is the best thing in it and is preserved entirely. These are the places where the spec as written would cost hours or break on demo day. **Every one of them is already baked into the build plan** — this list exists so you understand *why* the plan says what it says, and can answer for it in front of judges.

### Blocking — will break the build

**1. Ollama must NOT run in Docker on a Mac.**
Docker Desktop on macOS runs a Linux VM. Metal is not passed through. A 7B model inside that VM is CPU-only and roughly 5–15× slower — "1.5–3 min" evaluations become 15–30 min and the demo dies. **Run Ollama natively** (`brew install ollama` or the app), set `OLLAMA_HOST=0.0.0.0:11434`, and have containers reach it at `http://host.docker.internal:11434`. Keep the Docker service definition commented out for Linux/NVIDIA users. This single change is worth more than any other on this list.

**2. `postgres:16-alpine` does not contain pgvector.** Use `pgvector/pgvector:pg16`. That's 30 minutes you don't spend discovering it.

**3. `metadata` is reserved on SQLAlchemy declarative models.** `repo_embeddings.metadata` raises at import time. The attribute is `chunk_metadata`.

**4. `AgentResult.abstained` is both a bool field and a classmethod.** Pydantic v2 will not let a method shadow a field. The constructor is `AgentResult.abstain(...)`.

**5. `EventSource` cannot send an `Authorization` header.** Every SSE endpoint is auth-gated, so a browser client will 401. Accept a short-lived token as a query param (`?token=`) on SSE routes only, validated with the same JWT logic. This is decided in Phase 4, not at hour 22.

**6. SSE events are emitted by the ARQ worker but consumed by the API process.** Different containers. The worker publishes to Redis pub/sub *and* appends to a capped Redis list; the API endpoint replays the list, then subscribes. This is why the event bus is its own phase (Phase 5), built before any producer exists — SSE built alongside its consumers gets built three times.

### Scope — will eat the clock

**7. `vercel/next.js` as a demo repo is a trap.** ~1GB, 100k+ files; it blows the 50MB / 5000-file / 120s limits. Demo repos must be 2–15MB and always shallow-cloned (`depth=1`, `single_branch`).

**8. Cut weasyprint.** Cairo/Pango system deps in a slim Python image cost 30+ minutes of Dockerfile fighting for a feature judges look at for four seconds. Ship the print stylesheet only — it produces a real PDF via the browser's print dialog and looks better.

**9. Cut ESLint-via-subprocess.** It needs Node in the backend image and a config-resolution dance. Replaced with a language-agnostic heuristic analyzer (file/function length, nesting depth, comment ratio, TODO density) that runs on every language including Python. Be honest about it in `ARCHITECTURE.md` — *"heuristic for non-Python, radon for Python"* is a defensible engineering answer.

**10. Semgrep needs a network fetch for registry rulesets on first run.** Hackathon wifi will betray you. Vendor a small local rules directory, wrap it in a 60s timeout, make failure non-fatal.

**11. Cut nginx, Vercel, and refresh-token rotation from the MVP.** Next.js talks to FastAPI directly; one long-lived access token is fine for a 30-hour demo. All three go in `FUTURE_SCOPE.md`, which is where judges expect to see them anyway.

### Architecture — makes the system better

**12. Relax the "unload before embedding" dance.** `nomic-embed-text` is 274MB. On ≥16GB there's no reason to evict a 4.5GB model to make room for it — you just pay a 30–60s reload on the next evaluation. Keep the lock strictly for *inference serialization*, and let the embedding model coexist behind `EMBED_COEXIST=true` (default on ≥16GB, off below). Same safety property, far less churn.

**13. Build `FakeLLMProvider` in the same phase as `LLMProvider`.** A deterministic provider returning canned, schema-valid agent JSON means the frontend is unblocked from Phase 10, tests run in milliseconds, and you have a labelled offline fallback. **It is a test double, not a demo prop** — if it's ever on screen for judges, say out loud that the model host is down and you're on fixtures. Faking a live evaluation is disqualification territory; demoing offline *and saying so* is engineering maturity.

**14. Make ARQ retries idempotent.** `retry_jobs=True, max_tries=3` on a pipeline that writes partial results will double-write agent results and corrupt rankings. Every job entry point is guarded on current status.

---

## Two things that decide whether you win

**The thesis has to be legible in 10 seconds.** Evalon's claim is *every score traces to evidence*. That's why the design system makes a score physically inseparable from its top-2 findings (`03-DESIGN-SYSTEM.md` §4, "The Verdict"). Judges who understand the thesis instantly will forgive a missing feature. Judges who see a generic dark AI dashboard will not.

**Resilience is the demo, not the safety net.** Most teams demo the happy path and pray. You have a system that is *designed* to degrade. In Act 3 you kill the model host on purpose and the evaluation completes anyway, in amber, with an honest explanation. That's the moment they remember — and it only works if you rehearse it. See `06-DEMO-RUNBOOK.md`.

---

## Non-negotiables

- **P1** AI explains, deterministic tools measure.
- **P2** Every score traces to observed evidence.
- **P3** Agent failure never crashes the pipeline; partial > nothing.
- **P4** Submitted code is never executed. Text files only.
- **P5** Every AI decision is inspectable.
- **P6** Build for the demo, architect for production.
- **P7** One model at a time, always.
- The full "Never do" list in `/CLAUDE.md` §10.
