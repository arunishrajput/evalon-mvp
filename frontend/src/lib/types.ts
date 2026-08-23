/**
 * Mirrors `backend/app/schemas/*.py` and `backend/app/models/enums.py`.
 * Keep these in sync by hand — there is no codegen step in this project.
 */

// ── Enums (backend/app/models/enums.py) ──────────────────────────────────

export type UserRole = "admin" | "participant";

export type HackathonStatus = "draft" | "active" | "evaluating" | "finalized";

export type SubmissionStatus =
  | "pending"
  | "cloning"
  | "analyzing"
  | "evaluating"
  | "completed"
  | "failed";

export type EvaluationStatus = "pending" | "running" | "completed" | "failed" | "degraded";

export type ProjectCategory =
  | "ai_ml"
  | "blockchain"
  | "cybersecurity"
  | "web_dev"
  | "mobile_dev"
  | "data_science"
  | "devops_infra"
  | "game_dev"
  | "other";

// ── Errors (backend/app/core/exceptions.py — every EvalonError subclass) ─

export type ErrorCode =
  | "evalon_error"
  | "invalid_credentials"
  | "inactive_user"
  | "email_already_exists"
  | "permission_denied"
  | "not_found"
  | "invalid_status_transition"
  | "invalid_criteria_weights"
  | "already_joined"
  | "model_unavailable"
  | "repository_too_large"
  | "clone_failed"
  | "evaluation_failed"
  | "invalid_repository_url"
  | "repository_not_accessible"
  | "hackathon_not_active"
  | "not_joined"
  | "already_submitted"
  | "submission_not_deletable"
  | "hackathon_not_ready_to_finalize"
  | "validation_error"
  | "http_error";

export interface ApiErrorBody {
  detail: string;
  error_code: ErrorCode | string;
}

// ── Auth / users (backend/app/schemas/user.py) ───────────────────────────

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

// ── Criteria (backend/app/schemas/criterion.py) ──────────────────────────

export interface Criterion {
  id: string;
  hackathon_id: string;
  name: string;
  description: string | null;
  weight: number;
  agent_id: string | null;
  display_order: number;
  created_at: string;
}

// ── Hackathons (backend/app/schemas/hackathon.py) ────────────────────────

export interface HackathonSettings {
  allow_private_repos: boolean;
  max_repo_size_mb: number;
  evaluation_mode: string;
  show_rankings_before_finalization: boolean;
}

export interface Hackathon {
  id: string;
  title: string;
  description: string | null;
  admin_id: string;
  status: HackathonStatus;
  start_date: string | null;
  end_date: string | null;
  max_submissions: number;
  settings: HackathonSettings;
  created_at: string;
  updated_at: string;
  criteria: Criterion[];
}

export interface HackathonMe {
  joined: boolean;
  submission_id: string | null;
  submission_status: SubmissionStatus | null;
}

export interface AdminHackathon extends Hackathon {
  participant_count: number;
  submission_count: number;
}

// ── Participants (backend/app/schemas/participant.py) ────────────────────

export interface Participant {
  id: string;
  hackathon_id: string;
  user_id: string;
  joined_at: string;
  user: User;
}

// ── Submissions (backend/app/schemas/submission.py) ──────────────────────

export interface Submission {
  id: string;
  hackathon_id: string;
  user_id: string;
  repo_url: string;
  repo_name: string | null;
  repo_description: string | null;
  team_name: string | null;
  tech_stack: string[];
  category: ProjectCategory | null;
  status: SubmissionStatus;
  error_message: string | null;
  degraded: boolean;
  degraded_reason: string | null;
  attempt: number;
  submitted_at: string;
  clone_completed_at: string | null;
  analysis_completed_at: string | null;
  evaluation_completed_at: string | null;
}

// ── Agent results + evaluations (backend/app/schemas/evaluation.py) ──────

export interface AgentResult {
  id: string;
  agent_id: string;
  criterion_id: string;
  score_raw: number | null;
  confidence: number | null;
  evidence: Record<string, unknown>[] | null;
  top_evidence: string[];
  strengths: string[] | null;
  weaknesses: string[] | null;
  reasoning: string | null;
  abstained: boolean;
  abstain_reason: string | null;
  fallback_used: boolean;
  created_at: string;
}

// One row of `report.scores.by_criterion` (app/scoring/report_generator.py)
export interface CriterionScore {
  criterion: string;
  score: number;
  weight: number;
  derivation: "ai" | "fallback";
  top_evidence: [string, string] | string[];
}

// One item of an agent's full evidence list (backend/app/agents/base.py::EvidenceItem)
export interface EvidenceItem {
  finding: string;
  impact: string;
  file_ref: string | null;
}

// One row of `report.agent_results` (app/scoring/report_generator.py::_build_agent_results +
// app/scoring/aggregator.py::agent_report_entry — note the key is `score_raw`, not `score`,
// and `evidence` is the full EvidenceItem list, not just the top-2 strings)
export interface ReportAgentResult {
  agent_id: string;
  criterion: string;
  evidence: EvidenceItem[];
  derivation: "ai" | "fallback";
  score_raw: number | null;
  confidence: number | null;
  top_evidence: string[];
  strengths: string[];
  weaknesses: string[];
  reasoning: string | null;
  abstained: boolean;
  abstain_reason: string | null;
  fallback_used: boolean;
}

export interface TechStackEntry {
  tech: string;
  count: number;
  message: string;
}

export interface UniqueTechStackEntry {
  tech: string;
  message: string;
}

export interface CriterionComparison {
  criterion: string;
  your_score: number;
  pool_average: number;
  percentile: number;
  label: string;
}

