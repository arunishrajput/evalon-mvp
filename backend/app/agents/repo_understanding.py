"""Agent 1: understands what the project IS, before any quality or innovation judgment."""

from __future__ import annotations

from app.agents.base import AgentResult, BaseEvaluator, EvidenceItem, render_prompt
from app.pipeline.context_builder import RepoContext

_SYSTEM_PROMPT = (
    "You are a precise, evidence-driven software analyst. You only describe what is "
    "directly observable in the material you are given."
)


class RepoUnderstandingAgent(BaseEvaluator):
    """Extracts structured project understanding from README, file tree, and dependencies."""

    agent_id = "repo_understanding"

    def _build_prompt(self, repo_context: RepoContext, **kwargs) -> tuple[str, str]:
        prompt = render_prompt(
            "repo_understanding.j2",
            project_type=repo_context.project_type,
            tech_stack=repo_context.tech_stack,
            file_tree_summary=repo_context.file_tree_summary,
            language_breakdown=repo_context.language_breakdown,
            dependencies=repo_context.dependencies,
            readme_content=repo_context.readme_content,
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
            structured_data={
                "project_goals": data["project_goals"],
                "target_audience": data["target_audience"],
                "technical_approach": data["technical_approach"],
                "architecture_pattern": data["architecture_pattern"],
                "key_technologies": list(data["key_technologies"]),
                "demo_maturity": data["demo_maturity"],
            },
        )
