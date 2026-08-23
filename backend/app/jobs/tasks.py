"""ARQ job functions, registered on `WorkerSettings.functions` in `worker.py`."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.comparative import recompute_pool
from app.agents.llm_provider import get_llm_provider
from app.config import Settings, get_settings
from app.core.events import EventBus, get_event_bus
from app.core.exceptions import CloneFailedError, EvalonError, RepositoryTooLargeError
from app.core.model_queue import get_model_queue_manager
from app.database import async_session_factory
from app.embedding.chunker import chunk_evaluation_report, chunk_repo_context
from app.embedding.embedder import generate_and_store_embeddings
from app.embedding.retriever import has_embeddings
from app.models.enums import ProjectCategory, SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.hackathon import Hackathon
from app.models.hackathon_stats import HackathonStats
from app.models.ranking import Ranking
from app.models.submission import Submission
from app.models.user import User
from app.orchestration.graph import run_evaluation_pipeline
from app.pipeline.context_builder import RepoContext, build_repo_context
from app.pipeline.file_processor import (
    build_file_tree_summary,
    build_tech_stack,
    derive_category,
    detect_language_breakdown,
    detect_project_type,
    extract_dependencies,
    find_readme,
    read_readme_text,
    score_readme,
)
from app.pipeline.ingestion import FileEntry, clone_repository, walk_and_enforce_caps
from app.pipeline.static_analysis import run_static_analysis
from app.scoring.normalizer import pool_average, rank_pool

logger = structlog.get_logger("evalon")

_ALLOWED_ENTRY_STATES = {SubmissionStatus.PENDING, SubmissionStatus.CLONING}
_EVAL_ALLOWED_ENTRY_STATES = {SubmissionStatus.ANALYZING, SubmissionStatus.EVALUATING}
_IN_PROGRESS_STATUSES = {SubmissionStatus.CLONING, SubmissionStatus.ANALYZING, SubmissionStatus.EVALUATING}
_SCORE_BUCKET_LABELS = [f"{lo}-{lo + 10}" for lo in range(0, 100, 10)]
_TOP5_PREVIEW_SIZE = 5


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
        submission.category = derive_category(dependencies)
        await session.commit()
        await _emit(
            bus, channel, "analyzing",
            f"Tech stack detected: {', '.join(tech_stack) if tech_stack else 'none identified'}.", 34,
        )

        await _emit(bus, channel, "analyzing", "Running static analysis...", 38)
        static_report = run_static_analysis(clone_result.files, readme_score=readme_score, settings=settings)
        complexity_note = (
            f"{static_report.complexity.over_threshold_count} complex function(s)"
            if static_report.complexity is not None else "complexity analysis unavailable"
        )
        secrets_note = (
            f"{static_report.secrets.findings_count} potential secret(s) flagged"
            if static_report.secrets is not None else "secrets scan unavailable"
        )
        await _emit(
            bus, channel, "analyzing",
            f"Static analysis complete — {complexity_note}, {secrets_note}.", 46,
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
            complexity_over_threshold=(
                static_report.complexity.over_threshold_count if static_report.complexity is not None else None
            ),
            secrets_found=static_report.secrets.findings_count if static_report.secrets is not None else None,
            code_samples=len(repo_context.code_samples),
        )

    await ctx["redis"].enqueue_job("run_evaluation", submission_id)


def _derive_repo_context(
    files: list[FileEntry], *, settings: Settings
) -> tuple[RepoContext, list[str], ProjectCategory]:
    """Re-derive language/deps/README/tech-stack/category + static analysis + `RepoContext`.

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
    category = derive_category(dependencies)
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
    return repo_context, tech_stack, category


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
    graph's own `cleanup_node`, its last step. Whatever the outcome
    (completed, degraded, or failed), the hackathon's rankings and dashboard
    stats are stale the moment this submission reaches a terminal state, so
    `recompute_rankings` is chained at the end exactly like `ingest_repository`
    chains into this job.
    """
    settings = get_settings()
    bus = get_event_bus()
    channel = f"evalon:progress:{submission_id}"
    hackathon_id: str | None = None

    async with async_session_factory() as session:
        targets = await _load_evaluation_targets(session, submission_id)
        if targets is None:
            return
        submission, hackathon = targets
        hackathon_id = str(hackathon.id)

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
            await ctx["redis"].enqueue_job("recompute_rankings", hackathon_id)
            return

        repo_context, tech_stack, category = _derive_repo_context(clone_result.files, settings=settings)
        submission.tech_stack = submission.tech_stack or tech_stack
        submission.category = submission.category or category

        await run_evaluation_pipeline(
            session=session, bus=bus, channel=channel,
            submission=submission, hackathon=hackathon, repo_context=repo_context, settings=settings,
        )

    await ctx["redis"].enqueue_job("recompute_rankings", hackathon_id)
    await ctx["redis"].enqueue_job("generate_embeddings", submission_id, repo_context.model_dump(mode="json"))


async def generate_embeddings(ctx: dict, submission_id: str, repo_context_dict: dict) -> None:
    """Stage 5 (mentor, Phase 14): chunk + embed a completed submission's repo context and report.

    `repo_context_dict` travels as a job argument rather than being re-derived
    from disk, because `cleanup_node` (the evaluation graph's last step, run
    inside `run_evaluation` above) has already deleted the clone by the time
    this job runs. The evaluation report itself is read fresh from the DB,
    since it's already durably persisted by then. Never crashes (P3) — a
    failure here just leaves the mentor gracefully unavailable, not the
    evaluation itself, which is already complete and visible to the participant.
    """
    async with async_session_factory() as session:
        sub_uuid = uuid.UUID(submission_id)
        if await has_embeddings(session, sub_uuid):
            return  # ARQ retry safety: already generated.

        evaluation = await session.scalar(select(Evaluation).where(Evaluation.submission_id == sub_uuid))
        if evaluation is None or evaluation.report is None:
            logger.warning("generate_embeddings_no_report", submission_id=submission_id)
            return

        repo_context = RepoContext.model_validate(repo_context_dict)
        chunks = chunk_repo_context(repo_context) + chunk_evaluation_report(evaluation.report)

        stored = await generate_and_store_embeddings(
            session=session,
            submission_id=sub_uuid,
            chunks=chunks,
            llm_provider=get_llm_provider(),
            model_queue=get_model_queue_manager(),
        )
        logger.info("generate_embeddings_complete", submission_id=submission_id, chunks_stored=stored)


async def _dashboard_channel(hackathon_id: str) -> str:
    return f"evalon:dashboard:{hackathon_id}"


async def recompute_rankings(ctx: dict, hackathon_id: str) -> None:
    """Recompute rank + percentile for every completed submission in a hackathon.

    Idempotent: re-running always derives the same ranks from the same
    inputs and upserts by `(hackathon_id, submission_id)`. Never touches
    `finalized`/`finalized_at`/`finalized_by` — those are only ever set by
    the explicit `POST /hackathons/{id}/finalize` action. Also never touches
    `rank`/`percentile` on a row an admin has manually reordered
    (`manual_override`) — this job can fire mid-review (e.g. a retried
    submission completing), and a background recompute silently overwriting
    a human's reorder would defeat the point of it. `computed_rank`/
    `computed_percentile` still refresh unconditionally, so the algorithm's
    own current answer stays visible for comparison.
    """
    bus = get_event_bus()
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                select(Submission.id, Evaluation.final_score)
                .join(Evaluation, Evaluation.submission_id == Submission.id)
                .where(Submission.hackathon_id == uuid.UUID(hackathon_id), Submission.status == SubmissionStatus.COMPLETED)
            )
        ).all()
        scores = {str(row.id): float(row.final_score) for row in rows if row.final_score is not None}
        ranked = rank_pool(scores)

        existing = (
            await session.execute(select(Ranking).where(Ranking.hackathon_id == uuid.UUID(hackathon_id)))
        ).scalars().all()
        existing_by_submission = {str(r.submission_id): r for r in existing}

        for sub_id, (rank, percentile) in ranked.items():
            ranking = existing_by_submission.get(sub_id)
            metadata = {
                "pool_size": len(scores),
                "tie_handling": "standard competition ranking — ties share the best rank",
                "score_used": "final_score (weighted sum over criteria, per aggregate_evaluation)",
            }
            if ranking is None:
                session.add(Ranking(
                    hackathon_id=uuid.UUID(hackathon_id), submission_id=uuid.UUID(sub_id),
                    rank=rank, percentile=percentile, normalized_score=scores[sub_id],
                    computed_rank=rank, computed_percentile=percentile, computation_metadata=metadata,
                ))
            else:
                if not ranking.manual_override:
                    ranking.rank = rank
                    ranking.percentile = percentile
                ranking.computed_rank = rank
                ranking.computed_percentile = percentile
                ranking.normalized_score = scores[sub_id]
                ranking.computation_metadata = metadata
        await session.commit()

        logger.info("rankings_recomputed", hackathon_id=hackathon_id, pool_size=len(scores))
        await bus.publish_event(
            await _dashboard_channel(hackathon_id), "rankings_updated",
            {"hackathon_id": hackathon_id, "pool_size": len(scores)},
        )

    await ctx["redis"].enqueue_job("update_hackathon_stats", hackathon_id)
    await ctx["redis"].enqueue_job("recompute_comparative", hackathon_id)


async def recompute_comparative(ctx: dict, hackathon_id: str) -> None:
    """Refresh `comparative` on every completed submission's report — see `recompute_pool`'s docstring.

    Chained after `recompute_rankings` for the same reason `update_hackathon_stats`
    is: any submission reaching a terminal state invalidates comparison data
    for every other completed submission in the hackathon, not just its own.
    """
    async with async_session_factory() as session:
        updated = await recompute_pool(session, uuid.UUID(hackathon_id))
        await session.commit()
        logger.info("comparative_recomputed", hackathon_id=hackathon_id, submissions_updated=updated)


def _bucket_label(score: float) -> str:
    index = min(int(score // 10), 9)
    return _SCORE_BUCKET_LABELS[index]


async def update_hackathon_stats(ctx: dict, hackathon_id: str) -> None:
    """Recompute and persist `hackathon_stats`, then publish the live dashboard payload.

    Idempotent: always derives the full row fresh from current submission/
    evaluation/ranking state and upserts by `hackathon_id`. Reads whatever
    `Ranking` rows currently exist for `top5_preview` — safe to call on its
    own even if `recompute_rankings` hasn't just run.
    """
    bus = get_event_bus()
    async with async_session_factory() as session:
        hackathon_uuid = uuid.UUID(hackathon_id)
        status_counts = dict(
            (
                await session.execute(
                    select(Submission.status, func.count()).where(Submission.hackathon_id == hackathon_uuid).group_by(Submission.status)
                )
            ).all()
        )
        total_submissions = sum(status_counts.values())
        evaluations_completed = status_counts.get(SubmissionStatus.COMPLETED, 0)
        evaluations_queued = status_counts.get(SubmissionStatus.PENDING, 0)
        evaluations_failed = status_counts.get(SubmissionStatus.FAILED, 0)
        evaluations_in_progress = sum(status_counts.get(s, 0) for s in _IN_PROGRESS_STATUSES)

        final_scores = [
            float(score) for (score,) in (
                await session.execute(
                    select(Evaluation.final_score)
                    .join(Submission, Evaluation.submission_id == Submission.id)
                    .where(Submission.hackathon_id == hackathon_uuid, Submission.status == SubmissionStatus.COMPLETED)
                )
            ).all()
            if score is not None
        ]
        score_distribution = {label: 0 for label in _SCORE_BUCKET_LABELS}
        for score in final_scores:
            score_distribution[_bucket_label(min(score, 99.999))] += 1
        avg_score = pool_average(final_scores)

        tech_stacks = [
            stack for (stack,) in (
                await session.execute(select(Submission.tech_stack).where(Submission.hackathon_id == hackathon_uuid))
            ).all()
            if stack
        ]
        tech_stack_frequency: dict[str, int] = {}
        for stack in tech_stacks:
            for tech in stack:
                tech_stack_frequency[tech] = tech_stack_frequency.get(tech, 0) + 1

        top5_rows = (
            await session.execute(
                select(Ranking, Submission, User)
                .join(Submission, Ranking.submission_id == Submission.id)
                .join(User, Submission.user_id == User.id)
                .where(Ranking.hackathon_id == hackathon_uuid)
                .order_by(Ranking.rank.asc())
                .limit(_TOP5_PREVIEW_SIZE)
            )
        ).all()
        top5_preview = [
            {
                "submission_id": str(submission.id), "repo_name": submission.repo_name,
                "team_name": submission.team_name,
                "participant_name": user.full_name or user.email, "final_score": float(ranking.normalized_score),
                "rank": ranking.rank,
            }
            for ranking, submission, user in top5_rows
        ]

        payload = {
            "total_submissions": total_submissions,
            "evaluations_completed": evaluations_completed,
            "evaluations_in_progress": evaluations_in_progress,
            "evaluations_queued": evaluations_queued,
            "evaluations_failed": evaluations_failed,
            "score_distribution": score_distribution,
            "tech_stack_frequency": tech_stack_frequency,
            "avg_score": avg_score,
            "top5_preview": top5_preview,
        }

        stats = await session.scalar(select(HackathonStats).where(HackathonStats.hackathon_id == hackathon_uuid))
        if stats is None:
            stats = HackathonStats(hackathon_id=hackathon_uuid)
            session.add(stats)
        stats.total_submissions = total_submissions
        stats.evaluations_completed = evaluations_completed
        stats.evaluations_in_progress = evaluations_in_progress
        stats.evaluations_queued = evaluations_queued
        stats.evaluations_failed = evaluations_failed
        stats.score_distribution = score_distribution
        stats.tech_stack_frequency = tech_stack_frequency
        stats.avg_score = avg_score
        stats.top5_preview = top5_preview
        await session.commit()

        logger.info("hackathon_stats_updated", hackathon_id=hackathon_id, total_submissions=total_submissions)
        await bus.publish_event(await _dashboard_channel(hackathon_id), "stats_update", payload)
