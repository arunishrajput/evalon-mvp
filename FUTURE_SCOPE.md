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

- **`backend/app/pipeline/analyzers/semgrep_runner.py`** — `analyze_semgrep` never invokes a real semgrep binary. It's gated by `settings.enable_semgrep` (default `False`); when disabled it returns a clean "disabled" report, and even if enabled it returns a labelled "not configured" report rather than raising. Real semgrep — the pip package, a vendored rule pack under `backend/rules/`, and a subprocess call with a hard 60s timeout — is cut per the build plan's cut ladder item 5 (added Phase 7). Enabling it later is a config + one dependency change, not a rewrite; see `backend/rules/README.md` for the exact steps.
- **`backend/app/orchestration/nodes.py`** — `EvaluationPipeline.comparative_node` is a no-op stub (added Phase 8). Real cross-submission analytics (pool average/median, percentile, shared vs. unique tech stacks, per-criterion comparison) need Phase 9's `app/agents/comparative.py`, which queries every other completed evaluation in the same hackathon — data this node has no access to on its own. `evaluations.report["comparative"]` is `null` until then.
- **`backend/app/orchestration/fallback_scoring.py`** — `static_fallback_score`'s `modularity_score` component uses `avg_file_length` alone (added Phase 8), not the full "avg file length, dir depth, file count balance" formula `02-ARCHITECTURE.md` §4 describes — no Phase 7 analyzer tracks directory depth or file-count balance. This whole module is itself a Phase-8-early implementation of what `04-BUILD-PLAN.md` assigns to Phase 9's `app/scoring/aggregator.py`; it exists this early only because an abstained agent's criterion score would otherwise violate I3 ("a score without evidence is a bug"). Phase 9 should extract/refine it, not duplicate it.
- **`backend/app/orchestration/nodes.py`** — `generate_report_node` builds a minimal report dict (`final_score`, `scores_by_criterion`, `agents`, `comparative`, `generated_at`), not the full schema `02-ARCHITECTURE.md` §5.3 specifies. Phase 9's `app/scoring/report_generator.py` owns the complete shape the frontend is built against.

## Known gaps (not placeholders, but worth tracking)

- **`GET /submissions/{id}/status` SSE stream has no ownership check** — any authenticated user who knows a submission's ID can watch its progress channel (stage names, tech stack, error messages — never code or evidence). Flagged in Phase 5, deferred again in Phase 6 since `stream.py` isn't in either phase's scope. Worth closing before a real multi-tenant deployment; low-severity for the demo since no code/evaluation content ever flows over this channel.
- **`frontend/src/components/layout/AdminRail.tsx`** (added Phase 10) links to `/admin/hackathons`, `/admin/submissions`, `/admin/rankings` — none exist until Phase 13 builds the admin dashboard. The rail's visual shape (200px, label links, signal left-border on active item) is what Phase 10 owns; it's rendered standalone in `/dev/kitchen-sink` and not yet mounted in `AppShell`, so nothing in the current app actually navigates to a dead link.
- **`/dev/kitchen-sink`** (added Phase 10) can't demo every row of the design system's §6 degradation matrix yet — the rows owned by `ProgressStream` (evaluation queued/cloning/analysing/model loading/model busy) and the mentor composer (chat queued) have no component to render until Phases 11 and 14. The page says so inline rather than faking them with lookalike markup.
