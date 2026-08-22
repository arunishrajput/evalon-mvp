# Phase 11 — Submit flow + progress stream

**Completed:** 2026-08-22 · **Clock:** H22.5 · **Tag:** `demo-safe-11`

## What was built

`hooks/useEvaluationStream.ts` (manual-reconnect `EventSource`: backoff 1s→10s cap, dedupe by the bus's monotonic `seq`, self-terminates on a terminal or non-recoverable event), `components/evaluation/ProgressStream.tsx` (6 numbered stage rows, amber `model_waiting` treatment, collapse-behind-caret on completion), `/participant/hackathons`, `/participant/submit/[hackathonId]` (client-side URL validation, debounced GitHub preview, transparent join, immediate redirect on submit), `/participant/evaluation/[submissionId]` (minimal `ProgressStream`-only route for Phase 12 to fill in).

## Architectural decisions made

`ProgressStream`'s 6 rows are driven by the real, narrower event contract the backend actually emits (verified by grepping the whole backend for every literal stage string) rather than the architecture doc's full theoretical stage-key list — several of those keys are never published by shipped code. No new backend endpoint for join/submission status — handled entirely client-side (transparent join, post-hoc `already_submitted` error), since this phase is frontend-only scope.

## Deviations from plan and why

`useEvaluationStream` treats the backend's own `event: error` frames as terminal on the client (closes the connection itself) when `recoverable === false`, rather than waiting for a `failed` event — the backend's mid-pipeline failure path sends `error` and just returns, with no follow-up terminal event, so without client-side self-termination a clone/analysis failure would leave the connection open indefinitely. Verified against an ephemeral, API-created test hackathon rather than the one seeded hackathon, which is `finalized` (terminal, no path back to `active`).

## Known issues / technical debt introduced

No participant-facing "am I joined / have I already submitted" read endpoint (workaround above). Discovered, did not fix, a pre-existing Phase-4-era bug: `DELETE /hackathons/{id}` 500s if the hackathon has any criteria (missing delete cascade) — out of this phase's scope, logged for a Phase 4/13 owner.

## Testing results

```
$ npx tsc --noEmit && npm run build   # clean, all 8 routes
```
Full real-browser walk: two fresh participants submitted `psf/requests` end to end against an ephemeral active test hackathon — `ProgressStream` advanced through all 6 rows live with correct elapsed times, auto-collapsed to `EVALUATED IN 52S/31S · 6 STAGES · 0 DEGRADED`. Refresh-mid-run replayed the buffered timeline with zero duplicates. A real `docker compose restart backend` mid-run forced a genuine connection drop — the UI recovered to correct state with zero duplicate rows and the run completed normally. Zero console errors across both runs, the reload, and the reconnect.

## What to build next

Phase 12 (evaluation page) builds the real report on top of this phase's `ProgressStream`-only placeholder route. `GET /evaluations/{submission_id}` is the endpoint to fetch the full report once `stream.terminal` fires — no need to keep polling after that. The `DELETE /hackathons/{id}` cascade bug will resurface for anyone testing hackathon deletion with criteria attached — it's logged, don't re-diagnose it.
