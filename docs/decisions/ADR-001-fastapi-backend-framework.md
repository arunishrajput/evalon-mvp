# ADR-001: FastAPI as the backend framework

**Status:** Accepted

## Context

Evalon's backend needs to serve a JSON API, authenticate users, dispatch async background jobs, and stream live progress over Server-Sent Events — all while the actual workload (cloning repos, running static analysis, calling a local LLM three times per evaluation) is dominated by I/O wait, not CPU work. The candidates considered were FastAPI, Django, and NestJS. Full comparison in `RESEARCH.md`.

## Decision

Use **FastAPI** with `async def` route handlers throughout, SQLAlchemy 2.0's async engine, and Pydantic v2 for request/response validation.

## Consequences

**Positive:**
- Native `async`/`await` end to end means the API can hold many concurrent SSE connections and in-flight requests without a thread-per-connection cost, which matters when every evaluation keeps at least one long-lived SSE connection open.
- Pydantic v2 schemas double as both request validation and response serialization, with a single source of truth for each shape (`schemas/*.py`) — no separate serializer layer to keep in sync.
- Automatic OpenAPI generation cost nothing extra and caught real bugs during development (a `from __future__ import annotations` interaction with a rate-limit decorator that silently miscategorized request bodies as query parameters was caught this way — see `PROGRESS.md` §6, Phase 4).
- Same language (Python) as the static-analysis and agent layers, which need `radon`, `ast`, and direct access to the same `LLMProvider` the API's health check also uses — no cross-language boundary to maintain.

**Negative:**
- FastAPI's ecosystem is younger and thinner than Django's — no built-in admin panel, no batteries-included ORM migrations story (Alembic is a separate, manually-wired dependency), no built-in permissions framework. Every one of those was hand-rolled for this build (`dependencies.py`'s `require_admin`/`require_hackathon_owner`, a from-scratch exception-handling hierarchy).
- Async discipline is a constant tax: any accidental synchronous I/O call inside an `async def` handler blocks the entire event loop for every other in-flight request, not just the one making the call. This class of bug is easy to introduce and was an explicit code rule (CLAUDE.md §8: "No synchronous I/O inside async functions") precisely because FastAPI doesn't catch it for you.
- Smaller hiring pool of engineers with deep FastAPI-at-scale experience compared to Django, which has two decades of production war stories to draw conventions from.
- Automatic OpenAPI generation is a real asset that isn't actually exploited yet: `frontend/src/lib/types.ts` hand-mirrors the backend's Pydantic schemas rather than being generated from the OpenAPI spec FastAPI already produces for free. The two can drift silently — nothing fails loudly if a backend field is renamed and the frontend type isn't updated to match, since TypeScript only checks internal consistency, not truth against the live API. A codegen step (e.g. `openapi-typescript`) is the natural fix and was out of scope for this build's timebox, not a rejected option.
