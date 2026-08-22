"""ARQ worker entrypoint. Real pipeline tasks are registered in Phase 5+."""

from arq.connections import RedisSettings

from app.config import get_settings

settings = get_settings()


# TODO(evalon): replace with real pipeline task functions (Phase 5 — event bus + SSE + ARQ).
async def _noop(ctx: dict) -> None:
    """Placeholder task so the worker process has a registered function to run."""


class WorkerSettings:
    """ARQ worker configuration. `functions` grows as pipeline phases land."""

    functions = [_noop]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 3
