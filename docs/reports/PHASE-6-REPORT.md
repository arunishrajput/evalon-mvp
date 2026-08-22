# Phase 6 — Submissions + ingestion + file processing

**Completed:** 2026-08-22 · **Clock:** H12.5 · **Tag:** `demo-safe-6`

## What was built

`app/api/v1/submissions.py` — `POST/GET/DELETE /submissions`, four synchronous Stage-0 checks before queueing anything. `app/pipeline/ingestion.py` — GitHub URL parsing/existence check, shallow clone off the event loop via `asyncio.to_thread`, and `walk_and_enforce_caps` (path-contained, symlinks/excluded-dirs skipped, binaries >1MB skipped, 50MB/5000-file caps enforced mid-walk). `app/pipeline/file_processor.py` — language breakdown, project-type detection, dependency extraction, tech-stack display names, and a 0–100 six-category README scorer. `app/jobs/tasks.py` — the real `ingest_repository` ARQ job, publishing 7 progress events. `backend/tests/test_pipeline/` (31 tests).

## Architectural decisions made

`POST /submissions` validation order puts the network-bound GitHub existence check last — an unauthenticated API call (rate-limited 60/hr) shouldn't spend budget on a request already doomed by a free, local check. `ingest_repository` is one ARQ job covering both clone and file-processing, ending at `status=analyzing` — matches the architecture doc's own grouping of both stages under that status.

## Deviations from plan and why

Vetted a demo repo myself (`psf/requests`, 7.8MB, 128 files, ~2.2s shallow clone) since the operator's vetted-repos table was still empty and the gate requires submitting one. Removed the dev-only `demo_progress_job`/`enqueue_demo_progress`/`POST /dev/trigger` entirely, replacing them with the real job, per Phase 5's own stated plan. Touched `worker.py`/`queue.py`/`dev.py`/`config.py`/`exceptions.py`/`schemas/submission.py`/`main.py` beyond the literal scope line — all necessarily required by the phase's own build instructions.

## Known issues / technical debt introduced

SSE ownership-gating on `/submissions/{id}/status` remains open (flagged Phase 5, not this phase's scope) — low-severity since only stage names/messages/tech-stack ever flow over it. Dependency extraction is root-manifest-only with a small curated display-name map — acceptable heuristic depth for the timebox.

## Testing results

```
$ pytest tests/test_pipeline/ -v
31 passed
$ pytest -v   # full suite, Phase 3-6
55 passed
```
A real submission of `psf/requests` returned `201` in 613ms with GitHub metadata populated. The SSE stream showed 7 monotonically increasing progress events (≥6 required) with correct stage names. Reconnecting replayed the identical 7 events with zero duplicates. The clone persisted on disk and was removed on `DELETE`. Both exact-wording rejection messages and the duplicate-submission 409 verified live.

## What to build next

Phase 7 (static analysis + RepoContext) continues from `status=analyzing` — no new status, just runs analyzers and eventually transitions to `evaluating` once Phase 8's agents exist. The clone directory is still on disk at the end of `ingest_repository` — Phase 7 reads directly from it without re-cloning.
