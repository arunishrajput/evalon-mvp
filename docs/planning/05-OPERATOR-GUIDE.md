# EVALON — Operator Guide

**This replaces the old session-prompt file.** There is nothing left to copy and paste. The build plan is executable by Claude Code on its own; your job is to start sessions, read plans, verify output, and decide when to cut.

---

## 1. One-time setup

```bash
mkdir evalon && cd evalon
# copy CLAUDE.md and PROGRESS.md to the repo root
# copy 00-06 into docs/planning/
git init && git add -A && git commit -m "chore: planning docs"
```

Before you travel: pull both Ollama models, vendor the semgrep rules, and verify everything with wifi off. Vet three demo repos and note their sizes — you'll paste those into `PROGRESS.md` in Phase 0.

---

## 2. The session loop

This is the entire operating procedure. It does not change from Phase 0 to Phase 15.

**1. Start a fresh Claude Code session.** In the repo root.

**2. Enter plan mode** — `Shift+Tab` twice.

**3. Type one line:**

> `start the next phase`

For the very first one, *"start the first phase"* works identically. So does *"continue"* if a phase was interrupted. Claude reads `CLAUDE.md` §1, finds the first unfinished row in `PROGRESS.md`, reads that phase from `04-BUILD-PLAN.md`, and comes back with a plan.

**4. Read the plan before approving it.** Ten seconds here saves twenty minutes of unwinding code. Reject it if:
- it names a different phase than you expected
- it touches files outside the phase's declared **Scope**
- it adds a dependency the phase didn't list
- it proposes doing two phases at once

**5. Let it run.** Don't interrupt mid-edit — that leaves half-applied changes. When it asks a design question, answer *from the docs*, not from instinct. The docs are the tiebreaker.

**6. Run the verification gate yourself.** Never accept "all tests pass" without seeing output. The gate commands are in the phase section.

**7. Do the Operator check.** Most phases have one — a thing only a human can judge. Do it. Phase 10's is "open the kitchen sink and look at it"; Phase 12's is "hand your phone to someone who's never seen this."

**8. Confirm `PROGRESS.md` was updated** and the commit and tag happened.

**9. `/clear`.** Then repeat.

---

## 3. When to intervene

| Situation | What to do |
|---|---|
| It's been thrashing on one error for 10+ minutes | `/clear`. Start a new session, restate **just that error** with the relevant file contents, and let it start fresh. Thrashing does not self-resolve. |
| It says it's running low on context | Let it write Resume Notes and commit `wip:`. `/clear`, then say *"continue."* Do not push it to finish. |
| It marked a phase done without pasting output | Push back. Ask for the gate output. This is the single most common way a build rots. |
| It wants to start the next phase in the same session | Stop it. `/clear` first, every time. |
| It proposes an improvement to the design system | Interesting, but no. `03-DESIGN-SYSTEM.md` is binding. Note the idea in `FUTURE_SCOPE.md` and move on. |
| A phase genuinely can't be completed | Have it set `BLOCKED` in `PROGRESS.md` with the error and what was tried. Then decide: fix, cut, or reorder. |

**Standing rules to restate whenever it drifts:**
- Never `docker compose down -v` — it destroys the database volume.
- Never `git push --force`, never rewrite history.
- Never edit an applied Alembic migration — write a new one.
- Placeholder logic gets a `TODO(evalon):` comment **and** a `FUTURE_SCOPE.md` line, in the same commit.

---

## 4. Gate decisions — the two moments that matter

**After Phase 9 — Tier 0.** The backend is fully demo-able via curl. Ask yourself honestly: is the clock ahead or behind H19? If behind, you still have a defensible story with no frontend at all — but you need to start cutting from §C of the build plan *now*, not at H26.

**After Phase 12 — Tier 1.** The demo works end to end. **If you are at or past H24.5, stop feature work.** Skip Phases 13 and 14, go straight to Phase 15, and spend everything on documentation and rehearsal. A polished Tier 1 demo beats a broken Tier 2 one, every time. This is the decision that most often separates teams that place from teams that don't.

---

## 5. What only you can do

Claude Code cannot do these. Batch them into the gaps between sessions:

- **Vet demo repos.** 2–15MB, <2000 files, ideally Python for the radon path. Clone each locally, time it, record it in `PROGRESS.md`.
- **Pull models and vendor semgrep rules before travelling.** Verify offline.
- **Screenshot at every demo-safe tag.** README assets, and insurance against a late regression.
- **Draft the pitch after Phase 9**, when you know what actually exists.
- **Rehearse Act 3** — the degradation drill in `06-DEMO-RUNBOOK.md` — at least three times. If it isn't reliable, cut it and end on Act 2. A failed kill shot is worse than no kill shot.
- **Push after every phase.** Tag the demo-safe checkpoints. A dead laptop at hour 26 should cost you minutes, not the event.

---

## 6. Reading a phase report

At the end of each session Claude Code appends a block to `PROGRESS.md` §7. Skim it for two things:

**"Deviated"** — anything built differently from the plan. If a deviation looks structural (LangGraph swapped for a plain async chain, say), make sure it also landed in §6 Decisions, because that's ADR material and you will not reconstruct it at hour 29.

**"Debt"** — anything left rough. Every entry here must have a matching `FUTURE_SCOPE.md` line. That file is not an apology; it's the document that makes your cuts read as judgement rather than chaos.
