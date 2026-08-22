# Phase 14 — Mentor chatbot *(cuttable)*

**Completed:** 2026-08-22 · **Clock:** H28 · **Tag:** `demo-safe-14`

> **Note on this report:** Phase 14 was tagged `demo-safe-14` and closed `DONE` in `PROGRESS.md`'s ledger, but its own `§7 — Phase reports` block was never written at the time (likely a clean-handoff gap at the end of that session). This report is reconstructed from the phase's real, contemporaneous entries in `PROGRESS.md` §4 (Verified working), §5 (Known broken/deferred), and §6 (Decisions log) — all of which were filled in at build time — rather than from a missing narrative block. No new claims beyond what those sections already record.

## What was built

`app/embedding/{chunker,embedder,retriever}.py` — chunks a submission's repo content (readme, file tree, code samples, agent findings, report summary) and embeds each chunk via `nomic-embed-text` (768-dim), stored in `repo_embeddings`. A new `generate_embeddings` ARQ job, chained from inside `run_evaluation` after `recompute_rankings`/`update_hackathon_stats`. `app/chatbot/{context,mentor}.py` — RAG-grounded mentor: retrieves top-k chunks scoped to the caller's own submission, assembles a grounded prompt, and streams a reply token-by-token when the model is free. `app/api/v1/chat.py` — session creation, message send (`200` streaming or `202` queued depending on lock availability), and a `GET /pending` poll endpoint for the queued path. `LLMProvider.generate_stream()`/`FakeLLMProvider.generate_stream()` added to support token streaming. Frontend: `/participant/mentor/[submissionId]`, `hooks/useMentorChat.ts`, and a queued-state composer UI.

## Architectural decisions made

`generate_embeddings` runs off the `RepoContext` already built in-memory in `run_evaluation`, passed as a serialized ARQ job argument, rather than re-deriving it from the clone — `cleanup_node` deletes the clone directory before any separate job could re-walk it, so the source data has to travel with the job. `POST /chat/{id}/messages`'s 202-vs-stream decision uses a manually driven `AbstractAsyncContextManager` (`__aenter__`/`__aexit__`) instead of a single `async with model_queue.inference_lock(...)` block, since `StreamingResponse` commits its HTTP status code before the body generator runs — the "wait up to 30s for the lock, then decide 202 vs 200" logic has to straddle that boundary, which a plain `async with` can't do. `GET /chat/{session_id}/pending`'s fallback makes one more short (3s) lock attempt on every poll rather than only checking whether a reply already exists, so the queued path resolves as soon as the model frees rather than only on the next scheduled attempt. Chat write access (`POST /sessions`, `POST /messages`) restricted to the submission's owner only, but `GET /history` also allows the organizer/admin — mirrors the existing `_require_evaluation_access` ownership pattern rather than inventing a new one, and gives admins the same evaluation-inspectability CLAUDE.md's P5 requires elsewhere.

## Deviations from plan and why

The operator's own cut-ladder decision gate (build vs. cut this phase) was resolved as **build** — Phases 10-13 had all closed `DONE` with thorough verification and zero deferred blockers, and elapsed clock matched the phase's own window exactly, so there was no schedule-pressure signal to invoke the buffer. Confirmed explicitly with the operator before starting. Touched `app/jobs/tasks.py`, `app/jobs/worker.py`, `app/main.py`, and `app/agents/llm_provider.py` — none in the phase's literal scope line, but all directly required by the build section's own instruction that `generate_embeddings` "runs after the pipeline" and that token streaming needs a home in one of the two Ollama-permitted modules.

## Known issues / technical debt introduced

`useMentorChat`'s `poll()` recursion has no unmount cancellation — if a participant navigates away mid-poll, an in-flight `setTimeout` still fires and calls `setState` on an unmounted component. Confirmed harmless in every live test (React 18 doesn't surface this as a warning for function components, no stale data can render), but a real cleanup gap a `cancelled`-ref guard should close. `GET /chat/{session_id}/pending`'s fallback re-runs full retrieval (re-embeds the query) on every poll rather than reusing the original queued call's retrieval, since nothing persists that in-flight state — a small, bounded cost (~200ms per ~5s poll), not a stub.

## Testing results

```
$ docker compose build backend worker frontend && docker compose up -d
all 5 containers healthy; alembic current/heads both 0002 (head) — no new migration needed

$ pytest -v   # full suite, clean rebuild
142 passed  (21 new: test_embedding/, test_chatbot/, test_api/test_chat.py)
```
Real end-to-end: submitting `psf/requests` chained `generate_embeddings` automatically (`chunks_stored=22`, 1.67s); Postgres confirmed all 5 chunk types persisted with real 768-dim vectors. A real mentor conversation streamed a live, token-by-token reply (914 frames, 25.3s) that cited the submission's actual static-analysis numbers verbatim. The queued path was deterministically forced by holding the real Redis lock directly: `HTTP 202` at 31.3s, then polling `/pending` after release returned `status: ready` with a real generated reply and real retrieved chunks — verified live in-browser too, including the exact required "Mentor is waiting for the model" copy (a bug was caught and fixed here: the composer was reusing `ModelQueueIndicator`'s admin-dashboard default text, which read as "your submission is being re-evaluated" to a participant — fixed with an optional `label` override prop). The embeddings-absent preparing state was confirmed twice. Privacy isolation proven by a test embedding byte-identical chunk text under two submissions and confirming retrieval never crosses the boundary. Zero console errors across every state tested.

## What to build next

Phase 15 (docs, ADRs, rehearsal, freeze) is the last phase. No further pipeline or frontend work is planned — this report's own reconstruction gap (a missing `§7` block for a `DONE`-tagged phase) is itself worth remembering as a process note: always write the phase-report block *before* tagging, not after, even when a session is closing cleanly.
