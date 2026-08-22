# Phase 0 — Recon spike + scaffold

**Completed:** 2026-08-22 · **Clock:** H0 · **Tag:** `phase-0-scaffold`

## What was built

`scripts/spike_ollama.py` (a stdlib-only script timing Ollama generation and testing load/unload control), the full empty directory tree per the architecture doc's §12 layout, `.gitignore`, `.env.example`, a stubbed `Makefile`, and root placeholder docs (`README.md`, `SETUP.md`, `ARCHITECTURE.md`, `RESEARCH.md`, `FUTURE_SCOPE.md`, `DEBUGGING_GUIDE.md`, `CHANGELOG.md`).

## Architectural decisions made

None yet — this phase is pure verification and scaffolding, no application logic.

## Deviations from plan and why

`.git` was already initialized (empty, branch `main`) when the session started, ahead of the plan's own `git init` step — used as-is. Root docs and empty leaf directories got lightweight placeholders / `.gitkeep` files rather than full content, since the build plan's own Part B scope line named only `.gitignore`/`.env.example`/`Makefile` explicitly.

## Known issues / technical debt introduced

None. The §3 "Vetted demo repos" table was still empty at the end of this phase — expected, since it's explicitly operator parallel-track work, not this phase's gate.

## Testing results

All five gate commands run with real output:

| Check | Result | Timing |
|---|---|---|
| Native Ollama reachable | PASS | v0.30.10 |
| Both models present | PASS | `qwen2.5-coder:7b` 4.7GB, `nomic-embed-text` 274MB |
| 3x structured JSON generation | PASS | 2.89s / 0.78s / 0.75s, median 0.78s, all parsed |
| Load/unload control (`keep_alive:0`) | PASS | eviction confirmed within ~1s via polling |
| Container → host reachability | PASS | `host.docker.internal:11434` resolved immediately |

## What to build next

Phase 1 (infrastructure + health): median generation time is fast (0.78–0.96s) — no need to consider a smaller model. `EMBED_COEXIST=true` is the right default on this 24GB host. Ollama's `/api/ps` eviction after `keep_alive:0` is asynchronous (~1-2s delay) — anything in `ModelQueueManager` (Phase 3) that checks load state right after an unload call must poll, not check once.
