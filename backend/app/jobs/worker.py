"""ARQ worker entrypoint. `functions` grows as pipeline phases land."""

from arq.connections import RedisSettings

from app.config import get_settings
from app.jobs.tasks import demo_progress_job

settings = get_settings()


class WorkerSettings:
    """ARQ worker configuration per `02-ARCHITECTURE.md` §7."""

    functions = [demo_progress_job]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 3
    job_timeout = 900
    retry_jobs = True
    max_tries = 3
    keep_result = 3600
