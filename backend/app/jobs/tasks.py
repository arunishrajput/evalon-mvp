"""ARQ job functions, registered on `WorkerSettings.functions` in `worker.py`."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.events import EventBus, get_event_bus
from app.core.exceptions import CloneFailedError, EvalonError, RepositoryTooLargeError
from app.database import async_session_factory
from app.models.enums import SubmissionStatus
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.pipeline.context_builder import build_repo_context
from app.pipeline.file_processor import (
    build_file_tree_summary,
    build_tech_stack,
    detect_language_breakdown,
    detect_project_type,
    extract_dependencies,
    find_readme,
    read_readme_text,
    score_readme,
)
from app.pipeline.ingestion import clone_repository
from app.pipeline.static_analysis import run_static_analysis

logger = structlog.get_logger("evalon")

_ALLOWED_ENTRY_STATES = {SubmissionStatus.PENDING, SubmissionStatus.CLONING}


async def _emit(bus: EventBus, channel: str, stage: str, message: str, pct: int) -> None:
    await bus.publish_event(channel, "progress", {"stage": stage, "message": message, "progress_pct": pct, "degraded": False})


async def _fail(
    session: AsyncSession, bus: EventBus, channel: str, submission: Submission, stage: str, exc: EvalonError
) -> None:
    submission.status = SubmissionStatus.FAILED
    submission.error_message = exc.message
    await session.commit()
    await bus.publish_event(channel, "error", {"message": exc.message, "stage": stage, "recoverable": False})
    logger.warning("ingest_repository_failed", submission_id=str(submission.id), stage=stage, error=exc.message)


async def ingest_repository(ctx: dict, submission_id: str) -> None:
    """Stage 1+2+3: clone the submitted repo, walk+cap it, process its files, run static analysis.

    Stays at `status = analyzing` throughout — Phase 8's evaluation graph is
    the next status transition. Idempotent: skips if the submission already
    progressed past cloning, so an ARQ retry after a crash never
    double-processes.
    """
    settings = get_settings()
    bus = get_event_bus()
    channel = f"evalon:progress:{submission_id}"

    async with async_session_factory() as session:
        submission = await session.get(Submission, uuid.UUID(submission_id))
        if submission is None:
            logger.error("ingest_repository_submission_missing", submission_id=submission_id)
            return
        if submission.status not in _ALLOWED_ENTRY_STATES:
            logger.info(
                "ingest_repository_skipped_already_progressed",
                submission_id=submission_id,
                status=submission.status.value,
            )
            return

        hackathon = await session.get(Hackathon, submission.hackathon_id)
        max_size_mb = (hackathon.settings or {}).get("max_repo_size_mb", 50) if hackathon else 50

        submission.status = SubmissionStatus.CLONING
        await session.commit()
        await _emit(bus, channel, "cloning", "Cloning repository...", 5)

        try:
            clone_result = await clone_repository(
                submission.repo_url,
                submission.id,
                settings=settings,
                max_size_bytes=max_size_mb * 1024 * 1024,
            )
        except (CloneFailedError, RepositoryTooLargeError) as exc:
            await _fail(session, bus, channel, submission, "cloning", exc)
            return

        size_mb = clone_result.total_size_bytes / (1024 * 1024)
        await _emit(
            bus, channel, "cloning",
            f"Repository cloned — {clone_result.total_files} files, {size_mb:.1f} MB.", 15,
        )

        submission.status = SubmissionStatus.ANALYZING
        submission.clone_completed_at = datetime.now(timezone.utc)
        await session.commit()
        await _emit(bus, channel, "analyzing", "Building file tree and detecting languages...", 18)

        language_breakdown = detect_language_breakdown(clone_result.files)
        project_type = detect_project_type(clone_result.files)
        await _emit(bus, channel, "analyzing", "Detecting project type...", 22)

        dependencies = extract_dependencies(clone_result.files)
        await _emit(bus, channel, "analyzing", "Extracting dependencies...", 26)

        readme_entry = find_readme(clone_result.files)
        readme_score = score_readme(read_readme_text(readme_entry))
        await _emit(bus, channel, "analyzing", "Parsing README...", 30)

        tech_stack = build_tech_stack(project_type, dependencies, language_breakdown)
        submission.tech_stack = tech_stack
        await session.commit()
        await _emit(
            bus, channel, "analyzing",
            f"Tech stack detected: {', '.join(tech_stack) if tech_stack else 'none identified'}.", 34,
        )

        await _emit(bus, channel, "analyzing", "Running static analysis...", 38)
        static_report = run_static_analysis(clone_result.files, readme_score=readme_score, settings=settings)
        await _emit(
            bus, channel, "analyzing",
            f"Static analysis complete — {static_report.complexity.over_threshold_count} complex function(s), "
            f"{static_report.secrets.findings_count} potential secret(s) flagged.", 46,
        )

        repo_context = build_repo_context(
            clone_result.files,
            file_tree_summary=build_file_tree_summary(clone_result.files),
            language_breakdown=language_breakdown,
            dependencies=dependencies,
            tech_stack=tech_stack,
            project_type=project_type,
            readme_content=read_readme_text(readme_entry),
            static_analysis=static_report,
            settings=settings,
        )
        submission.analysis_completed_at = datetime.now(timezone.utc)
        await session.commit()
        await _emit(
            bus, channel, "analyzing",
            f"Analysis report assembled — {len(repo_context.code_samples)} code sample(s) selected.", 50,
        )

        logger.info(
            "ingest_repository_finished",
            submission_id=submission_id,
            files=clone_result.total_files,
            readme_score=readme_score,
            tech_stack=tech_stack,
            complexity_over_threshold=static_report.complexity.over_threshold_count,
            secrets_found=static_report.secrets.findings_count,
            code_samples=len(repo_context.code_samples),
        )
