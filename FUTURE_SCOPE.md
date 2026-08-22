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

*(none currently — `demo_progress_job`, the last placeholder, was replaced by the real `ingest_repository` job in Phase 6.)*

## Known gaps (not placeholders, but worth tracking)

- **`GET /submissions/{id}/status` SSE stream has no ownership check** — any authenticated user who knows a submission's ID can watch its progress channel (stage names, tech stack, error messages — never code or evidence). Flagged in Phase 5, deferred again in Phase 6 since `stream.py` isn't in either phase's scope. Worth closing before a real multi-tenant deployment; low-severity for the demo since no code/evaluation content ever flows over this channel.
