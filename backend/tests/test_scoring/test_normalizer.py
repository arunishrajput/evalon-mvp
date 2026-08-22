"""Tests for `app/scoring/normalizer.py`: percentile edge cases, ties, empty pools.

Per `04-BUILD-PLAN.md` Phase 9: pool sizes 1, 2, 3, 47, and an all-tied pool —
none of these may raise, divide by zero, or produce `NaN`.
"""

from __future__ import annotations

from app.scoring.normalizer import compute_percentile, compute_rank, pool_average, pool_median, rank_pool


def test_pool_of_one() -> None:
    assert compute_rank(50.0, [50.0]) == 1
    assert compute_percentile(50.0, [50.0]) == 0.0  # nobody strictly below


def test_pool_of_two() -> None:
    pool = [80.0, 40.0]
    assert compute_rank(80.0, pool) == 1
    assert compute_rank(40.0, pool) == 2
    assert compute_percentile(80.0, pool) == 50.0
    assert compute_percentile(40.0, pool) == 0.0


def test_pool_of_three() -> None:
    pool = [90.0, 60.0, 30.0]
    assert compute_rank(90.0, pool) == 1
    assert compute_rank(60.0, pool) == 2
    assert compute_rank(30.0, pool) == 3
    assert compute_percentile(90.0, pool) == 66.67  # 2 of 3 strictly below
    assert compute_percentile(60.0, pool) == 33.33
    assert compute_percentile(30.0, pool) == 0.0


def test_pool_of_47_no_crash_and_within_bounds() -> None:
    pool = [float(i) for i in range(47)]  # 0..46, all distinct
    for score in pool:
        rank = compute_rank(score, pool)
        percentile = compute_percentile(score, pool)
        assert 1 <= rank <= 47
        assert 0.0 <= percentile <= 100.0
    # the top score is rank 1 with the highest percentile
    assert compute_rank(46.0, pool) == 1
    assert compute_percentile(46.0, pool) == round(46 / 47 * 100, 2)


def test_all_tied_scores_no_crash() -> None:
    """Everyone tied: nobody is strictly below anyone, so percentile is 0 for all — a
    documented, non-crashing edge case, not a bug."""
    pool = [50.0, 50.0, 50.0]
    for score in pool:
        assert compute_rank(score, pool) == 1
        assert compute_percentile(score, pool) == 0.0


def test_empty_pool_no_crash() -> None:
    assert compute_percentile(50.0, []) == 0.0
    assert compute_rank(50.0, []) == 1
    assert rank_pool({}) == {}
    assert pool_average([]) == 0.0
    assert pool_median([]) == 0.0


def test_rank_pool_matches_individual_computations() -> None:
    scores = {"a": 90.0, "b": 60.0, "c": 30.0}
    ranked = rank_pool(scores)
    assert ranked["a"] == (1, compute_percentile(90.0, list(scores.values())))
    assert ranked["b"] == (2, compute_percentile(60.0, list(scores.values())))
    assert ranked["c"] == (3, compute_percentile(30.0, list(scores.values())))


def test_pool_average_and_median() -> None:
    assert pool_average([10.0, 20.0, 30.0]) == 20.0
    assert pool_median([10.0, 20.0, 30.0]) == 20.0
    assert pool_median([10.0, 20.0, 30.0, 40.0]) == 25.0
