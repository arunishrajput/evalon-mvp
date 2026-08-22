"""Ollama-backed and fake LLM providers.

Both `LLMProvider` and `FakeLLMProvider` implement the same interface and
assume the caller already holds a lock from `app.core.model_queue` — neither
acquires one. `LLMProvider` is one of exactly two modules in the codebase
permitted to speak HTTP to Ollama (the other is `ModelQueueManager`, for
status/eviction only); no other module may import `httpx` to reach it.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Protocol

import httpx
import structlog

from app.config import get_settings
from app.core.exceptions import ModelUnavailableError
from app.core.model_queue import EMBEDDING_MODEL, INFERENCE_MODEL

logger = structlog.get_logger("evalon")


class LLMProviderProtocol(Protocol):
    """Shared interface for the real and fake LLM providers."""

    async def generate(
        self, prompt: str, system: str = "", json_mode: bool = True, timeout: float = 90
    ) -> str: ...

    async def embed(self, text: str) -> list[float]: ...


class LLMProvider:
    """Real provider. Calls the native Ollama host directly."""

    def __init__(self, base_url: str, inference_model: str, embedding_model: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._inference_model = inference_model
        self._embedding_model = embedding_model

    async def generate(
        self, prompt: str, system: str = "", json_mode: bool = True, timeout: float = 90
    ) -> str:
        """Generate a completion. Caller must already hold the inference lock."""
        payload: dict = {
            "model": self._inference_model,
            "prompt": prompt,
            "system": system,
            "stream": False,
        }
        if json_mode:
            payload["format"] = "json"
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(f"{self._base_url}/api/generate", json=payload)
                response.raise_for_status()
                return response.json()["response"]
        except httpx.TimeoutException as exc:
            raise TimeoutError(str(exc)) from exc
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ModelUnavailableError(f"Ollama generation failed: {exc}") from exc

    async def embed(self, text: str) -> list[float]:
        """Embed a chunk of text. Caller must already hold the embedding lock."""
        payload = {"model": self._embedding_model, "prompt": text}
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(f"{self._base_url}/api/embeddings", json=payload)
                response.raise_for_status()
                return response.json()["embedding"]
        except httpx.TimeoutException as exc:
            raise TimeoutError(str(exc)) from exc
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ModelUnavailableError(f"Ollama embedding failed: {exc}") from exc


class FakeLLMProvider:
    """Deterministic test double. No network calls, ever.

    Not a demo prop — if this is ever on screen for judges, say out loud
    that the model host is down and fixtures are in use.
    """

    async def generate(
        self, prompt: str, system: str = "", json_mode: bool = True, timeout: float = 90
    ) -> str:
        logger.warning("fake_llm_provider_used", method="generate")
        digest = hashlib.sha256((system + prompt).encode()).hexdigest()
        return json.dumps(
            {
                "score": int(digest[:2], 16) % 101,
                "summary": f"Deterministic fixture response ({digest[:8]}).",
                "evidence": [f"fixture-evidence-{digest[:8]}"],
            }
        )

    async def embed(self, text: str) -> list[float]:
        logger.warning("fake_llm_provider_used", method="embed")
        digest = hashlib.sha256(text.encode()).digest()
        return [b / 255.0 for b in digest[:32]]


@lru_cache
def get_llm_provider() -> LLMProviderProtocol:
    """Return the configured provider — real by default, fake when `LLM_PROVIDER=fake`."""
    settings = get_settings()
    if settings.llm_provider == "fake":
        logger.warning("fake_llm_provider_selected")
        return FakeLLMProvider()
    return LLMProvider(
        base_url=settings.ollama_base_url,
        inference_model=INFERENCE_MODEL,
        embedding_model=EMBEDDING_MODEL,
    )
