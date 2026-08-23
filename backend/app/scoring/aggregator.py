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

Only `code_quality` has a deterministic formula behind it. `static_analysis`
sections a category depends on can be `None` (that analyzer crashed, see
`pipeline.static_analysis`) rather than a zero-value stand-in — a category
whose analyzer never ran is excluded from the weighted sum entirely, with
the remaining categories' weights redistributed back to 1.0, rather than
silently scoring the missing signal as a clean 100/100. `repo_understanding`
and `innovation` have no code-quality-shaped formula to fall back to at
all — abstaining on either routes to `neutral_fallback_score` instead, an
honestly-labeled flat score, never this formula applied out of its domain.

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

# Weights for `static_fallback_score`'s five components, per `02-ARCHITECTURE.md` §4.
# A component whose analyzer crashed is dropped from the sum and the rest are
# redistributed proportionally, so they always sum to 1.0 over whatever ran.
_CATEGORY_WEIGHTS: dict[str, float] = {
    "complexity": 0.30,
    "modularity": 0.25,
    "docs": 0.20,
    "error_handling": 0.15,
    "antipattern": 0.10,
}

# Used both when every analyzer crashed (static_fallback_score) and for any
# criterion no deterministic formula covers at all (neutral_fallback_score).
NEUTRAL_FALLBACK_SCORE = 50.0


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _modularity_score(avg_file_length: float | None) -> float:
    if avg_file_length is None:
        return 100.0
    return _clamp(100.0 - max(0.0, avg_file_length - 200.0) / 5.0)


def static_fallback_score(sa: StaticAnalysisReport) -> tuple[float, list[EvidenceItem]]:
    """The deterministic code-quality fallback score + evidence, for `code_quality` when its agent abstained.

    Each of the 5 weighted components requires its analyzer section(s) to
    have actually run. A component whose analyzer crashed (`None`, distinct
    from "ran and legitimately found nothing") is excluded from the weighted
    sum and its remaining peers' weights are redistributed to cover the
    difference — never scored as if the missing signal were clean. If every
    analyzer crashed, returns the same neutral flat score `neutral_fallback_score`
    uses, clearly labeled as such.
    """
    components: dict[str, float] = {}
    findings: list[EvidenceItem] = []
    failures: list[EvidenceItem] = []

    if sa.complexity is not None:
        components["complexity"] = _clamp(100.0 - 4.0 * sa.complexity.over_threshold_count)
        findings.append(EvidenceItem(
            finding=f"{sa.complexity.over_threshold_count} function(s) exceed the complexity threshold",
            impact=f"Complexity component (30% weight) scores {components['complexity']:.0f}/100.",
        ))
    else:
        failures.append(EvidenceItem(
            finding="Complexity analysis failed and was skipped for this repository.",
            impact="Complexity component excluded from the fallback score; remaining weights redistributed.",
        ))

    if sa.heuristics is not None:
        components["modularity"] = _modularity_score(sa.heuristics.avg_file_length)
        findings.append(EvidenceItem(
            finding=f"Average file length is {sa.heuristics.avg_file_length or 0:.0f} lines",
            impact=f"Modularity component (25% weight) scores {components['modularity']:.0f}/100.",
        ))
        risky = sa.heuristics.risky_call_site_count
        components["error_handling"] = _clamp(100.0 * sa.heuristics.try_block_count / risky) if risky > 0 else 100.0
        findings.append(EvidenceItem(
            finding=f"{sa.heuristics.try_block_count} try block(s) across {risky} risky call site(s)",
            impact=f"Error-handling component (15% weight) scores {components['error_handling']:.0f}/100.",
        ))
    else:
        failures.append(EvidenceItem(
            finding="Heuristic analysis failed and was skipped for this repository.",
            impact="Modularity and error-handling components excluded; remaining weights redistributed.",
        ))

    if sa.docstrings is not None and sa.structure is not None:
        docstring_ratio = sa.docstrings.docstring_ratio or 0.0
        components["docs"] = _clamp(60.0 * docstring_ratio + 40.0 * (sa.structure.readme_score / 100.0))
        findings.append(EvidenceItem(
            finding=f"Docstring ratio {docstring_ratio:.0%}, README score {sa.structure.readme_score}/100",
            impact=f"Documentation component (20% weight) scores {components['docs']:.0f}/100.",
        ))
    else:
        failures.append(EvidenceItem(
            finding="Docstring or structure analysis failed and was skipped for this repository.",
            impact="Documentation component excluded from the fallback score; remaining weights redistributed.",
        ))

    if sa.semgrep is not None:
        components["antipattern"] = _clamp(100.0 - 10.0 * sa.semgrep.findings_count)
        findings.append(EvidenceItem(
            finding=f"{sa.semgrep.findings_count} anti-pattern finding(s) "
            f"(semgrep {'enabled' if sa.semgrep.enabled else 'disabled'})",
            impact=f"Anti-pattern component (10% weight) scores {components['antipattern']:.0f}/100.",
        ))
    else:
        failures.append(EvidenceItem(
            finding="Semgrep analysis failed and was skipped for this repository.",
            impact="Anti-pattern component excluded from the fallback score; remaining weights redistributed.",
        ))

    if not components:
        # top_evidence/<Verdict> need at least 2 evidence items to slice from
        # (frontend rule) even in this all-failed case — `components` empty
        # means all 4 category checks above failed, so `failures` always has
        # exactly 4 entries here, never fewer than 2.
        return NEUTRAL_FALLBACK_SCORE, failures

    total_weight = sum(_CATEGORY_WEIGHTS[name] for name in components)
    score = sum(components[name] * _CATEGORY_WEIGHTS[name] for name in components) / total_weight
    return round(score, 3), findings + failures


def neutral_fallback_score(criterion_label: str) -> tuple[float, list[EvidenceItem]]:
    """The fallback for a criterion no deterministic formula measures (`repo_understanding`, `innovation`).

    Static analysis only measures code-quality-shaped signal (complexity,
    structure, docs, error handling, anti-patterns) — applying that formula
    to "problem originality" or "clarity of project understanding" would be
    a domain mismatch dressed up as a real score. A clearly-labeled flat 50
    is more honest than a plausible-looking number with nothing behind it.

    Always returns exactly 2 evidence items — `top_evidence`/`<Verdict>`'s
    evidence prop is a 2-tuple by design (frontend rule), so even a neutral
    fallback must fill both slots, not just the one genuine finding.
    """
    return NEUTRAL_FALLBACK_SCORE, [
        EvidenceItem(
            finding=f"No deterministic tool measures '{criterion_label}'.",
            impact=f"A neutral score of {NEUTRAL_FALLBACK_SCORE:.0f}/100 was used "
            "because the evaluating agent was unavailable.",
        ),
        EvidenceItem(
            finding="This score carries no model confidence and reflects no observed evidence either way.",
            impact="Treat it as a placeholder, not a judgment of the submission.",
        ),
    ]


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

    Only `code_quality` has a deterministic static-analysis formula behind
    it (`static_fallback_score`); every other criterion — `repo_understanding`,
    `innovation`, or any future non-code criterion — routes to
    `neutral_fallback_score` instead, since applying the code-quality
    formula to a criterion it has no relationship to would be a domain
    mismatch dressed up as a real score.

    `confidence=1.0` here reflects that the deterministic formula carries no
    model uncertainty, unlike an AI-derived score's self-reported confidence.
    """
    if agent_id == "code_quality":
        score, evidence = static_fallback_score(static_analysis)
    else:
        score, evidence = neutral_fallback_score(criterion.name)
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
