# EVALON — Product Requirements Document

**Version:** 3.0 · **Status:** Approved for build

---

## 1. Problem

Hackathon judging does not scale and does not teach.

A judge at a 200-team event has roughly **four minutes per project**. In four minutes nobody clones a repo, reads the architecture, checks whether the tests exist, or notices that the impressive demo is a hardcoded fixture. So judging collapses onto proxies: pitch quality, slide design, demo polish, and whoever spoke last. Teams that engineered well and presented badly lose to teams that did the reverse.

The second failure is worse. **Participants get a rank and nothing else.** They spent 30 hours building and receive one integer. No feedback on the code, no idea what separated them from the top, nothing to act on. The single largest learning opportunity in the event is thrown away at the moment it would land hardest.

**Evalon reads every repository the way a senior engineer would, and it shows its work.**

---

## 2. Product thesis

> **Every score traces to evidence a human can verify in the repository.**

This is the whole product. "Good code quality, 8/10" is what everyone else ships. Evalon ships:

> Code Quality **78.3** — *12 functions exceed cyclomatic complexity 10; 0% docstring coverage in core modules.*

Three consequences follow, and they define the architecture:

1. **Deterministic tools produce the numbers. The LLM produces the explanation.** Scores derive from measured signals, never from a model asked to output an integer.
2. **A score with no evidence array is a bug**, not a degraded result.
3. **When the AI is unavailable, the deterministic layer still scores.** Evalon degrades to static-analysis-only and says so, in amber. It never returns nothing.

---

## 3. Users

### Priya — Hackathon Organizer *(primary)*
Runs a 150-team event with 6 volunteer judges. Drowning at 2am on day two.

- **Needs:** every submission evaluated consistently; a live view of what's happening; defensible scores when a team disputes a result.
- **Fear:** an accusation of unfair judging she can't answer.
- **Wins when:** she opens one dashboard and sees the whole field — how many are done, where scores cluster, what the top 5 look like — and can drill into any score's evidence.

### Arjun — Participant *(primary)*
Second-year CS student, four hackathons in, has never once been told *why* he lost.

- **Needs:** to know where he stands, what specifically was weak, and what to fix next time.
- **Fear:** that the result was arbitrary.
- **Wins when:** he sees a radar chart against the field average, hovers "Innovation," reads the two findings that drove the number, and then argues with the mentor bot about it.

### Sana — Volunteer Judge *(secondary)*
Senior engineer, donating a Saturday, assigned 30 projects.

- **Needs:** a pre-read that tells her what each project *is* and where to look.
- **Wins when:** Evalon's report cuts her per-project time from 20 minutes to 5 and she still feels she judged fairly.

---

## 4. Scope tiers

The tier is the cut line. **Never start a tier until the one above it is demo-safe.**

### Tier 0 — Demo Spine *(no product without it)*
Auth · hackathon + weighted criteria CRUD · repo submission · clone + file processing + static analysis · three LLM agents run sequentially · weighted aggregation with static-only fallback · report persisted · live SSE progress · evaluation page with score, radar, evidence · seed script.

### Tier 1 — Differentiators *(what wins)*
"Why this score?" evidence popover on every criterion · radar with pool-average overlay · Comparative agent (rank, percentile, tech-stack diff) · graceful degradation UI (`DegradedBanner`, `AgentAbstainedBadge`, `ModelLoadingState`) · admin live dashboard with SSE · rankings with finalization gate.

### Tier 2 — Bonus *(only if ahead of schedule)*
Mentor chatbot with pgvector RAG · side-by-side comparison view · PDF via print stylesheet · CSV export.

### Tier 3 — Explicitly cut, documented in `FUTURE_SCOPE.md`
Private repo OAuth · nginx · Vercel deployment · refresh-token rotation · weasyprint · ESLint subprocess · multi-tenancy · UI/UX agent · Security agent · Kubernetes.

> Cutting loudly beats shipping quietly. A `FUTURE_SCOPE.md` that explains *why* nginx was deferred reads as judgement. A half-built nginx config reads as chaos.

---

## 5. User stories with acceptance criteria

### Epic A — Hackathon setup

**A1.** *As an organizer I create a hackathon with weighted criteria so evaluation matches what I care about.*
- Criteria weights display a running sum; save is blocked until the sum is exactly 1.0 (±0.001).
- Each criterion optionally maps to an agent id; unmapped criteria fall back to the aggregate score.
- Status transitions are enforced server-side: `draft → active → evaluating → finalized`, no skips, no reversals.

**A2.** *As an organizer I control when participants see rankings.*
- `hackathons.settings.show_rankings_before_finalization` defaults to `false`.
- With it false and `rankings.finalized = false`, `GET /rankings/{id}` returns 403 for participants and 200 for the owning admin.

### Epic B — Submission and evaluation

**B1.** *As a participant I submit a public GitHub URL and watch it being evaluated.*
- URL validated by regex **and** an unauthenticated GitHub API existence check before any clone.
- Response returns within 500ms with `submission_id`; all work is queued.
- Rejections are specific: "That repository is private or doesn't exist," never "Invalid input."

**B2.** *As a participant I see live progress, not a spinner.*
- SSE emits ≥6 distinct `progress` events with monotonically increasing `progress_pct`.
- Each agent completing emits `agent_complete` carrying its score.
- A client connecting late replays buffered events and shows correct state.
- Connection drop auto-reconnects within 3s with no duplicated timeline entries.

**B3.** *As a participant I get a score even when the AI fails.*
- Any agent exception, timeout, or `ModelUnavailableError` produces an abstained `AgentResult` with `fallback_used = true`.
- Evaluation status becomes `degraded`, never `failed`, while ≥1 agent succeeded.
- `final_score` is non-null for degraded evaluations.
- All three abstaining → `failed` with a human-readable message and an admin retry path.
- **Zero raw exceptions, stack traces, or HTTP status codes reach the UI. Ever.**

