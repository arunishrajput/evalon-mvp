# Future Scope

Deferred features and cut components, with reasons. Per `CLAUDE.md` §10 rule 7, every `TODO(evalon):` in the codebase needs a matching entry here in the same commit.

## Cut from the original MVP spec (see `docs/planning/00-START-HERE.md`)

- **nginx** — not needed for a 30-hour demo; Next.js talks to FastAPI directly.
- **Vercel deployment** — local Docker Compose demo only.
- **Refresh-token rotation** — one long-lived 24h access token is sufficient for the demo window.
- **weasyprint PDF export** — the browser print stylesheet produces a real PDF via the print dialog instead.
- **ESLint-via-subprocess** — replaced with a language-agnostic heuristic analyzer (file/function length, nesting depth, comment ratio, TODO density).
- **Private repository support** — public GitHub repos only for MVP.
- **CI pipeline** — not built for the demo timebox.

## Placeholder logic (`TODO(evalon):` in code)

- **`backend/app/jobs/worker.py` — `_noop` task** — ARQ's `WorkerSettings` needs at least one registered function to start cleanly under `python -m arq`. A no-op placeholder keeps the `worker` container up (not crash-looping) from Phase 1 onward, until Phase 5 (event bus + SSE + ARQ) registers the real ingestion/analysis/evaluation task functions and this placeholder is deleted.
