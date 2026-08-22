"""Percentile and rank computation over a pool of scores.

`percentile = submissions_below / total x 100`, per `04-BUILD-PLAN.md` Phase 9.
Every function here is pure and total: an empty pool never raises or produces
`NaN`, and a pool of all-tied scores is well-defined (everyone below no one,
so everyone lands at percentile 0 — a documented, non-crashing edge case, not
a bug).
"""

from __future__ import annotations

from statistics import mean, median


def compute_rank(score: float, pool_scores: list[float]) -> int:
    """1-indexed standard competition rank: 1 + the count of strictly higher scores.

    Ties share the same (best) rank. `pool_scores` should include `score`
    itself — since a value never compares greater than itself, this is safe
    either way.
    """
    return 1 + sum(1 for s in pool_scores if s > score)


def compute_percentile(score: float, pool_scores: list[float]) -> float:
    """The percentage of the pool strictly below `score`. `0.0` for an empty pool."""
    if not pool_scores:
        return 0.0
    below = sum(1 for s in pool_scores if s < score)
    return round(below / len(pool_scores) * 100, 2)


def percentile_label(percentile: float) -> str:
    """e.g. `77.0` -> `"Top 23%"`."""
    return f"Top {max(0, round(100 - percentile))}%"


def rank_pool(scores: dict[str, float]) -> dict[str, tuple[int, float]]:
    """Rank and percentile for every id in `scores`, keyed by the same id.

    `scores` should be keyed by submission id; every score is compared
    against the full pool (itself included). Returns `{}` for an empty pool.
    """
    if not scores:
        return {}
    all_scores = list(scores.values())
    return {sub_id: (compute_rank(score, all_scores), compute_percentile(score, all_scores)) for sub_id, score in scores.items()}


def pool_average(scores: list[float]) -> float:
    """Arithmetic mean of a pool of scores. `0.0` for an empty pool."""
    return round(mean(scores), 3) if scores else 0.0


def pool_median(scores: list[float]) -> float:
    """Median of a pool of scores. `0.0` for an empty pool."""
    return round(median(scores), 3) if scores else 0.0
