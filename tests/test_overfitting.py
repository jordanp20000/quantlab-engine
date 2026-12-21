"""Tests for backtest overfitting and data-snooping tests."""

import math

import numpy as np
import pandas as pd
import pytest

from math_engine.overfitting import (
    deflated_sharpe_ratio,
    expected_maximum_sharpe,
    hansen_spa_test,
    probabilistic_sharpe_ratio,
    probability_of_backtest_overfitting,
    white_reality_check,
)


def test_probabilistic_sharpe_ratio_orders_positive_and_negative_series() -> None:
    rng = np.random.default_rng(10)
    good = rng.normal(0.002, 0.01, size=500)
    bad = rng.normal(-0.002, 0.01, size=500)
    assert probabilistic_sharpe_ratio(good) > 0.95
    assert probabilistic_sharpe_ratio(bad) < 0.05


def test_deflated_sharpe_ratio_falls_with_more_trials() -> None:
    rng = np.random.default_rng(12)
    returns = rng.normal(0.002, 0.01, size=500)
    one = deflated_sharpe_ratio(returns, n_trials=1)
    many = deflated_sharpe_ratio(returns, n_trials=1000)
    assert math.isfinite(one) and math.isfinite(many)
    assert one >= many
    assert 0.0 <= many <= 1.0


def test_expected_maximum_sharpe_grows_with_trials() -> None:
    values = [expected_maximum_sharpe(n, 0.25) for n in (1, 10, 100, 1000)]
    assert values == sorted(values)
    assert values[0] == 0.0


def test_probability_of_backtest_overfitting_flags_consistent_winner() -> None:
    rng = np.random.default_rng(14)
    n = 240
    noise = rng.normal(0.0, 0.01, size=(n, 6))
    noise[:, 0] += 0.004
    pbo = probability_of_backtest_overfitting(pd.DataFrame(noise), n_splits=8)
    assert 0.0 <= pbo <= 1.0
    assert pbo < 0.5


def test_probability_of_backtest_overfitting_rejects_bad_input() -> None:
    matrix = np.zeros((40, 2))
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(matrix, n_splits=7)
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(np.zeros((40, 1)), n_splits=8)


def test_white_reality_check_detects_strong_candidate() -> None:
    rng = np.random.default_rng(16)
    n = 300
    benchmark = rng.normal(0.0, 0.01, size=n)
    candidates = rng.normal(0.0, 0.01, size=(n, 5))
    candidates[:, 2] += 0.006
    result = white_reality_check(
        candidates,
        benchmark,
        n_bootstrap=300,
        seed=9,
    )
    assert result.best_candidate == 2
    assert result.p_value < 0.05
    assert result.statistic > 0
    assert "accounting for the number of candidates" in result.interpretation


def test_hansen_spa_detects_strong_candidate() -> None:
    rng = np.random.default_rng(18)
    n = 300
    benchmark = rng.normal(0.0, 0.01, size=n)
    candidates = rng.normal(0.0, 0.01, size=(n, 5))
    candidates[:, 1] += 0.008
    result = hansen_spa_test(candidates, benchmark, n_bootstrap=300, seed=9)
    assert result.best_candidate == 1
    assert result.p_value < 0.05
    assert result.to_dict()["method"] == "Hansen's SPA test"


def test_reality_check_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        white_reality_check(np.zeros((20, 2)), np.zeros(19))
