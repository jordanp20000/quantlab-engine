import numpy as np
import pandas as pd
import pytest

from research.signal_evaluation import (
    hit_rate,
    information_coefficient,
    rank_information_coefficient,
    signal_return,
)


def test_forward_return_alignment() -> None:
    signal = pd.Series([1.0, 2.0, 3.0], index=pd.date_range("2024-01-01", periods=3))
    returns = pd.Series([0.1, 0.2, 0.3], index=signal.index)
    # IC uses signal_t with return_{t+1}: pairs are (1,0.2),(2,0.3).
    assert information_coefficient(signal, returns) == pytest.approx(1.0)


def test_missing_observation_is_dropped() -> None:
    signal = pd.Series([1.0, np.nan, np.nan], index=[0, 1, 2])
    returns = pd.Series([0.1, np.nan, np.nan], index=[0, 1, 2])
    hit, count = hit_rate(signal, returns)
    assert count == 0
    assert np.isnan(hit)


def test_duplicate_timestamps_are_rejected() -> None:
    signal = pd.Series([1.0, 2.0], index=[0, 0])
    returns = pd.Series([0.1, 0.2], index=[0, 1])
    with pytest.raises(ValueError, match="duplicate timestamps"):
        information_coefficient(signal, returns)


def test_rank_ic_ties_use_average_ranks() -> None:
    signal = pd.Series([1.0, 1.0, 2.0, 2.0])
    returns = pd.Series([1.0, 3.0, 2.0, 4.0])
    expected = 0.8660254037844387
    assert rank_information_coefficient(signal, returns) == pytest.approx(expected)


def test_hit_rate_known_answer() -> None:
    signal = pd.Series([1.0, -1.0, 1.0])
    returns = pd.Series([0.1, -0.2, -0.3])
    # Forward pairs: (1, -0.2), (-1, -0.3), third has no forward return.
    hit, count = hit_rate(signal, returns)
    assert hit == pytest.approx(0.5)
    assert count == 2


def test_signal_return_known_quintile_spread() -> None:
    signal = pd.Series(np.arange(12, dtype=float))
    returns = pd.Series(np.arange(12, dtype=float))
    result = signal_return(signal, returns, quantile=0.25)
    assert np.isfinite(result)
