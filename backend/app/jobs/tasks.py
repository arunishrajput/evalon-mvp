"""ARQ job functions, registered on `WorkerSettings.functions` in `worker.py`."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.events import EventBus, get_event_bus
from app.core.exceptions import CloneFailedError, EvalonError, RepositoryTooLargeError
from app.database import async_session_factory
from app.models.enums import SubmissionStatus
from app.models.hackathon import Hackathon
from app.models.submission import Submission
from app.orchestration.graph import run_evaluation_pipeline
from app.pipeline.context_builder import RepoContext, build_repo_context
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
from app.pipeline.ingestion import FileEntry, clone_repository, walk_and_enforce_caps
from app.pipeline.static_analysis import run_static_analysis

logger = structlog.get_logger("evalon")

_ALLOWED_ENTRY_STATES = {SubmissionStatus.PENDING, SubmissionStatus.CLONING}
_EVAL_ALLOWED_ENTRY_STATES = {SubmissionStatus.ANALYZING, SubmissionStatus.EVALUATING}


async def _emit(bus: EventBus, channel: str, stage: str, message: str, pct: int) -> None:
    await bus.publish_event(channel, "progress", {"stage": stage, "message": message, "progress_pct": pct, "degraded": False})


async def _fail(
    session: AsyncSession, bus: EventBus, channel: str, submission: Submission, stage: str, exc: EvalonError
) -> None:
    submission.status = SubmissionStatus.FAILED
    submission.error_message = exc.message
    await session.commit()
    await bus.publish_event(channel, "error", {"message": exc.message, "stage": stage, "recoverable": False})
    logger.warning("pipeline_job_failed", submission_id=str(submission.id), stage=stage, error=exc.message)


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

    await ctx["redis"].enqueue_job("run_evaluation", submission_id)


def _derive_repo_context(files: list[FileEntry], *, settings: Settings) -> tuple[RepoContext, list[str]]:
    """Re-derive language/deps/README/tech-stack + static analysis + `RepoContext`.

    Used only by `run_evaluation`'s retry-safe re-derivation from the still-on-disk
    clone — `ingest_repository` above does this inline instead, since its version is
    interleaved with fine-grained SSE progress events already covered by Phase 6/7's tests.
    """
    language_breakdown = detect_language_breakdown(files)
    project_type = detect_project_type(files)
    dependencies = extract_dependencies(files)
    readme_entry = find_readme(files)
    readme_text = read_readme_text(readme_entry)
    readme_score = score_readme(readme_text)
    tech_stack = build_tech_stack(project_type, dependencies, language_breakdown)
    static_report = run_static_analysis(files, readme_score=readme_score, settings=settings)
    repo_context = build_repo_context(
        files,
        file_tree_summary=build_file_tree_summary(files),
        language_breakdown=language_breakdown,
        dependencies=dependencies,
        tech_stack=tech_stack,
        project_type=project_type,
        readme_content=readme_text,
        static_analysis=static_report,
        settings=settings,
    )
    return repo_context, tech_stack


async def _load_evaluation_targets(session: AsyncSession, submission_id: str) -> tuple[Submission, Hackathon] | None:
    """Fetch and idempotency-check `run_evaluation`'s inputs. `None` means skip this run."""
    submission = await session.get(Submission, uuid.UUID(submission_id))
    if submission is None:
        logger.error("run_evaluation_submission_missing", submission_id=submission_id)
        return None
    if submission.status not in _EVAL_ALLOWED_ENTRY_STATES:
        logger.info(
            "run_evaluation_skipped_already_progressed", submission_id=submission_id, status=submission.status.value
        )
        return None

    hackathon = await session.get(Hackathon, submission.hackathon_id)
    if hackathon is None:
        logger.error("run_evaluation_hackathon_missing", submission_id=submission_id)
        return None
    return submission, hackathon


async def run_evaluation(ctx: dict, submission_id: str) -> None:
    """Stage 4: run the sequential agent graph and persist results.

    Re-derives `RepoContext` from the still-on-disk clone rather than
    serializing it through Redis — a filesystem walk plus static analysis is
    fast (well under a second per Phase 7's gate), and it keeps a crash
    mid-evaluation retry-safe: the clone directory isn't removed until the
    graph's own `cleanup_node`, its last step.
    """
    settings = get_settings()
    bus = get_event_bus()
    channel = f"evalon:progress:{submission_id}"

    async with async_session_factory() as session:
        targets = await _load_evaluation_targets(session, submission_id)
        if targets is None:
            return
        submission, hackathon = targets

        clone_dir = Path(settings.workspace_root) / submission_id
        max_size_mb = (hackathon.settings or {}).get("max_repo_size_mb", 50)
        try:
            clone_result = walk_and_enforce_caps(
                clone_dir,
                max_size_bytes=max_size_mb * 1024 * 1024,
                max_files=settings.max_repo_files,
                max_binary_file_bytes=settings.max_binary_file_mb * 1024 * 1024,
            )
        except RepositoryTooLargeError as exc:
            await _fail(session, bus, channel, submission, "evaluating", exc)
            return

        repo_context, tech_stack = _derive_repo_context(clone_result.files, settings=settings)
        submission.tech_stack = submission.tech_stack or tech_stack

        await run_evaluation_pipeline(
            session=session, bus=bus, channel=channel,
            submission=submission, hackathon=hackathon, repo_context=repo_context, settings=settings,
        )
