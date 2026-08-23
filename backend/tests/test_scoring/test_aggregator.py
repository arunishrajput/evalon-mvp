"""Tests for `app/scoring/aggregator.py`: weighted math, fallback exactness, and the
HARD RULE that a criterion score is never emitted with empty evidence.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.agents.base import AgentResult, EvidenceItem
from app.models.criterion import Criterion
from app.pipeline.analyzers.heuristics import HeuristicReport
from app.scoring.aggregator import (
    NEUTRAL_FALLBACK_SCORE,
    aggregate_evaluation,
    agent_report_entry,
    criterion_score_from_agent,
    criterion_score_from_fallback,
    neutral_fallback_score,
    static_fallback_score,
    terminal_message,
)
from tests.test_scoring.conftest import make_static_analysis_report


def _criterion(name: str, weight: str, agent_id: str) -> Criterion:
    return Criterion(id=uuid.uuid4(), hackathon_id=uuid.uuid4(), name=name, weight=Decimal(weight), agent_id=agent_id)


def _ai_result(agent_id: str, score: float) -> AgentResult:
    return AgentResult(
        agent_id=agent_id, score_raw=score, confidence=0.8,
        evidence=[EvidenceItem(finding="f", impact="i")], top_evidence=["f", "f2"],
        strengths=["s"], weaknesses=["w"], reasoning="r",
    )


def test_aggregate_evaluation_weighted_math_hand_computed() -> None:
    """Two AI-scored criteria: final_score is the exact weighted sum, hand-computed."""
    criteria = {
        "code_quality": _criterion("Code Quality", "0.600", "code_quality"),
        "innovation": _criterion("Innovation", "0.400", "innovation"),
    }
    results = {"code_quality": _ai_result("code_quality", 80.0), "innovation": _ai_result("innovation", 50.0)}
    final_score, scores = aggregate_evaluation(criteria, results, make_static_analysis_report())

    assert final_score == pytest.approx(0.6 * 80.0 + 0.4 * 50.0)  # 68.0
    assert scores[str(criteria["code_quality"].id)]["derivation"] == "ai"
    assert scores[str(criteria["innovation"].id)]["derivation"] == "ai"


def test_aggregate_evaluation_abstained_agent_uses_fallback() -> None:
    criteria = {"code_quality": _criterion("Code Quality", "1.000", "code_quality")}
    results = {"code_quality": AgentResult.abstain("code_quality", "timed out", fallback_used=True)}
    sa = make_static_analysis_report()
    final_score, scores = aggregate_evaluation(criteria, results, sa)

    expected_score, _ = static_fallback_score(sa)
    assert final_score == pytest.approx(expected_score)
    entry = scores[str(criteria["code_quality"].id)]
    assert entry["derivation"] == "fallback"
    assert entry["evidence"]  # I3: never empty
    assert entry["score"] != 50.0  # never the AgentResult.abstain() placeholder


def test_aggregate_evaluation_missing_agent_uses_fallback() -> None:
    """No result at all for a mapped criterion (agent never ran) — same fallback path as abstention."""
    criteria = {"innovation": _criterion("Innovation", "1.000", "innovation")}
    final_score, scores = aggregate_evaluation(criteria, {}, make_static_analysis_report())
    assert scores[str(criteria["innovation"].id)]["derivation"] == "fallback"
    assert final_score > 0


def test_static_fallback_score_exactness() -> None:
    """The formula, hand-computed against a known `StaticAnalysisReport`."""
    sa = make_static_analysis_report()
    # complexity: over_threshold_count=1 -> 100 - 4*1 = 96
    # modularity: avg_file_length=120.0 -> 100 - max(0, 120-200)/5 = 100 (no excess)
    # docs: docstring_ratio=0.7, readme_score=80 -> 60*0.7 + 40*0.8 = 42 + 32 = 74
    # error_handling: try=4, risky=5 -> 100*4/5 = 80
    # antipattern: semgrep findings=0 -> 100
    expected = 0.30 * 96.0 + 0.25 * 100.0 + 0.20 * 74.0 + 0.15 * 80.0 + 0.10 * 100.0
    score, evidence = static_fallback_score(sa)
    assert score == pytest.approx(expected, abs=0.001)
    assert len(evidence) == 5
    assert all(e.finding for e in evidence)


def test_static_fallback_score_zero_risky_call_sites_full_marks() -> None:
    """No risky call sites at all -> error_handling defaults to 100 (never a ZeroDivisionError)."""
    sa = make_static_analysis_report(
        heuristics=HeuristicReport(
            files_analyzed=5, avg_file_length=120.0, try_block_count=0, risky_call_site_count=0, evidence="ok"
        )
    )
    score, _ = static_fallback_score(sa)
    assert score > 0  # completed without raising


def test_static_fallback_score_excludes_crashed_analyzer_never_scores_it_100() -> None:
    """A crashed analyzer's component must be excluded from the weighted sum,
    not scored as if it were clean — the exact bug this fix closes."""
    sa = make_static_analysis_report(complexity=None)
    score, evidence = static_fallback_score(sa)

    # Hand-computed: with complexity excluded, remaining weights (.25 modularity,
    # .20 docs, .15 error_handling, .10 antipattern) redistribute over 0.70 total.
    # modularity=100, docs=74, error_handling=80, antipattern=100 (see
    # test_static_fallback_score_exactness for each component's derivation).
    expected = (100.0 * 0.25 + 74.0 * 0.20 + 80.0 * 0.15 + 100.0 * 0.10) / 0.70
    assert score == pytest.approx(expected, abs=0.001)

    # Regression guard: the old (buggy) behavior silently substituted a
    # zero-value ComplexityReport and would have produced 91.8 here — a
    # measurably different, silently-inflated number.
    buggy_old_score = 0.30 * 100.0 + 0.25 * 100.0 + 0.20 * 74.0 + 0.15 * 80.0 + 0.10 * 100.0
    assert score != pytest.approx(buggy_old_score, abs=0.001)

    failure_notes = [e for e in evidence if "failed" in e.finding.lower()]
    assert len(failure_notes) == 1
    assert "complexity" in failure_notes[0].finding.lower()


def test_static_fallback_score_all_analyzers_failed_returns_neutral() -> None:
    sa = make_static_analysis_report(
        complexity=None, docstrings=None, heuristics=None, structure=None, secrets=None, semgrep=None
    )
    score, evidence = static_fallback_score(sa)
    assert score == NEUTRAL_FALLBACK_SCORE
    # top_evidence/<Verdict> need at least 2 evidence items to slice from
    # (frontend rule) — every category failed here, so all 4 are failure notes.
    assert len(evidence) >= 2
    assert all("failed" in e.finding.lower() for e in evidence)


def test_neutral_fallback_score_is_flat_and_labeled() -> None:
    score, evidence = neutral_fallback_score("Innovation")
    assert score == NEUTRAL_FALLBACK_SCORE
    assert len(evidence) == 2  # top_evidence/<Verdict> need exactly 2 (frontend rule)
    assert "Innovation" in evidence[0].finding
    assert "no deterministic tool" in evidence[0].finding.lower()


def test_criterion_score_from_fallback_routes_non_code_quality_to_neutral() -> None:
    """An abstained `innovation`/`repo_understanding` agent must NOT get the
    code-quality-flavored formula — that would be a domain mismatch dressed
    up as a real score."""
    criterion = _criterion("Innovation", "1.000", "innovation")
    sa = make_static_analysis_report()  # a report that WOULD yield ~91.8 under the code-quality formula
    entry = criterion_score_from_fallback(criterion, "innovation", sa)
    assert entry["score"] == NEUTRAL_FALLBACK_SCORE
    assert entry["derivation"] == "fallback"
    assert "no deterministic tool" in entry["evidence"][0]["finding"].lower()


def test_aggregate_evaluation_abstained_innovation_uses_neutral_not_code_quality_formula() -> None:
    """End-to-end through `aggregate_evaluation`: an abstained non-code-quality
    agent's fallback score must be the neutral 50, not the code-quality formula's
    ~91.8 for this same static analysis report."""
    criteria = {"innovation": _criterion("Innovation", "1.000", "innovation")}
    results = {"innovation": AgentResult.abstain("innovation", "timed out", fallback_used=True)}
    final_score, scores = aggregate_evaluation(criteria, results, make_static_analysis_report())
    assert final_score == pytest.approx(NEUTRAL_FALLBACK_SCORE)
    assert scores[str(criteria["innovation"].id)]["score"] == NEUTRAL_FALLBACK_SCORE


def test_criterion_score_from_agent_raises_on_empty_evidence() -> None:
    """HARD RULE: raise in tests when a real agent score has no evidence."""
    criterion = _criterion("Code Quality", "1.000", "code_quality")
    result = AgentResult(
        agent_id="code_quality", score_raw=80.0, confidence=0.8, evidence=[], top_evidence=[],
        strengths=[], weaknesses=[], reasoning="r",
    )
    with pytest.raises(ValueError, match="no evidence"):
        criterion_score_from_agent(criterion, "code_quality", result)


def test_aggregate_evaluation_synthesizes_fallback_for_evidence_less_result() -> None:
    """In production, a real (non-abstained) result with empty evidence still yields a
    fallback score rather than raising or emitting evidence-less output (I3)."""
    criteria = {"code_quality": _criterion("Code Quality", "1.000", "code_quality")}
    evidence_less = AgentResult(
        agent_id="code_quality", score_raw=80.0, confidence=0.8, evidence=[], top_evidence=[],
        strengths=[], weaknesses=[], reasoning="r",
    )
    final_score, scores = aggregate_evaluation(criteria, {"code_quality": evidence_less}, make_static_analysis_report())
    entry = scores[str(criteria["code_quality"].id)]
    assert entry["derivation"] == "fallback"
    assert entry["evidence"]
    assert final_score > 0


def test_criterion_score_from_fallback_confidence_is_one() -> None:
    criterion = _criterion("Code Quality", "1.000", "code_quality")
    entry = criterion_score_from_fallback(criterion, "code_quality", make_static_analysis_report())
    assert entry["confidence"] == 1.0
    assert len(entry["top_evidence"]) == 2


def test_agent_report_entry_hides_abstained_placeholder_score() -> None:
    result = AgentResult.abstain("code_quality", "timed out")
    entry = agent_report_entry(result)
    assert entry["score_raw"] is None  # never leaks the 50.0 placeholder
    assert entry["abstained"] is True


@pytest.mark.parametrize(
    ("event", "expected_fragment"),
    [
        ("completed", "complete"),
        ("degraded", "reduced confidence"),
        ("failed", "unavailable"),
    ],
)
def test_terminal_message_never_exposes_internals(event: str, expected_fragment: str) -> None:
    message = terminal_message(event, ["code_quality"])
    assert expected_fragment in message
    assert "Traceback" not in message and "Exception" not in message
