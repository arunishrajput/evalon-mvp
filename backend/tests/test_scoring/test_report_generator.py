"""Tests for `app/scoring/report_generator.py`: degraded status rules and the §5.3 shape."""

from __future__ import annotations

import uuid
from decimal import Decimal

from app.agents.base import AgentResult, EvidenceItem
from app.models.criterion import Criterion
from app.scoring.aggregator import aggregate_evaluation
from app.scoring.report_generator import generate_report
from tests.test_scoring.conftest import make_static_analysis_report


def _criterion(name: str, agent_id: str) -> Criterion:
    return Criterion(id=uuid.uuid4(), hackathon_id=uuid.uuid4(), name=name, weight=Decimal("1.000"), agent_id=agent_id)


def _ai_result(agent_id: str) -> AgentResult:
    return AgentResult(
        agent_id=agent_id, score_raw=80.0, confidence=0.8,
        evidence=[EvidenceItem(finding="f", impact="i")], top_evidence=["f", "f2"],
        strengths=["s"], weaknesses=["w"], reasoning="reasoning text",
    )


def _build(criteria: dict, results: dict, *, degraded: bool, abstained_ids: list[str]) -> dict:
    final_score, criterion_scores = aggregate_evaluation(criteria, results, make_static_analysis_report())
    return generate_report(
        final_score=final_score, criterion_scores=criterion_scores, agent_results=results,
        criteria_by_agent=criteria, tech_stack=["Python"], project_type="cli",
        comparative_result=None, degraded=degraded, abstained_ids=abstained_ids,
    )


def test_non_degraded_report_has_no_explanation() -> None:
    criteria = {"code_quality": _criterion("Code Quality", "code_quality")}
    report = _build(criteria, {"code_quality": _ai_result("code_quality")}, degraded=False, abstained_ids=[])
    assert report["degraded"] is False
    assert report["degraded_explanation"] is None


def test_degraded_report_names_the_abstained_agent() -> None:
    criteria = {
        "code_quality": _criterion("Code Quality", "code_quality"),
        "innovation": _criterion("Innovation", "innovation"),
    }
    results = {"code_quality": _ai_result("code_quality")}  # innovation never ran
    report = _build(criteria, results, degraded=True, abstained_ids=["innovation"])

    assert report["degraded"] is True
    assert "innovation" in report["degraded_explanation"]
    assert report["scores"]["overall"] is not None


def test_every_by_criterion_entry_has_evidence_backed_top_evidence() -> None:
    """I3, at the report level: every criterion (AI or fallback) carries exactly-two top_evidence."""
    criteria = {
        "code_quality": _criterion("Code Quality", "code_quality"),
        "innovation": _criterion("Innovation", "innovation"),
    }
    results = {"code_quality": _ai_result("code_quality")}
    report = _build(criteria, results, degraded=True, abstained_ids=["innovation"])
    for entry in report["scores"]["by_criterion"]:
        assert len(entry["top_evidence"]) == 2
        assert all(entry["top_evidence"])


def test_scores_overall_is_never_null_even_fully_abstained() -> None:
    criteria = {"code_quality": _criterion("Code Quality", "code_quality")}
    report = _build(criteria, {}, degraded=True, abstained_ids=["code_quality"])
    assert report["scores"]["overall"] is not None
    assert report["scores"]["overall"] > 0


def test_agent_results_mirror_shape_includes_evidence() -> None:
    criteria = {"code_quality": _criterion("Code Quality", "code_quality")}
    report = _build(criteria, {"code_quality": _ai_result("code_quality")}, degraded=False, abstained_ids=[])
    row = report["agent_results"][0]
    assert row["agent_id"] == "code_quality"
    assert row["evidence"]
    assert row["derivation"] == "ai"
