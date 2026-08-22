# Phase 9 — Scoring, report, comparative, rankings, stats

**Completed:** 2026-08-22 · **Clock:** H19 · **Tag:** `demo-safe-9` — **Tier 0 gate**

## What was built

`app/scoring/{aggregator,normalizer,report_generator}.py` (weighted aggregation with the deterministic fallback extracted/refined from Phase 8's interim module, percentile math, the full report-assembly schema), `app/agents/comparative.py` (real pure-SQL/arithmetic `ComparativeAgent`, no LLM), two new chained ARQ jobs (`recompute_rankings` → `update_hackathon_stats`), three new routers (`evaluations.py`, `rankings.py` + finalize, `dashboard.py` + `/compare` + `/admin/queue/status`), `scripts/seed.py --with-evaluations`, and 33 new tests.

## Architectural decisions made

`aggregate_evaluation` adds a real `confidence` field to every criterion score entry (real `AgentResult.confidence` for AI-derived scores, `1.0` for the deterministic fallback) — an additive field that doesn't change `final_score`'s documented weighted-sum formula, resolving the build plan's underspecified "confidence weighting" instruction without inventing an unstated multiplier. `comparative_node` runs after `generate_report_node`, matching the architecture doc's literal graph order — comparative data can't exist before the current evaluation's own score is computed. Rankings/dashboard/comparative pools all use `submissions.status == 'completed'` only, excluding `failed` (zero successful agents) from peer comparison even though it still carries a non-null fallback score — a product judgment call, not a mechanical consequence of any document.

## Deviations from plan and why

`POST /hackathons/{id}/finalize` recomputes ranks synchronously inline (duplicating the upsert logic, not the ranking algorithm itself) rather than depending on `recompute_rankings`' last async run having already happened — "almost certainly already ran" isn't a correctness guarantee for a one-time, audit-relevant admin action. `retry` restarts from `pending` (full re-clone), since `cleanup_node` already removed the clone directory by the time a submission reaches `failed` — nothing on disk to resume from.

## Known issues / technical debt introduced

`dashboard.py`'s `/compare` endpoint duplicates a small rankings-visibility check rather than importing it, matching this codebase's established per-router self-containment convention. The dashboard SSE stream wasn't re-walked with its own live `curl -N` dance this phase (verified structurally + via the jobs that publish to it) since it's the same transport Phase 5/6 already proved.

## Testing results

```
$ pytest -v   # full suite, against a clean rebuild from empty DB
121 passed  (88 pre-existing + 33 new test_scoring/)

$ make seed -- --with-evaluations
3x agent_started/agent_finished per submission (FakeLLMProvider), rankings_recomputed pool_size=3
(re-run twice more: idempotent, no duplicate evaluations)
```
**Tier 0 gate, all three conditions met live:** (1) full evidence-backed report with real comparative data; (2) a degraded evaluation has a non-null `final_score` and evidence on every criterion, proven at unit and full-pipeline level; (3) finalization gate — participant `GET /rankings` 403 pre-finalization, 200 post-finalization, a second finalize attempt rejected 400.

## What to build next

Phase 10 (design system + Verdict + shell) can now build against real data shapes end to end — every report/rankings/dashboard/compare endpoint is live and matches its documented schema. Seeded credentials: `admin@evalon.dev`/`admin123`, `participant1@evalon.dev`/`test123`. Remember to `docker cp` into both `backend` and `worker` if iterating that way, or rebuild both.