// `evaluations.report["comparative"]` (backend/app/agents/comparative.py)
export interface ComparativeResult {
  agent_id: "comparative";
  total_submissions_in_pool: number;
  this_submission_score: number;
  pool_average_score: number;
  pool_median_score: number;
  percentile: number;
  percentile_label: string;
  rank_in_pool: number;
  score_vs_average: string;
  shared_tech_stacks: TechStackEntry[];
  unique_tech_stacks: UniqueTechStackEntry[];
  criterion_comparisons: CriterionComparison[];
  summary: string;
  sufficient_data: boolean;
  data_note: string;
}

// Full `evaluations.report` (app/scoring/report_generator.py, per 02-ARCHITECTURE.md §5.3)
export interface EvaluationReport {
  summary: string;
  degraded: boolean;
  degraded_explanation: string | null;
  overall_assessment: string;
  tech_stack: string[];
  project_type: string | null;
  scores: {
    overall: number;
    by_criterion: CriterionScore[];
  };
  strengths: string[];
  weaknesses: string[];
  recommendations: { priority: "high" | "medium" | "low"; recommendation: string; rationale: string }[];
  architecture_notes: string;
  agent_results: ReportAgentResult[];
  comparative: ComparativeResult | null;
  generated_at: string;
  model_versions: { inference: string; embedding: string };
}

export interface Evaluation {
  id: string;
  submission_id: string;
  hackathon_id: string;
  status: EvaluationStatus;
  final_score: number | null;
  report: EvaluationReport | null;
  agents_completed: string[];
  agents_abstained: string[];
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

// ── Rankings (backend/app/schemas/ranking.py) ────────────────────────────

export interface Ranking {
  id: string;
  hackathon_id: string;
  submission_id: string;
  repo_name: string | null;
  team_name: string | null;
  participant_name: string | null;
  rank: number;
  percentile: number | null;
  normalized_score: number | null;
  computed_rank: number;
  computed_percentile: number | null;
  manual_override: boolean;
  overridden_at: string | null;
  finalized: boolean;
  finalized_at: string | null;
  computation_metadata: Record<string, unknown> | null;
}

// ── Dashboard (backend/app/schemas/dashboard.py) ─────────────────────────

export interface Top5PreviewEntry {
  submission_id: string;
  repo_name: string | null;
  team_name: string | null;
  participant_name: string;
  final_score: number;
  rank: number;
}

export interface Dashboard {
  total_submissions: number;
  evaluations_completed: number;
  evaluations_in_progress: number;
  evaluations_queued: number;
  evaluations_failed: number;
  score_distribution: Record<string, number>;
  tech_stack_frequency: Record<string, number>;
  avg_score: number;
  top5_preview: Top5PreviewEntry[];
}

// ── Model queue (backend/app/core/model_queue.py::health_check, ────────────
// GET /admin/model/status) ───────────────────────────────────────────────

// ── Comparison (backend/app/api/v1/dashboard.py::compare_submissions) ────

export interface CompareCriterionScore {
  criterion: string;
  score: number;
  weight: number;
  top_evidence: string[];
}

export interface CompareSubmission {
  submission_id: string;
  repo_name: string | null;
  team_name: string | null;
  participant_name: string | null;
  final_score: number;
  scores_by_criterion: CompareCriterionScore[];
  strengths: string[];
  weaknesses: string[];
  tech_stack: string[];
  rank: number | null;
  percentile: number | null;
}

export interface CompareResponse {
  submissions: CompareSubmission[];
}

export interface ModelStatus {
  reachable: boolean;
  models: { inference: string; embedding: string };
  loaded_models: string[];
  current: string | null;
  holder: string | null;
  queue_depth: number;
  eta_seconds: number;
  embed_coexist: boolean;
  loading: boolean;
}

// ── SSE progress events (backend/app/core/events.py, app/jobs/tasks.py, ──
// app/orchestration/nodes.py — the wire contract `useEvaluationStream` consumes) ─

export interface ProgressEventData {
  stage: string;
  message: string;
  progress_pct: number;
  degraded: boolean;
  seq: number;
  timestamp: string;
}

export interface AgentCompleteEventData {
  agent_id: string;
  score: number | null;
  abstained: boolean;
  seq: number;
  timestamp: string;
}

export type TerminalEventType = "completed" | "degraded" | "failed";

export interface TerminalEventData {
  final_score: number | null;
  degraded: boolean;
  message: string;
  seq: number;
  timestamp: string;
}

// `stage`/`recoverable` are present on a stage failure (`app/jobs/tasks.py::_fail`)
// but absent on an auth rejection (`app/api/v1/stream.py`, which only sends `message`+`seq`).
export interface StreamErrorEventData {
  message: string;
  stage?: string;
  recoverable?: boolean;
  seq: number;
  timestamp?: string;
}

// ── Mentor chatbot (backend/app/schemas/chat.py) ─────────────────────────

export type ChatRole = "user" | "assistant";

export interface ChatSessionResponse {
  available: boolean;
  reason: string | null;
  degraded_notice: string | null;
  session_id: string | null;
}

export interface ChatMessageResponse {
  id: string;
  session_id: string;
  role: ChatRole;
  content: string;
  retrieved_chunks: { id: string; chunk_type: string; content: string }[] | null;
  created_at: string;
}

export interface ChatHistoryResponse {
  messages: ChatMessageResponse[];
}

export interface ChatQueuedResponse {
  status: "queued";
  message: string;
  retry_after: number;
  user_message_id: string;
}

export interface ChatPendingResponse {
  status: "pending" | "ready";
  reply: ChatMessageResponse | null;
  retry_after: number | null;
}

// ── Shared envelope (backend/app/schemas/common.py) ──────────────────────

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
