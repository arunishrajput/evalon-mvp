"""Agent 4: comparative intelligence. Pure SQL and arithmetic — no LLM call, ever.

Runs after `release_model_lock`, against already-persisted `Evaluation`/
`AgentResult` rows from other submissions in the same hackathon. Per
`02-ARCHITECTURE.md` §5.4 and `07-SPEC-ORIGINAL.md` §8's reference
implementation.

The comparison pool is every OTHER submission in the hackathon whose
`status == completed` (this covers both fully-AI evaluations and degraded
ones — only `evaluations.status` carries `degraded`; a `failed` submission,
where every agent abstained, is excluded from peer comparison). The current
submission's own score is combined with that pool in-memory, since this
agent runs before `save_results_node` persists it.

`evaluate()` is a point-in-time snapshot — it only sees the pool as it
existed when its own submission's pipeline ran. `recompute_pool()` below
refreshes that snapshot for every already-completed submission in a
hackathon, so an early submission's comparison stays current as later teams
join instead of staying frozen against whoever had completed so far.
"""

from __future__ import annotations

import uuid

import structlog
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_result import AgentResult as AgentResultRow
from app.models.criterion import Criterion
from app.models.enums import SubmissionStatus
from app.models.evaluation import Evaluation
from app.models.submission import Submission
from app.scoring.normalizer import compute_percentile, compute_rank, percentile_label, pool_average, pool_median

logger = structlog.get_logger("evalon")

# A pool always contains at least the submission itself (see `evaluate()`), so this is
# effectively "always sufficient" — comparison never gates on peer count anymore. Kept as a
# named constant (rather than dropped) because `sufficient_data`/`data_note` stay part of the
# `ComparativeResult` contract for the one case that still needs them: `comparative` failing
# outright (`comparative_node`'s except branch), where the frontend falls back on `comparative
# == null` instead.
_MIN_POOL_FOR_COMPARISON = 1

_TIER_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (90.0, "top performer"),
    (75.0, "strong performer"),
    (50.0, "above-average performer"),
    (25.0, "below-average performer"),
)


class TechStackEntry(BaseModel):
    """One shared-tech-stack comparison row."""

    tech: str
    count: int
    message: str


class UniqueTechStackEntry(BaseModel):
    """One differentiator — tech only this submission used."""

    tech: str
    message: str


class CriterionComparison(BaseModel):
    """This submission's score on one criterion, against the pool."""

    criterion: str
    your_score: float
    pool_average: float
    percentile: float
    label: str


class ComparativeResult(BaseModel):
    """Stored under `evaluations.report["comparative"]`."""

    agent_id: str = "comparative"
    total_submissions_in_pool: int
    this_submission_score: float
    pool_average_score: float
    pool_median_score: float
    percentile: float
    percentile_label: str
    rank_in_pool: int
    score_vs_average: str
    shared_tech_stacks: list[TechStackEntry]
    unique_tech_stacks: list[UniqueTechStackEntry]
    criterion_comparisons: list[CriterionComparison]
    summary: str
    sufficient_data: bool
    data_note: str


def _tier_for_percentile(percentile: float) -> str:
    for threshold, tier in _TIER_THRESHOLDS:
        if percentile >= threshold:
            return tier
    return "developing submission"


def _generate_summary(rank: int, total: int, percentile: float) -> str:
    """Template-generated only — no LLM."""
    tier = _tier_for_percentile(percentile)
    return (
        f"Your project ranks #{rank} out of {total} submission{'s' if total != 1 else ''} "
        f"(Top {max(0, round(100 - percentile))}%), placing you as a {tier} in this hackathon."
    )


def _score_vs_average(final_score: float, average: float) -> str:
    diff = final_score - average
    if diff >= 0:
        return f"+{diff:.1f} above average"
    return f"{abs(diff):.1f} below average"


def _diff_tech_stacks(this_tech_stack: list[str], pool_tech_stacks: list[list[str]]) -> tuple[list[TechStackEntry], list[UniqueTechStackEntry]]:
    shared: list[TechStackEntry] = []
    unique: list[UniqueTechStackEntry] = []
    for tech in this_tech_stack:
        count = sum(1 for stack in pool_tech_stacks if tech in stack)
        if count > 0:
            shared.append(TechStackEntry(
                tech=tech, count=count,
                message=f"{count} other team{'s' if count != 1 else ''} also used {tech}",
            ))
        else:
            unique.append(UniqueTechStackEntry(tech=tech, message=f"Only your team used {tech} — differentiator"))
    return shared, unique


