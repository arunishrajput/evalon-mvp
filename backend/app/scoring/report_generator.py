"""Assembles the full evaluation report per `02-ARCHITECTURE.md` §5.3.

Every narrative field here is either an already-generated agent output
(`AgentResult.reasoning`/`strengths`/`weaknesses`, produced by the LLM during
Phase 8's agent nodes) assembled deterministically, or a template filled from
observed data (scores, evidence, static analysis facts) — never a new LLM
call. That keeps P1 ("scores are computed from structured tool output, never
generated as numbers by an LLM") intact one layer up: this module invents no
numbers, it only arranges ones the aggregator already computed.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.agents.base import AgentResult
from app.agents.comparative import ComparativeResult
from app.core.model_queue import EMBEDDING_MODEL, INFERENCE_MODEL
from app.models.criterion import Criterion
from app.scoring.aggregator import agent_report_entry

_PRIORITY_HIGH_BELOW = 50.0
_PRIORITY_MEDIUM_BELOW = 75.0
_MAX_RECOMMENDATIONS = 3


def _priority_for_score(score: float) -> str:
    if score < _PRIORITY_HIGH_BELOW:
        return "high"
    if score < _PRIORITY_MEDIUM_BELOW:
        return "medium"
    return "low"


def _build_by_criterion(criterion_scores: dict[str, dict]) -> list[dict]:
    return [
        {
            "criterion": entry["criterion_name"], "score": entry["score"], "weight": entry["weight"],
            "derivation": entry["derivation"], "top_evidence": entry["top_evidence"],
        }
        for entry in criterion_scores.values()
    ]


def _build_agent_results(
    criteria_by_agent: dict[str, Criterion], agent_results: dict[str, AgentResult], criterion_scores: dict[str, dict]
) -> list[dict]:
    rows = []
    for agent_id, criterion in criteria_by_agent.items():
        result = agent_results.get(agent_id)
        score_entry = criterion_scores[str(criterion.id)]
        base = agent_report_entry(result) if result is not None else agent_report_entry(
            AgentResult.abstain(agent_id, "This agent did not run for this evaluation.")
        )
        rows.append({
            "agent_id": agent_id, "criterion": criterion.name,
            "evidence": score_entry["evidence"], "derivation": score_entry["derivation"], **base,
        })
    return rows


def _collect(agent_results: dict[str, AgentResult], field: str) -> list[str]:
    items: list[str] = []
    for result in agent_results.values():
        if result.abstained:
            continue
        for item in getattr(result, field):
            if item not in items:
                items.append(item)
    return items


def _build_summary(overall: float, project_type: str | None, degraded: bool, abstained_ids: list[str]) -> str:
    kind = project_type or "software"
    sentence1 = f"This {kind} submission scored {overall:.1f}/100 overall."
    if degraded:
        sentence2 = f"Evaluation ran with reduced confidence — {', '.join(abstained_ids)} unavailable for this run."
    else:
        sentence2 = "All evaluation agents completed successfully."
    return f"{sentence1} {sentence2}"


def _build_overall_assessment(agent_results: dict[str, AgentResult]) -> str:
    paragraphs = []
    for agent_id in ("repo_understanding", "code_quality", "innovation"):
        result = agent_results.get(agent_id)
        if result is None or result.abstained:
            reason = result.abstain_reason if result is not None else "did not run"
            paragraphs.append(
                f"The {agent_id.replace('_', ' ')} agent was unavailable for this run ({reason}); "
                "its criterion score was instead computed from static analysis alone."
            )
        else:
            paragraphs.append(result.reasoning)
    return "\n\n".join(paragraphs)


def _build_architecture_notes(agent_results: dict[str, AgentResult]) -> str:
    repo_understanding = agent_results.get("repo_understanding")
    if repo_understanding is None or repo_understanding.abstained or not repo_understanding.structured_data:
        return (
            "Architecture could not be determined for this run — the project understanding "
            "agent was unavailable, and static analysis alone does not identify architecture."
        )
    data = repo_understanding.structured_data
    return (
        f"Detected architecture pattern: {data.get('architecture_pattern', 'unknown')}. "
        f"{data.get('technical_approach', '')}"
    ).strip()


def _build_recommendations(by_criterion: list[dict]) -> list[dict]:
    lowest = sorted(by_criterion, key=lambda c: c["score"])[:_MAX_RECOMMENDATIONS]
    return [
        {
            "priority": _priority_for_score(c["score"]),
            "recommendation": f"Improve {c['criterion'].lower()}",
            "rationale": c["top_evidence"][0] if c["top_evidence"] else "See the criterion's evidence for detail.",
        }
        for c in lowest
    ]


def generate_report(
    *,
    final_score: float,
    criterion_scores: dict[str, dict],
    agent_results: dict[str, AgentResult],
    criteria_by_agent: dict[str, Criterion],
    tech_stack: list[str],
    project_type: str | None,
    comparative_result: ComparativeResult | None,
    degraded: bool,
    abstained_ids: list[str],
) -> dict:
    """Build the full report dict per `02-ARCHITECTURE.md` §5.3."""
    by_criterion = _build_by_criterion(criterion_scores)
    degraded_explanation = (
        f"This evaluation is degraded — {', '.join(abstained_ids)} could not complete, so those criteria were "
        "scored from static analysis alone instead of AI review." if degraded else None
    )
    return {
        "summary": _build_summary(final_score, project_type, degraded, abstained_ids),
        "degraded": degraded,
        "degraded_explanation": degraded_explanation,
        "overall_assessment": _build_overall_assessment(agent_results),
        "tech_stack": tech_stack,
        "project_type": project_type,
        "scores": {"overall": final_score, "by_criterion": by_criterion},
        "strengths": _collect(agent_results, "strengths"),
        "weaknesses": _collect(agent_results, "weaknesses"),
        "recommendations": _build_recommendations(by_criterion),
        "architecture_notes": _build_architecture_notes(agent_results),
        "agent_results": _build_agent_results(criteria_by_agent, agent_results, criterion_scores),
        "comparative": comparative_result.model_dump() if comparative_result is not None else None,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_versions": {"inference": INFERENCE_MODEL, "embedding": EMBEDDING_MODEL},
    }
