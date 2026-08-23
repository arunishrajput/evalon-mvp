"""Agent 3: evaluates originality and technical sophistication, using Agent 1's understanding as input."""

from __future__ import annotations

from app.agents.base import AgentResult, BaseEvaluator, EvidenceItem, render_prompt
from app.pipeline.context_builder import RepoContext

_SYSTEM_PROMPT = (
    "You are a senior engineer judging hackathon submissions for originality and technical "
    "sophistication. You are calibrated and skeptical of hype — most submissions are competent "
    "but unremarkable, and your scores should reflect that."
)

# Used when repo_understanding abstained — innovation still runs, on thinner input,
# rather than being skipped outright.
_FALLBACK_UNDERSTANDING = {
    "project_goals": "Unknown — repository understanding was unavailable for this evaluation.",
    "target_audience": "Unknown.",
    "technical_approach": "Unknown.",
    "architecture_pattern": "Unknown.",
    "key_technologies": [],
    "demo_maturity": "unknown",
}


class InnovationAgent(BaseEvaluator):
    """Judges problem originality, solution creativity, technical sophistication, and execution."""

    agent_id = "innovation"

    def _build_prompt(self, repo_context: RepoContext, **kwargs) -> tuple[str, str]:
        understanding: dict = kwargs.get("understanding") or _FALLBACK_UNDERSTANDING
        hackathon_problem_statement: str | None = kwargs.get("hackathon_problem_statement")
        prompt = render_prompt(
            "innovation.j2",
            project_goals=understanding["project_goals"],
            target_audience=understanding["target_audience"],
            technical_approach=understanding["technical_approach"],
            architecture_pattern=understanding["architecture_pattern"],
            key_technologies=understanding["key_technologies"],
            demo_maturity=understanding["demo_maturity"],
            tech_stack=repo_context.tech_stack,
            hackathon_problem_statement=hackathon_problem_statement,
            code_samples=repo_context.code_samples,
        )
        return _SYSTEM_PROMPT, prompt

    def _parse_result(self, data: dict) -> AgentResult:
        evidence = [EvidenceItem(**item) for item in data["evidence"]]
        return AgentResult(
            agent_id=self.agent_id,
            score_raw=float(data["score_raw"]),
            confidence=float(data["confidence"]),
            evidence=evidence,
            top_evidence=list(data["top_evidence"]),
            strengths=list(data["strengths"]),
            weaknesses=list(data["weaknesses"]),
            reasoning=str(data["reasoning"]),
        )
