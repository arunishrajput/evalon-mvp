"""Weighted score aggregation, and the deterministic static-analysis fallback
used whenever an agent abstains.

The fallback formula, verbatim from `02-ARCHITECTURE.md` §4 (this is the
canonical home for it — extracted and refined here from Phase 8's interim
`orchestration/fallback_scoring.py`, which existed one phase early because
I3 ("a score without evidence is a bug") applies the moment any agent can
abstain):

    complexity_score  = clamp(100 - 4 x functions_over_cc10, 0, 100)      -> 30%
    modularity_score  = f(avg file length, dir depth, file count balance) -> 25%
    docs_score        = 60 x docstring_ratio + 40 x (readme_score / 100)  -> 20%
    error_handling    = clamp(100 x (try_blocks / risky_call_sites), 0, 100) -> 15%
    antipattern_score = clamp(100 - 10 x semgrep_findings, 0, 100)        -> 10%

`dir depth` and `file count balance` aren't tracked by any Phase 7 analyzer,
so `modularity_score` here uses `avg_file_length` alone — a narrower but
still evidence-backed proxy.

HARD RULE (per 04-BUILD-PLAN.md Phase 9): a criterion score is never emitted
with an empty evidence array. `criterion_score_from_agent` raises on that —
callers (namely `aggregate_evaluation`) must check `result.evidence` first
and fall back to the deterministic formula, logging an error, rather than
ever letting an evidence-less AI score reach the report.
"""

from __future__ import annotations

import structlog

from app.agents.base import AgentResult, EvidenceItem
from app.models.criterion import Criterion
from app.pipeline.static_analysis import StaticAnalysisReport

logger = structlog.get_logger("evalon")


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _modularity_score(avg_file_length: float | None) -> float:
    if avg_file_length is None:
        return 100.0
    return _clamp(100.0 - max(0.0, avg_file_length - 200.0) / 5.0)


def static_fallback_score(sa: StaticAnalysisReport) -> tuple[float, list[EvidenceItem]]:
    """The deterministic fallback score + its evidence, for a criterion whose agent abstained."""
    complexity = _clamp(100.0 - 4.0 * sa.complexity.over_threshold_count)
    modularity = _modularity_score(sa.heuristics.avg_file_length)
    docstring_ratio = sa.docstrings.docstring_ratio or 0.0
    docs = _clamp(60.0 * docstring_ratio + 40.0 * (sa.structure.readme_score / 100.0))
    risky = sa.heuristics.risky_call_site_count
    error_handling = _clamp(100.0 * sa.heuristics.try_block_count / risky) if risky > 0 else 100.0
    antipattern = _clamp(100.0 - 10.0 * sa.semgrep.findings_count)

    score = 0.30 * complexity + 0.25 * modularity + 0.20 * docs + 0.15 * error_handling + 0.10 * antipattern
    evidence = [
        EvidenceItem(
            finding=f"{sa.complexity.over_threshold_count} function(s) exceed the complexity threshold",
            impact=f"Complexity component (30% weight) scores {complexity:.0f}/100.",
        ),
        EvidenceItem(
            finding=f"Average file length is {sa.heuristics.avg_file_length or 0:.0f} lines",
            impact=f"Modularity component (25% weight) scores {modularity:.0f}/100.",
        ),
        EvidenceItem(
            finding=f"Docstring ratio {docstring_ratio:.0%}, README score {sa.structure.readme_score}/100",
            impact=f"Documentation component (20% weight) scores {docs:.0f}/100.",
        ),
        EvidenceItem(
            finding=f"{sa.heuristics.try_block_count} try block(s) across {risky} risky call site(s)",
            impact=f"Error-handling component (15% weight) scores {error_handling:.0f}/100.",
        ),
        EvidenceItem(
            finding=f"{sa.semgrep.findings_count} anti-pattern finding(s) "
            f"(semgrep {'enabled' if sa.semgrep.enabled else 'disabled'})",
            impact=f"Anti-pattern component (10% weight) scores {antipattern:.0f}/100.",
        ),
    ]
    return round(score, 3), evidence


