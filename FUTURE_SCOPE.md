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

- **`backend/app/jobs/tasks.py` — `demo_progress_job`** — Phase 5 (event bus + SSE + ARQ) built the transport before any real producer exists, per the build plan's own reasoning ("SSE built alongside its first consumer gets built three times"). This job publishes three canned `progress` events on a caller-supplied channel to prove worker → Redis → API → browser end to end, triggered only via the dev-only `POST /api/v1/dev/trigger/{channel}`. It replaces the earlier `_noop` placeholder (resolved this phase) and will itself be replaced by the real pipeline jobs (`ingest_repository`, `run_evaluation_pipeline`, ...) in Phase 6+.
