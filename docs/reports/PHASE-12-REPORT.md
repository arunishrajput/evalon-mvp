# Phase 12 — Evaluation page

**Completed:** 2026-08-22 · **Clock:** H24.5 · **Tag:** `demo-safe-12` — **Tier 1 reached**

## What was built

The real report on `/participant/evaluation/[submissionId]`: hero `Verdict` (overall score + top-2 strengths as evidence), `ScoreRadarChart.tsx` (two overlays — this submission vs. field average — with `foreignObject`-embedded clickable axis labels, mobile-responsive, print-safe), `CompareCard.tsx` (rank/percentile/delta/tech-stack diff, or a neutral empty state below 3 evaluated submissions), `AgentResultCard.tsx` (Verdict + strengths/weaknesses + full evidence list + collapsed reasoning), `ConfidenceLegend.tsx`, `components/ui/tabs.tsx`, and an Overview/per-agent/Recommendations tab layout.

## Architectural decisions made

Every displayed score (hero excluded) is looked up from `report.scores.by_criterion` by criterion-name string, never read off `report.agent_results[].score_raw` directly — the latter is intentionally null for an abstained agent, and matching by name (rather than array position) is robust regardless of array ordering.

## Deviations from plan and why

Fixed a real pre-existing keyboard-accessibility bug found while walking the gate's own "full keyboard path" requirement: `EvidencePopover`'s trigger was a plain `<div>` with only mouse handlers, invisible to Tab entirely — changed to a real `<button>`. The Tier-1 gate's degraded-state check was verified by editing one real evaluation's DB row in place (flipping one agent to abstained) rather than forcing a live Ollama outage, which would make *all three* agents abstain (a `failed` state, not the *partial* degradation this gate item is about) and would be flaky to time on demand.

## Known issues / technical debt introduced

None new. Print/PDF export buttons from the design system's wireframe were not built — outside this phase's own numbered build list, and cut-ladder item 3.

## Testing results

```
$ npx tsc --noEmit && npm run build   # clean
```
All 5 Tier-1 gate items verified live: every popover mount point (hero, criterion rows, per-agent tabs, radar axis labels) opens with exactly 2 findings via hover and click; the radar reads correctly at 390px wide with tap-to-open; a degraded evaluation renders the amber banner + abstained badge with nothing else broken; a full submit→progress→report→popover run completed using only Tab/Enter (which is what caught the keyboard bug above); zero console errors across every state tested. Backend suite unaffected: 121/121 green.

## What to build next

Phase 13 (admin dashboard + rankings) owns `/admin/*` and does not touch the evaluation page. The per-criterion score lookup pattern this phase established (match by criterion name, never array index or `score_raw`) should be reused anywhere else agent-level and criterion-level data need pairing.
