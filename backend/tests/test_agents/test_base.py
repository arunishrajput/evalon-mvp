"""Tests for `BaseEvaluator.safe_evaluate` — the resilience guarantee every agent shares.

Uses a scripted fake provider (not `FakeLLMProvider`, which always returns valid
JSON) so each failure mode — malformed JSON, timeout, lock unavailability,
an arbitrary exception — can be forced deterministically.
"""

from __future__ import annotations

import json

from app.agents.base import AgentResult, BaseEvaluator
from app.config import get_settings
from app.core.exceptions import ModelUnavailableError
from tests.test_agents.conftest import make_repo_context

_VALID_JSON = json.dumps({"score_raw": 72, "confidence": 0.8, "top_evidence": ["a", "b"]})


class _DummyAgent(BaseEvaluator):
    """A minimal concrete evaluator, just enough to drive `safe_evaluate`."""

    agent_id = "dummy"

    def _build_prompt(self, repo_context, **kwargs) -> tuple[str, str]:
        return "system", "prompt"

    def _parse_result(self, data: dict) -> AgentResult:
        return AgentResult(
            agent_id=self.agent_id,
            score_raw=float(data["score_raw"]),
            confidence=float(data["confidence"]),
            evidence=[],
            top_evidence=list(data["top_evidence"]),
            strengths=[],
            weaknesses=[],
            reasoning="ok",
        )


class _ScriptedProvider:
    """Returns or raises one scripted behavior per call to `generate`, in order."""

    def __init__(self, behaviors: list) -> None:
        self._behaviors = list(behaviors)
        self.calls = 0

    async def generate(self, prompt: str, system: str = "", json_mode: bool = True, timeout: float = 90) -> str:
        self.calls += 1
        behavior = self._behaviors.pop(0)
        if isinstance(behavior, BaseException):
            raise behavior
        return behavior

    async def embed(self, text: str) -> list[float]:
        raise NotImplementedError


def _agent(behaviors: list) -> tuple[_DummyAgent, _ScriptedProvider]:
    provider = _ScriptedProvider(behaviors)
    return _DummyAgent(provider, get_settings()), provider


async def test_valid_response_produces_a_real_result() -> None:
    agent, provider = _agent([_VALID_JSON])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 1
    assert result.abstained is False
    assert result.score_raw == 72.0
    assert result.top_evidence == ["a", "b"]


async def test_malformed_json_retries_once_then_succeeds() -> None:
    agent, provider = _agent(["not json at all", _VALID_JSON])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 2
    assert result.abstained is False
    assert result.score_raw == 72.0


async def test_malformed_json_twice_abstains() -> None:
    agent, provider = _agent(["not json", "still not json"])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 2
    assert result.abstained is True
    assert result.fallback_used is True
    assert result.score_raw == 50.0  # the documented placeholder — never a real score
    assert result.evidence == []


async def test_timeout_abstains_without_a_retry() -> None:
    agent, provider = _agent([TimeoutError("model took too long")])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 1
    assert result.abstained is True
    assert "timed out" in result.abstain_reason.lower()


async def test_model_unavailable_abstains() -> None:
    agent, provider = _agent([ModelUnavailableError("The evaluation model is currently busy.")])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 1
    assert result.abstained is True
    assert result.abstain_reason == "The evaluation model is currently busy."


async def test_arbitrary_exception_abstains() -> None:
    """A deliberate, unexpected `raise` — proves no exception escapes an agent, period."""
    agent, provider = _agent([RuntimeError("deliberate failure injected by this test")])
    result = await agent.safe_evaluate(make_repo_context())
    assert provider.calls == 1
    assert result.abstained is True
    assert "deliberate failure injected by this test" in result.abstain_reason
