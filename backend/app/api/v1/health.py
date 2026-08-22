"""Health check endpoint: probes postgres, redis, and ollama."""

import asyncio

import httpx
import redis.asyncio as redis_async
import structlog
from fastapi import APIRouter
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.database import engine

router = APIRouter(tags=["health"])
logger = structlog.get_logger("evalon")

settings = get_settings()


async def _check_postgres() -> bool:
    """Return True if a trivial query against Postgres succeeds within the timeout."""
    try:
        async with engine.connect() as conn:
            await asyncio.wait_for(
                conn.execute(text("SELECT 1")),
                timeout=settings.health_check_timeout_seconds,
            )
        return True
    except (TimeoutError, OSError, SQLAlchemyError) as exc:
        logger.warning("health_check_postgres_failed", error=str(exc))
        return False


async def _check_redis() -> bool:
    """Return True if Redis responds to PING within the timeout."""
    client = redis_async.from_url(settings.redis_url)
    try:
        await asyncio.wait_for(client.ping(), timeout=settings.health_check_timeout_seconds)
        return True
    except (TimeoutError, OSError, RedisError) as exc:
        logger.warning("health_check_redis_failed", error=str(exc))
        return False
    finally:
        await client.aclose()


async def _check_ollama() -> bool:
    """Return True if the native Ollama host responds within the timeout."""
    try:
        async with httpx.AsyncClient(timeout=settings.health_check_timeout_seconds) as client:
            response = await client.get(f"{settings.ollama_base_url}/api/version")
            return response.status_code == 200
    except (httpx.HTTPError, TimeoutError) as exc:
        logger.warning("health_check_ollama_failed", error=str(exc))
        return False


@router.get("/health")
async def health() -> dict:
    """Probe every dependency and report overall status. Always returns 200."""
    postgres_ok, redis_ok, ollama_ok = await asyncio.gather(
        _check_postgres(), _check_redis(), _check_ollama()
    )
    all_ok = postgres_ok and redis_ok and ollama_ok
    return {
        "status": "ok" if all_ok else "degraded",
        "postgres": postgres_ok,
        "redis": redis_ok,
        "ollama": ollama_ok,
        "version": "0.1.0",
    }
