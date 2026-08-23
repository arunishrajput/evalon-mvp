"""Shared agent result type and the resilience wrapper every evaluator subclasses.

`BaseEvaluator.safe_evaluate()` is the load-bearing guarantee of Phase 8: it
returns an `AgentResult` on every possible path — a clean result, a retried
result, or an abstention — and never raises. No caller of `safe_evaluate()`
needs its own try/except for agent failure modes.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import jinja2
import structlog
from pydantic import BaseModel, Field, ValidationError

from app.agents.llm_provider import LLMProviderProtocol
from app.config import Settings
from app.core.exceptions import ModelUnavailableError
from app.pipeline.context_builder import RepoContext

logger = structlog.get_logger("evalon")

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_jinja_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(_PROMPTS_DIR), autoescape=False, trim_blocks=True, lstrip_blocks=True
)


def render_prompt(template_name: str, **context: Any) -> str:
    """Render a Jinja2 prompt template from `app/agents/prompts/`."""
    return _jinja_env.get_template(template_name).render(**context)

_RETRY_NUDGE = (
    "\n\nYour previous response was not valid JSON matching the schema above. "
    "Return valid JSON only — no prose, no markdown fences, no explanation outside the JSON object."
)

# Exceptions that mean "the model responded, but the response was unusable" —
# worth exactly one retry with a stricter nudge, per the build plan.
_INVALID_RESPONSE_ERRORS = (json.JSONDecodeError, ValidationError, KeyError, ValueError, TypeError)


class EvidenceItem(BaseModel):
    """One concrete, inspectable observation backing a score."""

    finding: str
    impact: str
    file_ref: str | None = None


class AgentResult(BaseModel):
    """The uniform output of every specialized evaluator agent.

    `score_raw`/`confidence` are range-constrained so a malformed LLM
    response (e.g. `score_raw: 500`) fails Pydantic validation inside
    `_parse_result` and surfaces as `ValidationError` — already one of
    `_INVALID_RESPONSE_ERRORS` above, so `safe_evaluate`'s existing
    retry-then-abstain path handles it without a new error path. Evidence
    shape (non-empty, `top_evidence` a 2-tuple) is deliberately NOT enforced
    here: `abstain()` below constructs a placeholder with empty evidence by
    design, and `aggregate_evaluation`/`criterion_score_from_agent` already
    handle an evidence-less non-abstained result by routing to the
    deterministic fallback rather than raising — a second, tested line of
    defense this model doesn't need to duplicate.
    """

    agent_id: str
    score_raw: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    evidence: list[EvidenceItem]
    top_evidence: list[str]
    strengths: list[str]
    weaknesses: list[str]
    reasoning: str
    abstained: bool = False
    abstain_reason: str | None = None
    fallback_used: bool = False
    # Agent-specific fields beyond the common shape (e.g. repo_understanding's
    # project_goals/architecture_pattern/...), which the innovation agent consumes as input.
    # Empty on abstention — downstream consumers must handle that case explicitly.
    structured_data: dict = Field(default_factory=dict)

    @classmethod
    def abstain(cls, agent_id: str, reason: str, fallback_used: bool = False) -> "AgentResult":
        """Build a result for an agent that could not produce a real evaluation.

        `score_raw=50.0` and `confidence=0.0` here are placeholders, not a
        score — the aggregator (Phase 9) MUST overwrite `score_raw` with the
        deterministic static-analysis fallback before this ever reaches a
        user. If the aggregator ever reads this placeholder verbatim, every
        degraded evaluation silently reports 50 with no evidence, which is
        exactly the "plausible-looking number with nothing behind it" the
        product thesis exists to prevent.
        """
        return cls(
            agent_id=agent_id,
            score_raw=50.0,
            confidence=0.0,
            evidence=[],
            top_evidence=[],
            strengths=[],
            weaknesses=[],
            reasoning="",
            abstained=True,
            abstain_reason=reason,
            fallback_used=fallback_used,
        )


class BaseEvaluator(ABC):
    """Base class for every specialized agent. Subclasses supply prompt + parsing only."""

    agent_id: str

    def __init__(self, llm_provider: LLMProviderProtocol, settings: Settings) -> None:
        self._llm = llm_provider
        self._settings = settings

    @abstractmethod
    def _build_prompt(self, repo_context: RepoContext, **kwargs: Any) -> tuple[str, str]:
        """Return `(system, user_prompt)` for this agent, given the repo context."""

    @abstractmethod
    def _parse_result(self, data: dict) -> AgentResult:
        """Validate a parsed JSON dict into this agent's `AgentResult`. Raise on bad shape."""

    async def safe_evaluate(self, repo_context: RepoContext, **kwargs: Any) -> AgentResult:
        """Evaluate `repo_context`, guaranteed to return (never raise).

        Path: generate → parse/validate → on bad JSON/shape, one retry with a
        stricter nudge → on timeout, lock unavailability, repeated bad shape,
        or any other exception, abstain with a distinct human-readable reason.
        """
        try:
            system, prompt = self._build_prompt(repo_context, **kwargs)
        except Exception as exc:  # noqa: BLE001 - agent resilience boundary, see module docstring
            logger.error("agent_prompt_build_failed", agent_id=self.agent_id, error=str(exc))
            return AgentResult.abstain(
                self.agent_id, f"Could not build the evaluation prompt: {exc}", fallback_used=True
            )

        try:
            return await self._generate_and_parse(system, prompt)
        except _INVALID_RESPONSE_ERRORS as exc:
            logger.warning("agent_invalid_response_retrying", agent_id=self.agent_id, error=str(exc))
            return await self._retry_once(system, prompt)
        except TimeoutError as exc:
            return AgentResult.abstain(self.agent_id, f"The model timed out: {exc}", fallback_used=True)
        except ModelUnavailableError as exc:
            return AgentResult.abstain(self.agent_id, exc.message, fallback_used=True)
        except Exception as exc:  # noqa: BLE001 - agent resilience boundary, see module docstring
            logger.error("agent_unexpected_error", agent_id=self.agent_id, error=str(exc))
            return AgentResult.abstain(self.agent_id, f"Unexpected agent error: {exc}", fallback_used=True)

    async def _retry_once(self, system: str, prompt: str) -> AgentResult:
        """The single retry, with a stricter nudge appended to the same prompt."""
        try:
            return await self._generate_and_parse(system, prompt + _RETRY_NUDGE)
        except _INVALID_RESPONSE_ERRORS as exc:
            return AgentResult.abstain(
                self.agent_id, f"Model returned invalid output twice: {exc}", fallback_used=True
            )
        except TimeoutError as exc:
            return AgentResult.abstain(self.agent_id, f"The model timed out on retry: {exc}", fallback_used=True)
        except ModelUnavailableError as exc:
            return AgentResult.abstain(self.agent_id, exc.message, fallback_used=True)
        except Exception as exc:  # noqa: BLE001 - agent resilience boundary, see module docstring
            logger.error("agent_unexpected_error_on_retry", agent_id=self.agent_id, error=str(exc))
            return AgentResult.abstain(self.agent_id, f"Unexpected agent error on retry: {exc}", fallback_used=True)

    async def _generate_and_parse(self, system: str, prompt: str) -> AgentResult:
        """One generation attempt. Raises on timeout, lock failure, or invalid output — never abstains itself."""
        raw = await self._llm.generate(
            prompt, system=system, json_mode=True, timeout=self._settings.agent_timeout_seconds
        )
        data = json.loads(raw)
        return self._parse_result(data)
