"""Tests for `InnovationAgent._build_prompt`'s code-sample grounding.

Before this fix, the innovation agent only ever saw the chained
`repo_understanding` summary — never `repo_context.code_samples` — so its
evidence could never cite a real file (`file_ref` was always `null`). These
tests confirm the rendered prompt actually carries the code samples through,
without re-testing `safe_evaluate`'s resilience machinery (covered by
`test_base.py`) or the full pipeline (covered by `test_orchestration.py`).
"""

from __future__ import annotations

from app.agents.innovation import InnovationAgent
from app.config import get_settings
from app.pipeline.context_builder import CodeSample
from tests.test_agents.conftest import make_repo_context

_UNDERSTANDING = {
    "project_goals": "A demo project.",
    "target_audience": "Developers.",
    "technical_approach": "REST API.",
    "architecture_pattern": "MVC.",
    "key_technologies": ["Python"],
    "demo_maturity": "demo-ready",
}


def _agent() -> InnovationAgent:
    return InnovationAgent(llm_provider=None, settings=get_settings())  # type: ignore[arg-type]


def test_prompt_includes_code_samples_when_present() -> None:
    sample = CodeSample(
        relative_path="app/core/engine.py", language="Python",
        content="def run_pipeline():\n    return score()", line_count=2, truncated=False,
    )
    repo_context = make_repo_context(code_samples=[sample])
    _, prompt = _agent()._build_prompt(repo_context, understanding=_UNDERSTANDING)
    assert "app/core/engine.py" in prompt
    assert "def run_pipeline():" in prompt


def test_prompt_states_no_samples_available_when_empty() -> None:
    repo_context = make_repo_context(code_samples=[])
    _, prompt = _agent()._build_prompt(repo_context, understanding=_UNDERSTANDING)
    assert "No representative code samples were available" in prompt


def test_prompt_instructs_file_ref_grounding() -> None:
    """The prompt must tell the model it can (and should) ground findings in
    real files, not just the abstracted project-understanding summary."""
    repo_context = make_repo_context(code_samples=[])
    _, prompt = _agent()._build_prompt(repo_context, understanding=_UNDERSTANDING)
    assert "file_ref" in prompt
