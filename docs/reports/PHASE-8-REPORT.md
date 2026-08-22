# Phase 8 — Agents + sequential graph + resilience

**Completed:** 2026-08-22 · **Clock:** H16.5 · **Tag:** `demo-safe-8`

## What was built

Three real agents (`repo_understanding`, `code_quality`, `innovation`) subclassing `BaseEvaluator`, whose `safe_evaluate()` guarantees an `AgentResult` on every path. Jinja2 prompts per the original spec's rubrics/weights/calibration anchors. A LangGraph `StateGraph` running the exact node order (`build_context → acquire_model_lock → repo_understanding → code_quality → innovation → release_model_lock → aggregate → generate_report → comparative → save_results → cleanup`), the inference lock held once across all three agents. A second ARQ job, `run_evaluation`. An interim deterministic fallback-scoring module, implemented one phase early so invariant I3 holds the moment any agent can abstain.

## Architectural decisions made

LangGraph used as-is; the 20-minute escape hatch to a plain chain was never needed — the graph is strictly linear, so `add_edge` in a straight chain was all it needed (see `docs/decisions/ADR-003.md` for the fuller, more critical retrospective on this). Lock-timeout handling is a runtime flag (`state["model_lock_acquired"]`) checked by each node rather than a conditional graph edge — simpler, and makes every downstream node's reachability trivially guaranteed. `run_evaluation` is a second, separate ARQ job (not folded into `ingest_repository`) so a crash mid-evaluation is cleanly retryable without needing to serialize `RepoContext` through Redis.

## Deviations from plan and why

`RepoContext` re-derivation happens in `run_evaluation` (tasks.py) before the graph starts, not inside a `build_context_node` as originally suggested — functionally the same "recompute, don't persist" principle, placed at the job boundary instead. Rewrote `FakeLLMProvider`'s canned JSON shape (a Phase 3 file) since its original shape didn't match any real agent's parser — every fake-mode call would have silently failed and abstained. Found and fixed a real bug in `BaseEvaluator.safe_evaluate`: `_build_prompt` was originally called outside the try block, so an exception there could escape uncaught — exactly the class of bug the gate's own "inject a deliberate raise" requirement exists to catch.

## Known issues / technical debt introduced

`comparative_node` is a no-op stub; `fallback_scoring.py` and the report shape are both intentionally minimal, pre-empting Phase 9's real modules. All `TODO(evalon):`-marked.

## Testing results

```
$ LLM_PROVIDER=fake pytest tests/test_agents/ -v
9 passed in 0.67s
$ pytest -v   # full suite, Phase 3-8
88 passed

# Real end-to-end run, live Ollama, psf/requests:
repo_understanding  16.5s  ->  code_quality  18.5s (starts only after prior finished)  ->  innovation  8.3s
final_score=70.150, agents_abstained=[]
```
All three gate requirements met live: zero timestamp overlap between agents; a deliberate `raise` injected into `code_quality` still completes `degraded` with a non-null score; the graph reaches `cleanup_node` on every path including a simulated lock timeout (all 3 agents abstain, cleanup still runs).

## What to build next

Phase 9 owns `app/scoring/{aggregator,normalizer,report_generator}.py` and `app/agents/comparative.py` — read `orchestration/fallback_scoring.py` first and extract/refine rather than reimplement, the formula is already verbatim from the architecture doc. The `criteria.agent_id` → agent mapping is load-bearing — an unmapped agent_id silently skips persisting that agent's row (logged as a warning).
