# PROGRESS.md — Evalon build ledger

**This file is the only context carried between sessions.** Claude Code reads it at the start of every session to work out where to resume, and writes to it at the end of every phase. If a fact isn't here, the next session doesn't know it.

Statuses: `TODO` · `IN PROGRESS` · `DONE` · `BLOCKED` · `CUT`

---

## §1 — Phase ledger *(the resume pointer — read this first)*

**The next phase to run is the first row below that is not `DONE` or `CUT`.**

| # | Phase | Status | Tag | Completed |
|---|---|---|---|---|
| 0 | Recon spike + scaffold | DONE | `phase-0-scaffold` | 2026-08-22 |
| 1 | Infrastructure + health | TODO | | |
| 2 | Data layer + seed | TODO | | |
| 3 | Model queue + LLM provider | TODO | | |
| 4 | Auth + hackathons + criteria | TODO | | |
| 5 | Event bus + SSE + ARQ | TODO | | |
| 6 | Submissions + ingestion | TODO | | |
| 7 | Static analysis + RepoContext | TODO | | |
| 8 | Agents + graph + resilience | TODO | | |
| 9 | Scoring + report + rankings | TODO | | |
| 10 | Design system + Verdict + shell | TODO | | |
| 11 | Submit flow + progress stream | TODO | | |
| 12 | Evaluation page | TODO | | |
| 13 | Admin dashboard + rankings | TODO | | |
| 14 | Mentor chatbot *(cuttable)* | TODO | | |
| 15 | Docs, ADRs, rehearsal, freeze | TODO | | |

**Tier 0 reached:** *(not yet)* — target H19, after Phase 9
**Tier 1 reached:** *(not yet)* — target H24.5, after Phase 12

---

## §2 — Current phase

**Phase:** *(none in progress — Phase 0 complete, Phase 1 next)*
**Started:** —
**Elapsed clock:** H0

### Resume notes
*Filled only if a phase was interrupted mid-way. Say exactly: what is finished, what is half-done, which file was open, what the next step is. Delete when the phase completes.*

—

---

## §3 — Environment facts

*Filled in Phase 0. **Never delete a row** — these are re-verified, not re-discovered.*

| Fact | Value |
|---|---|
| Ollama reachable natively (`localhost:11434`) | Yes — `{"version":"0.30.10"}` |
| Reachable from container via `host.docker.internal` | Yes — `docker run --rm curlimages/curl -s http://host.docker.internal:11434/api/version` → `{"version":"0.30.10"}`, no `OLLAMA_HOST` fix needed |
| `qwen2.5-coder:7b` present | Yes — 4.7 GB |
| `nomic-embed-text` present | Yes — 274 MB |
| **Median 7B JSON generation** | **0.78 s** (final gate run — 2.89s, 0.78s, 0.75s; all JSON-parsed; an earlier run measured 0.96s median) — far under the 25s warning threshold ← everything downstream assumes this |
| `EMBED_COEXIST` value + why | `true` — host has 24 GB RAM (≥16 GB threshold), so evicting the 4.5 GB inference model to make room for the 274 MB embedding model isn't worth the 30–60s reload cost |
| Host RAM | 24.0 GB |
| Per-agent timings (measured, Phase 8) | — |

### Vetted demo repos

| URL | MB | Files | Clone time | Notes |
|---|---|---|---|---|
| | | | | |

*Must be 2–15MB and under 2000 files. Never `vercel/next.js` or anything over 50MB — it exceeds the ingestion caps.*

---

## §4 — Verified working

*Only what was **run and seen to pass**. Not what should work. Each line names the command.*

- [ ]

---

## §5 — Known broken / deferred

*Anything half-done, every `TODO(evalon)`, every cut. **Each entry needs a matching `FUTURE_SCOPE.md` line in the same commit.***

- [ ]

---

## §6 — Decisions log

*Deviations from the docs, and why. Written at the time, not at hour 29 — this is the raw material for the six ADRs in Phase 15.*

| Phase | Decision | Reason |
|---|---|---|
| | | |

---

## §7 — Phase reports

*Append-only. One block per completed phase, newest at the bottom. Phase 15 turns these into `docs/reports/PHASE-N-REPORT.md`.*

<!--
Template — copy this block for each completed phase:

### Phase N — <name>
**Completed:** <date/time> · **Clock:** H__ · **Tag:** `<tag>`

**Built:** one or two sentences.
**Verified:** the gate commands run, and what their output showed.
**Deviated:** anything built differently from the plan, and why.
**Debt:** anything left rough, with its FUTURE_SCOPE.md line.
**Next session must know:** the one or two things that would otherwise cost an hour to rediscover.
-->

### Phase 0 — Recon spike + scaffold
**Completed:** 2026-08-22 · **Clock:** H0 · **Tag:** `phase-0-scaffold`

**Built:** `scripts/spike_ollama.py` (stdlib-only Ollama timing/eviction spike), the full empty directory tree per `02-ARCHITECTURE.md` §12, `.gitignore`, `.env.example`, a stubbed `Makefile`, and root placeholder docs (`README.md`, `SETUP.md`, `ARCHITECTURE.md`, `RESEARCH.md`, `FUTURE_SCOPE.md`, `DEBUGGING_GUIDE.md`, `CHANGELOG.md`).

**Verified:** all five gate commands run with real output — native Ollama version check, the spike script (median 0.96s generation, eviction confirmed), container→host reachability via `curlimages/curl`, `tree -L 3`, and clean `git status` after commit. Full spike table:

| Check | Result | Timing | Action required |
|---|---|---|---|
| Native Ollama reachable | PASS | v0.30.10 | none |
| Both models present | PASS | qwen2.5-coder:7b 4.7GB, nomic-embed-text 274MB | none |
| 3x structured JSON generation | PASS | final gate run: 2.89s / 0.78s / 0.75s, median 0.78s, all parsed (earlier run: median 0.96s) | none — well under 25s threshold |
| Load/unload control (`keep_alive:0`) | PASS | eviction confirmed within ~1s via polling | eviction is asynchronous — script polls `/api/ps` rather than checking once; note this for `ModelQueueManager` in Phase 3 |
| Container → host reachability | PASS | `host.docker.internal:11434` resolved immediately | none, `OLLAMA_HOST` already correct |

**Deviated:** `.git` was already initialized (empty, branch `main`) when this session started, ahead of Part B's `git init` step — used as-is, no separate init needed. Root docs (`README.md`, `SETUP.md`, etc.) and empty leaf directories got lightweight placeholders / `.gitkeep` files, since the build plan says "Phase 0 scaffolds this [tree]" but Part B's scope line only names `.gitignore`/`.env.example`/`Makefile` explicitly — no Dockerfiles, dependency manifests, or application source files (`main.py`, `config.py`, etc.) were created, per the "no business logic, no dependencies installed" constraint; those are left for the phases that own them.

**Debt:** none new. Vetted demo repos table in §3 is still empty — that's explicitly operator parallel-track work (§E of the build plan), not this phase's gate.

**Next session must know:** median generation time is fast (0.96s) — no need to consider a smaller model. `EMBED_COEXIST=true` is the right default on this 24GB host. Ollama's `/api/ps` eviction after `keep_alive:0` is asynchronous (~1-2s delay) — anything in `ModelQueueManager` (Phase 3) that checks load state right after an unload call must poll, not check once.

---

## §8 — Rehearsal log *(Phase 15)*

| Run | Duration | Degradation drill | What broke | Fixed |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

Target: under 4 minutes, three clean runs including the drill.