class ComparativeAgent:
    """Computes comparative intelligence from existing DB data. No LLM calls."""

    agent_id = "comparative"
    agent_name = "Comparative Intelligence Agent"

    async def evaluate(
        self,
        db: AsyncSession,
        *,
        hackathon_id: uuid.UUID,
        submission_id: uuid.UUID,
        final_score: float,
        criterion_scores: dict[str, dict],
        tech_stack: list[str],
    ) -> ComparativeResult:
        """Pool stats, rank, percentile, tech-stack diff, per-criterion comparison."""
        pool_rows = (
            await db.execute(
                select(Evaluation.submission_id, Evaluation.final_score, Submission.tech_stack)
                .join(Submission, Evaluation.submission_id == Submission.id)
                .where(
                    Evaluation.hackathon_id == hackathon_id,
                    Submission.status == SubmissionStatus.COMPLETED,
                    Submission.id != submission_id,
                )
            )
        ).all()
        pool_scores = [float(row.final_score) for row in pool_rows if row.final_score is not None]
        pool_tech_stacks = [row.tech_stack or [] for row in pool_rows]

        all_scores = [*pool_scores, final_score]
        total_in_pool = len(all_scores)
        rank = compute_rank(final_score, all_scores)
        percentile = compute_percentile(final_score, all_scores)
        average = pool_average(pool_scores) if pool_scores else final_score
        median_score = pool_median(pool_scores) if pool_scores else final_score

        shared, unique = _diff_tech_stacks(tech_stack, pool_tech_stacks)

        criterion_rows = (
            await db.execute(
                select(AgentResultRow.criterion_id, AgentResultRow.score_raw)
                .join(Evaluation, AgentResultRow.evaluation_id == Evaluation.id)
                .join(Submission, Evaluation.submission_id == Submission.id)
                .where(
                    Evaluation.hackathon_id == hackathon_id,
                    Submission.status == SubmissionStatus.COMPLETED,
                    Submission.id != submission_id,
                )
            )
        ).all()
        pool_by_criterion: dict[str, list[float]] = {}
        for row in criterion_rows:
            if row.score_raw is None:
                continue
            pool_by_criterion.setdefault(str(row.criterion_id), []).append(float(row.score_raw))

        criterion_comparisons = []
        for criterion_id, entry in criterion_scores.items():
            pool_criterion_scores = pool_by_criterion.get(criterion_id, [])
            your_score = float(entry["score"])
            criterion_average = pool_average(pool_criterion_scores) if pool_criterion_scores else your_score
            criterion_percentile = compute_percentile(your_score, [*pool_criterion_scores, your_score])
            criterion_comparisons.append(CriterionComparison(
                criterion=entry["criterion_name"], your_score=your_score, pool_average=criterion_average,
                percentile=criterion_percentile,
                label=f"Top {max(0, round(100 - criterion_percentile))}% in {entry['criterion_name']}",
            ))

        sufficient_data = total_in_pool >= _MIN_POOL_FOR_COMPARISON
        return ComparativeResult(
            total_submissions_in_pool=total_in_pool,
            this_submission_score=final_score,
            pool_average_score=average,
            pool_median_score=median_score,
            percentile=percentile,
            percentile_label=percentile_label(percentile),
            rank_in_pool=rank,
            score_vs_average=_score_vs_average(final_score, average),
            shared_tech_stacks=shared,
            unique_tech_stacks=unique,
            criterion_comparisons=criterion_comparisons,
            summary=_generate_summary(rank, total_in_pool, percentile),
            sufficient_data=sufficient_data,
            data_note=f"Based on {total_in_pool} submission{'s' if total_in_pool != 1 else ''} evaluated so far",
        )


async def _own_criterion_scores(session: AsyncSession, evaluation_id: uuid.UUID) -> dict[str, dict]:
    """Rebuild the `criterion_scores` shape `evaluate()` expects, from persisted `agent_results` rows."""
    rows = (
        await session.execute(
            select(AgentResultRow.criterion_id, AgentResultRow.score_raw, Criterion.name)
            .join(Criterion, AgentResultRow.criterion_id == Criterion.id)
            .where(AgentResultRow.evaluation_id == evaluation_id, AgentResultRow.score_raw.isnot(None))
        )
    ).all()
    return {str(row.criterion_id): {"score": float(row.score_raw), "criterion_name": row.name} for row in rows}


async def recompute_pool(session: AsyncSession, hackathon_id: uuid.UUID) -> int:
    """Refresh `evaluations.report["comparative"]` for every completed submission in a hackathon.

    Mirrors `app.jobs.tasks.recompute_rankings`, which solves the identical
    staleness problem for the `rankings` table: any submission reaching a
    terminal state changes the comparison pool for every *other* completed
    submission, not just its own. Called from the same place, for the same
    reason. Never crashes the pipeline (P3) — a single submission's
    recompute failing is logged and skipped, not fatal to the rest.

    Returns the number of submissions whose `comparative` block was updated.
    """
    rows = (
        await session.execute(
            select(Submission, Evaluation)
            .join(Evaluation, Evaluation.submission_id == Submission.id)
            .where(Submission.hackathon_id == hackathon_id, Submission.status == SubmissionStatus.COMPLETED)
        )
    ).all()

    updated = 0
    for submission, evaluation in rows:
        if evaluation.report is None or evaluation.final_score is None:
            continue
        criterion_scores = await _own_criterion_scores(session, evaluation.id)
        try:
            result = await ComparativeAgent().evaluate(
                session,
                hackathon_id=hackathon_id,
                submission_id=submission.id,
                final_score=float(evaluation.final_score),
                criterion_scores=criterion_scores,
                tech_stack=submission.tech_stack or [],
            )
        except Exception as exc:  # noqa: BLE001 - agent resilience boundary (P3), mirrors comparative_node
            logger.warning("comparative_recompute_failed", submission_id=str(submission.id), error=str(exc))
            continue
        evaluation.report = {**evaluation.report, "comparative": result.model_dump()}
        updated += 1
    return updated
