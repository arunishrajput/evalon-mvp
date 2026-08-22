# Changelog

One entry per demo-safe tag. Full detail for each phase is in `docs/reports/PHASE-N-REPORT.md`; deviations and reasoning are in `PROGRESS.md` §6.

## `v1.0-demo` — Phase 15: Docs, ADRs, rehearsal, freeze

- Full documentation suite: `README.md`, `SETUP.md`, `ARCHITECTURE.md` (with Mermaid diagrams), `RESEARCH.md`, six ADRs, `DEBUGGING_GUIDE.md`, this changelog, and per-phase reports under `docs/reports/`.
- Three timed rehearsal runs of the full demo path, including the degradation drill — see `PROGRESS.md` §8.
- Code freeze: nothing merges after this tag except a fix for a bug found during rehearsal.

## `demo-safe-14` — Phase 14: Mentor chatbot

- RAG-grounded mentor chatbot: repo content, agent findings, and report summaries chunked and embedded (`nomic-embed-text`, 768-dim, `pgvector`/HNSW) after every evaluation.
- Retrieval strictly scoped to the caller's own submission at the SQL level — proven never to cross a submission boundary even with byte-identical chunk text in two submissions.
- Streaming token-by-token replies when the model is free; a `202`-queued, polling-for-ready path when it isn't — the mentor never blocks on, or jumps ahead of, an active evaluation.

## `demo-safe-13` — Phase 13: Admin dashboard, rankings, comparison

- Live-updating admin dashboard (stat cards with real deltas, score histogram, tech-stack frequency, top-5 preview, expanded model-queue widget) over SSE — updates with zero reload while an evaluation completes in another session.
- Per-criterion rankings table, checkbox-driven side-by-side comparison with difference highlighting, and client-side CSV export.
- Finalization gate: participant leaderboard flips from locked to visible the moment an admin finalizes — verified live across two independent sessions.

## `demo-safe-12` — Phase 12: Evaluation page — **Tier 1 reached**

- The full evaluation report: hero `Verdict`, two-overlay radar chart (this submission vs. field average) with clickable evidence popovers on every axis, per-agent tabs with strengths/weaknesses/full reasoning, and comparative standing once enough submissions exist.
- Every criterion's evidence popover verified with exactly 2 findings, at desktop and 390px mobile width, via mouse and full keyboard-only navigation.
- Degraded-evaluation rendering (amber banner, abstained-agent badge, still-evidence-backed fallback score) verified against a real report shape.

## `demo-safe-11` — Phase 11: Submit flow + progress stream

- Real submission flow: hackathon list, GitHub-URL submit form with live public-repo preview, and immediate redirect to a live progress page — no blocking spinner.
- `ProgressStream`: six-stage live SSE timeline (clone → analyse → static analysis → three agents), reconnect-safe with zero duplicate rows across a page refresh or a mid-run backend restart.

## `demo-safe-10` — Phase 10: Design system, Verdict, degradation set, app shell

- The full design token system, and `<Verdict>` — the one component every score in the product renders through, with a mandatory 2-tuple evidence prop.
- The complete degradation component set: `DegradedBanner`, `AgentAbstainedBadge`, `ModelQueueIndicator`, `EmptyState`.
- Real auth pages (login/register) wired to the live API, session persistence via a token-only `localStorage` strategy, and `/dev/kitchen-sink` as a living component catalog.

## `demo-safe-9` — Phase 9: Scoring, report, comparative, rankings, stats — **Tier 0 gate**

- The real weighted aggregator and deterministic fallback-scoring formula, the full evaluation report schema, and a pure-SQL comparative agent (rank, percentile, shared tech stacks — no LLM involved).
- Finalization workflow: rankings hidden from participants until an admin finalizes; a second finalize attempt is rejected.
- Backend now fully demo-able end to end via `curl` alone, with no frontend required — the Tier 0 milestone.

## `demo-safe-8` — Phase 8: Agents + sequential graph + resilience

- Three real LLM agents (`repo_understanding`, `code_quality`, `innovation`) and a LangGraph pipeline running them strictly sequentially, the inference lock held once across all three.
- Every agent node proven non-raising: timeout, lock unavailability, malformed JSON (one retry), and an arbitrary exception all resolve to a graceful abstention, never a crashed pipeline.
- Live-verified zero timestamp overlap between agents on a real end-to-end run against `psf/requests`.

## `demo-safe-7` — Phase 7: Static analysis + RepoContext

- Five analyzers — complexity/maintainability (radon), docstring coverage (`ast`), cross-language structural heuristics, repo-structure checks, and a secrets scanner — each producing quantified, evidence-bearing output, resilient to any single analyzer's failure.
- `RepoContext`/`CodeSample` assembly with a hard prompt-token budget, feeding the agents built in the next phase.

## `demo-safe-6` — Phase 6: Submissions + ingestion + file processing

- Real submission endpoint with four synchronous pre-checks (hackathon active, joined, not a duplicate, valid + existing GitHub repo) before anything is queued.
- Shallow, capped, path-contained repo cloning and file-tree walking; language/dependency/README-quality detection.
- First real SSE producer on the transport built in Phase 5.

## `demo-safe-5` — Event bus + SSE + ARQ

- `EventBus`: Redis-backed publish/subscribe with a replay-then-subscribe buffered list (2h TTL, 200-event cap) so a late-joining client always sees the full timeline, deduped by a monotonic per-channel `seq`.
- The real, auth-gated SSE endpoint (`?token=` query param, since `EventSource` can't set headers) and the ARQ worker scaffold.

## `demo-safe-4` — Phase 4: Auth + hackathons + criteria

- bcrypt + JWT auth, role-based access control (`require_admin`, `require_hackathon_owner`), and full hackathon/criteria CRUD with a hard-enforced weight-sums-to-1.0 rule.
- The uniform `{detail, error_code}` error contract, verified against both our own raises and FastAPI's own default error bodies.

## `demo-safe-3` — Phase 3: Model queue + LLM provider

- `ModelQueueManager`: the Redis-backed distributed lock (`SET NX PX`, priority-ordered waiters, compare-and-delete release) that serializes every call to Ollama — the architectural foundation everything downstream depends on.
- `LLMProvider` (real) and `FakeLLMProvider` (deterministic fixtures for tests and frontend unblocking, always warning-logged when used).

## `demo-safe-2` — Phase 2: Data layer + seed

- All 12 SQLAlchemy models and both Alembic migrations (schema, then the HNSW vector index), with the three deliberate schema deltas from the original spec documented and applied.
- Idempotent `scripts/seed.py`.

## `demo-safe-1` — Phase 1: Infrastructure + health

- The five-service Docker Compose stack (`postgres` on `pgvector/pgvector:pg16`, `redis`, `backend`, `worker`, `frontend`), a concurrent three-dependency health check, and the `Makefile` command surface.
- Resolved a real Docker-volume collision with pre-existing unrelated state on the dev machine via an isolated `COMPOSE_PROJECT_NAME`.

## `phase-0-scaffold` — Phase 0: Recon spike + scaffold

- Verified native Ollama reachability, both models present, structured-generation timing (median 0.78–0.96s, well under the 25s warning threshold), load/unload control, and container-to-host reachability.
- Scaffolded the empty directory tree, `.gitignore`, `.env.example`, and `Makefile`.
