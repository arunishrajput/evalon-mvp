# Phase 13 — Admin dashboard, rankings, comparison

**Completed:** 2026-08-22 · **Clock:** H26.5 · **Tag:** `demo-safe-13`

## What was built

The full admin console — `AdminShell`, `/admin/hackathons` (index), `/admin/hackathons/[id]` (guarded status transitions, submissions table), `.../dashboard` (`LiveDashboard`: 5 `StatCard`s with a real "since last update" delta, score histogram, tech-stack bars, top-5 preview, an expanded `ModelQueueIndicator`), `.../rankings` (per-criterion compact `Verdict` columns, checkbox-driven compare, CSV export), `.../compare` (sticky-header side-by-side comparison with difference highlighting), and `/participant/leaderboard/[hackathonId]` (finalization-gated, current-user row signal-washed). Backend was untouched — every endpoint this phase needed already existed from Phases 3, 4, and 9.

## Architectural decisions made

`LeaderboardRow` renders a real evidence-backed `Verdict` only when the viewer is actually authorized to see that submission's evidence (their own row, or an admin/owner viewing the admin table directly) — every other row renders a bare, never-fabricated tabular score. Discovered by first building the "always-Verdict" way and hitting real 403s in the browser, which would have silently rendered a fake `0.0` score if not caught.

## Deviations from plan and why

`/admin/dashboard` built as the per-hackathon `/admin/hackathons/[id]/dashboard` instead, since the backend's dashboard endpoint is inherently per-hackathon and an admin can own more than one. Added the admin hackathon index and `AdminShell` beyond the phase's literal scope glob — the minimum connective tissue to navigate into a specific hackathon and to mount the admin rail without squeezing the top bar.

## Known issues / technical debt introduced

The admin dashboard's `ModelQueueIndicator` can only show `idle`/`in_use`/`unreachable`, never `loading`/`queued` — the backend's status payload has no field to distinguish those. The pre-existing `DELETE /hackathons/{id}` cascade bug (Phase 11) is still unfixed, hit again this phase's cleanup.

## Testing results

```
$ npx tsc --noEmit && npm run build   # clean, 9 new/changed routes
```
Live end to end with an ephemeral admin-owned test hackathon, 4 real submissions from 4 ephemeral participants: the dashboard's stat cards/histogram/tech-stack/top-5/model-queue widget all updated in place — zero reload, zero layout flash — while a 4th submission was driven to completion via an independent `curl` client. Finalizing on the admin tab flipped a second, already-open participant tab's leaderboard to visible on next fetch. CSV export verified by intercepting the real `Blob`. Two real bugs caught and fixed live: a delta-since-last-update ref read before its own update effect (fixed by keying the diff off the `stats` object reference), and `AdminRail` cramping mobile content at 390px (fixed with a `hidden sm:block` wrapper).

## What to build next

Phase 14 (mentor chatbot, cuttable) is next — re-check the build plan's cut ladder with the operator first. Two bugs worth remembering if extending the dashboard further: a "delta" computation must be driven by an effect keyed on object reference, never computed inline at render time from a ref; a shared-origin `localStorage` auth-token swap across two tabs only affects a tab's in-memory session on its next full page load.
