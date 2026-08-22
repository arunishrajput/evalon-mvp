"""Agent 2: interprets static-analysis measurements and code samples into a quality assessment."""

from __future__ import annotations

from app.agents.base import AgentResult, BaseEvaluator, EvidenceItem, render_prompt
from app.pipeline.context_builder import RepoContext

_SYSTEM_PROMPT = (
    "You are a precise, evidence-driven code quality reviewer. You interpret static analysis "
    "output into human language; you never invent findings that aren't present in that output."
)


class CodeQualityAgent(BaseEvaluator):
    """Weighs radon/heuristics/structure/secrets/semgrep output into a single quality score."""

    agent_id = "code_quality"

    def _build_prompt(self, repo_context: RepoContext, **kwargs) -> tuple[str, str]:
        sa = repo_context.static_analysis
        prompt = render_prompt(
            "code_quality.j2",
            complexity=sa.complexity,
            docstrings=sa.docstrings,
            heuristics=sa.heuristics,
            structure=sa.structure,
            secrets=sa.secrets,
            semgrep=sa.semgrep,
            analyzer_notes=sa.analyzer_notes,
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
