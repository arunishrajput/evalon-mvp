# Phase 15 — Documentation, ADRs, rehearsal, freeze

**Completed:** 2026-08-23 · **Clock:** H30 · **Tag:** `v1.0-demo`

## What was built

The full documentation suite this phase's scope names: a thesis-first `README.md` (features, tech stack, quick start, env reference); `SETUP.md` (hardware tiers, the native-Ollama-vs-Docker rationale, model pull, first-run timing, a real troubleshooting section built from actual failure modes hit across Phases 1–14); `ARCHITECTURE.md` (four Mermaid diagrams — system overview, evaluation sequence, ER diagram, model-queue state machine — plus the verbatim fallback-scoring formula, a full data-flow narrative, and the as-built directory tree); `RESEARCH.md` (seven honest technology comparisons, each with a stated conclusion including what would change at scale); six ADRs under `docs/decisions/` (001 FastAPI, 002 Postgres+pgvector, 003 LangGraph — written with an explicitly self-critical retrospective on unused framework value, 004 ARQ, 005 static-analysis-grounded scoring, 006 the model queue — written with real, load-bearing negative consequences per the build plan's own instruction); an extended `FUTURE_SCOPE.md` (marked Phase 9/13's already-resolved placeholders as resolved, added Phase 12–14 debt not yet logged, and added the forward-looking roadmap: security agent, UI/UX agent, multi-tenant SaaS, Kubernetes, external-platform API, billing); an expanded `DEBUGGING_GUIDE.md` (real log-line examples, ARQ job inspection, single-agent isolation testing, a step-by-step "add a new evaluator agent" guide, OOM diagnosis, and a database-debugging query set); `CHANGELOG.md` (one entry per demo-safe tag); and 15 phase reports under `docs/reports/` (`PHASE-0` through `PHASE-14`, generated from `PROGRESS.md` §7's phase-report log).

## Architectural decisions made

None — this is a documentation-only phase; no application code changed.

## Deviations from plan and why

Phase 14's `§7 — Phase reports` block in `PROGRESS.md` was discovered missing (the phase was tagged `demo-safe-14` and closed `DONE`, but its narrative block was never written — likely a clean-handoff gap at the end of that session). Reconstructed `docs/reports/PHASE-14-REPORT.md` from Phase 14's real, contemporaneous entries already present in `PROGRESS.md` §4 (Verified working), §5 (Known broken/deferred), and §6 (Decisions log) — all filled in at build time — rather than inventing new claims. Flagged explicitly in that report's own header.

For the rehearsal's degradation drill, `06-DEMO-RUNBOOK.md`'s literal Act 3 (`pkill ollama` on the host) was not repeated three times against the operator's real, native Ollama installation. Checked with the operator first; they chose to simulate the degraded state instead, via the same real-report-JSONB-patch technique Phase 12 already established and documented, rather than repeatedly disrupting a host process outside the repo's own containers. A literal Redis-lock-hold alternative was evaluated and found impractical: `model_lock_timeout_seconds` defaults to 300s, so a real lock-contention timeout would blow the entire 4-minute rehearsal budget by itself — this is itself a useful confirmation that the real demo's mechanism (kill the process outright, which fails fast via connection refusal, not lock contention) is the only mechanism that actually works live.

## Known issues / technical debt introduced

None new. This phase's own act was to consolidate and document existing debt (see `FUTURE_SCOPE.md`), not introduce any.

## Testing results

```
$ docker compose exec backend pytest -v
142 passed, 2 warnings in 9.18s   (unchanged from Phase 14 — no app code touched this phase)
```

**Fresh-clone verification** (`git clone` of the local repo's committed history into an isolated directory, isolated Docker project name and remapped host ports so the running dev stack was never disturbed):
```
$ docker compose up -d --build   # all 5 containers healthy/up
$ curl -s localhost:8001/api/v1/health | jq
{"status":"ok","postgres":true,"redis":true,"ollama":true,"version":"0.1.0"}
$ docker compose exec backend alembic upgrade head
Running upgrade  -> 0001, initial schema
Running upgrade 0001 -> 0002, hnsw index on repo_embeddings
$ docker compose exec backend python -m scripts.seed
Seed complete. (4 users, 1 hackathon, 3 criteria)
```
Clean from empty, both directions of the gate's literal command. Throwaway stack (containers, volumes, and images) fully torn down afterward — no state left behind.

**Three timed rehearsal runs**, each a real submission against real Ollama for Act 1, plus a real-evaluation-then-patched degradation drill for Act 3 — see `PROGRESS.md` §8 for the full table. All three comfortably under the 4-minute target: combined real-pipeline time per run ranged 58–73s against a 90s+45s=135s Act1+Act3 budget. Run 3's drill (all three agents simultaneously abstained) confirmed the I3 invariant directly against a live report: `final_score` remained non-null (72.8) and every criterion retained 2 real evidence items even under total agent failure. No product bug surfaced across any of the three runs. Full cleanup after every run restored the exact seeded baseline (`users=4, hackathons=1, submissions=3, criteria=3, hackathon_participants=3`).

## What to build next

Nothing — this is the last phase. **Code freeze is now in effect**: nothing merges past this tag except a fix for a bug found during a live rehearsal or the real demo itself. If the project continues past the demo, `FUTURE_SCOPE.md`'s roadmap section is the starting point, ordered roughly by value: real semgrep wiring (a config + one dependency change, already scaffolded), then the security agent it would feed, then whichever of multi-tenancy/Kubernetes/external-platform-API matches the next actual deployment target — not built speculatively ahead of a real need, per this project's own P6 ("build for demo, architect for production").