def criterion_score_from_agent(criterion: Criterion, agent_id: str, result: AgentResult) -> dict:
    """A criterion's score when its agent produced a real result.

    Raises `ValueError` if `result.evidence` is empty — per the HARD RULE,
    this must never be called directly on an evidence-less result in
    production; `aggregate_evaluation` checks first and routes to the
    fallback instead.
    """
    if not result.evidence:
        raise ValueError(f"Agent '{agent_id}' produced a score with no evidence — refusing to emit it (I3).")
    return {
        "criterion_name": criterion.name, "agent_id": agent_id, "weight": float(criterion.weight),
        "score": result.score_raw, "evidence": [e.model_dump() for e in result.evidence],
        "top_evidence": result.top_evidence, "derivation": "ai", "confidence": result.confidence,
    }


def criterion_score_from_fallback(criterion: Criterion, agent_id: str, static_analysis: StaticAnalysisReport) -> dict:
    """A criterion's score when its agent abstained — still evidence-backed, per I3.

    `confidence=1.0` here reflects that the deterministic formula carries no
    model uncertainty, unlike an AI-derived score's self-reported confidence.
    """
    score, evidence = static_fallback_score(static_analysis)
    return {
        "criterion_name": criterion.name, "agent_id": agent_id, "weight": float(criterion.weight),
        "score": score, "evidence": [e.model_dump() for e in evidence],
        "top_evidence": [e.finding for e in evidence[:2]], "derivation": "fallback", "confidence": 1.0,
    }


def aggregate_evaluation(
    criteria_by_agent: dict[str, Criterion],
    agent_results: dict[str, AgentResult],
    static_analysis: StaticAnalysisReport,
) -> tuple[float, dict[str, dict]]:
    """Weighted sum over every judging criterion.

    An abstained agent — or one whose result somehow carries no evidence —
    falls back to the deterministic static-analysis formula, confidence-weighted
    per completed agent (each score entry carries its own `confidence`, real for
    AI-derived scores and 1.0 for the deterministic fallback).
    """
    scores: dict[str, dict] = {}
    for agent_id, criterion in criteria_by_agent.items():
        result = agent_results.get(agent_id)
        if result is not None and not result.abstained and result.evidence:
            scores[str(criterion.id)] = criterion_score_from_agent(criterion, agent_id, result)
        else:
            if result is not None and not result.abstained and not result.evidence:
                logger.error(
                    "agent_result_missing_evidence_fallback_used", agent_id=agent_id, criterion=criterion.name
                )
            scores[str(criterion.id)] = criterion_score_from_fallback(criterion, agent_id, static_analysis)
    final_score = round(sum(c["score"] * c["weight"] for c in scores.values()), 3)
    return final_score, scores


def agent_report_entry(result: AgentResult) -> dict:
    """The report's per-agent summary block — never leaks an abstained agent's placeholder score."""
    return {
        "score_raw": None if result.abstained else result.score_raw,
        "confidence": result.confidence,
        "abstained": result.abstained,
        "abstain_reason": result.abstain_reason,
        "fallback_used": result.fallback_used,
        "strengths": result.strengths,
        "weaknesses": result.weaknesses,
        "reasoning": result.reasoning,
        "top_evidence": result.top_evidence,
    }


def terminal_message(terminal_event: str, abstained_ids: list[str]) -> str:
    """A human-readable message for the terminal SSE event — never a raw exception or code."""
    if terminal_event == "completed":
        return "Evaluation complete."
    if terminal_event == "degraded":
        return f"Evaluation complete with reduced confidence — {', '.join(abstained_ids)} unavailable."
    return "Evaluation could not be completed — all evaluation agents were unavailable."
