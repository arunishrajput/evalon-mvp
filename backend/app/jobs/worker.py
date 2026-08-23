"""ARQ worker entrypoint. `functions` grows as pipeline phases land."""

from arq.connections import RedisSettings

from app.config import get_settings
from app.jobs.tasks import (
    generate_embeddings,
    ingest_repository,
    recompute_comparative,
    recompute_rankings,
    run_evaluation,
    update_hackathon_stats,
)

settings = get_settings()


class WorkerSettings:
    """ARQ worker configuration per `02-ARCHITECTURE.md` §7."""

    functions = [
        ingest_repository,
        run_evaluation,
        recompute_rankings,
        recompute_comparative,
        update_hackathon_stats,
        generate_embeddings,
    ]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 3
    job_timeout = 900
    retry_jobs = True
    max_tries = 3
    keep_result = 3600