### Epic C — Understanding the result

**C1.** *As a participant I understand where my score came from.*
- Radar chart renders one axis per criterion with two overlays: my score (solid) and pool average (dashed).
- Hover or tap on any criterion opens a popover with the criterion name, score, and exactly the top 2 evidence strings.
- Every agent card lists evidence items with a file reference; an evidence-free score is a bug.

**C2.** *As a participant I see where I stand.*
- "How You Compare" shows rank, percentile label, and delta vs pool average.
- With fewer than 3 evaluated submissions, a neutral card explains comparison isn't available yet. No zeros, no empty chart, no error.

**C3.** *As a participant I can ask follow-up questions.* *(Tier 2)*
- Mentor answers only from retrieved chunks of **my** submission plus **my** report.
- Model busy → the UI shows a queued state and the message is answered when the lock frees. It does not error.
- Embeddings not ready → "Your mentor is being prepared."

### Epic D — Running the event

**D1.** *As an organizer I watch the field in real time.*
- Dashboard shows submitted / completed / in-progress / queued / failed, score histogram, tech-stack frequency, top-5 preview, and model queue state.
- Updates via SSE at ≤15s intervals with no page reload and no layout flash.

**D2.** *As an organizer I finalize rankings.*
- Finalize is disabled until every submission has settled (`completed` or `failed`).
- Finalizing writes `finalized = true`, `finalized_at`, and `finalized_by` on every **ranking row** for the hackathon, in one transaction, and immediately opens participant access.
- Every ranking carries `computation_metadata` recording how the rank was derived — pool size, tie handling, the score used. This is what makes a disputed result answerable, which is Priya's whole reason for using Evalon.

---

## 6. Non-functional requirements

| Area | Requirement |
|---|---|
| Latency | Submission ack < 500ms. Any page interactive < 1.5s. SSE lag < 1s. |
| Throughput | 3 concurrent submissions queue cleanly and complete sequentially. |
| Evaluation time | Warm model: ≤ 3 min/submission. Cold: ≤ 5 min. Static-only fallback: ≤ 45s. |
| Memory | Peak Ollama ≤ 5GB. Backend ≤ 2GB. Worker ≤ 3GB. |
| Safety | Submitted code is never executed. No install, no build, no scripts. |
| Isolation | Clone path is always `/workspace/repos/{submission_id}/`; file access cannot escape it. |
| Privacy | A participant's chatbot context never contains another participant's code. |
| Resilience | Any single component (Ollama, worker, embeddings) can fail without a 5xx reaching the UI. |
| Cleanup | Cloned repos are deleted after embedding; verified in `cleanup_node`. |

---

## 7. Success metrics

**Demo-day (binary — these are what you're graded on):**
- [ ] Cold `make up && make migrate && make seed` → working system in under 5 minutes.
- [ ] Three submissions evaluate end to end without intervention.
- [ ] Zero raw errors visible during the full demo.
- [ ] The degradation drill runs live and the system survives it.
- [ ] The whole story is told in under 4 minutes.

**Product quality:**
- 100% of scores carry ≥1 evidence item with a file reference.
- 100% of criteria expose a top-2 evidence popover.
- Static-only fallback produces a score within ±15 points of the full AI score on the seed repos *(sanity check, not accuracy proof — say it that way to judges).*

**Engineering signal:**
- 6 ADRs, `RESEARCH.md`, `ARCHITECTURE.md` with Mermaid diagrams, `FUTURE_SCOPE.md`.
- Tests green for: model queue, degradation paths, aggregation math, comparative percentiles.

---

## 8. Explicit non-goals

Evalon does **not**: replace human judges (it is decision support, and say this in the pitch before a judge says it to you); run or benchmark submitted code; detect plagiarism; evaluate pitch, slides, or business viability; support private repositories; claim its scores are objectively correct.

**On the last one — have this answer ready:** Evalon is not claiming to be right. It is claiming to be *consistent, transparent, and auditable* — three properties four-minute human judging does not have. Every number can be traced to a measurement anyone can re-run. That's the claim, and it's defensible.

---

## 9. Risk register

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Ollama in Docker → CPU-only on Mac, 10× slow | **High** | **Fatal** | Native Ollama + `host.docker.internal`. Validate in Phase 0. |
| R2 | 7B model returns malformed JSON | High | High | JSON mode + Pydantic validation + one retry + abstain on second failure. |
| R3 | Venue wifi kills model/ruleset downloads | Medium | Fatal | Pull models and vendor semgrep rules **before travelling**. Verify offline. |
| R4 | Frontend blocked waiting on backend | High | High | `FakeLLMProvider` from Phase 3, seeded completed evaluations from Phase 9. |
| R5 | SSE silently broken behind dev proxy | Medium | High | EventSource hits backend origin directly; `X-Accel-Buffering: no`. |
| R6 | LangGraph fights you | Medium | Medium | 20-minute limit, then swap to a plain async chain behind the same node interface. Note it in the ADR. |
| R7 | Scope creep into Tier 2 while Tier 0 is unfinished | **High** | High | Tier gate is a hard rule. Tag `demo-safe-N` at every checkpoint. |
| R8 | Context rot degrades Claude Code output | High | Medium | One phase per session, `/clear` between; `PROGRESS.md` is the only carried context. |
| R9 | Machine dies / repo lost | Low | Fatal | Push after every phase. Tag demo-safe checkpoints. |
| R10 | Demo repo too large, blows limits | Medium | High | Pre-vetted small repos, shallow clone, verified in Phase 6. |
