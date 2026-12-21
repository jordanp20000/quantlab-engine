"""Tests for the extended report-level risk analytics."""

import json

import numpy as np
import pandas as pd
import pytest

from research.risk_analytics import (
    build_risk_analytics,
    correlation_and_covariance,
    monte_carlo_risk,
    stress_scenarios,
)


def test_stress_scenarios_include_historical_and_sigma_rows() -> None:
    rng = np.random.default_rng(7)
    returns = pd.Series(rng.normal(0.001, 0.02, size=120))
    rows = stress_scenarios(returns)
    names = [row["scenario"] for row in rows]
    assert "Worst observed period" in names
    assert "Worst 5-period window" in names
    assert "Worst 20-period window" in names
    assert "2-sigma down period" in names
    assert "3-sigma down period" in names
    worst = rows[0]
    assert worst["cumulative_return"] == pytest.approx(float(returns.min()))
    for row in rows:
        assert row["cumulative_return"] <= 0


def test_monte_carlo_risk_is_seeded_and_complete() -> None:
    rng = np.random.default_rng(8)
    returns = pd.Series(rng.normal(0.0005, 0.01, size=150))
    first = monte_carlo_risk(returns, horizon_steps=10, n_scenarios=50, seed=3)
    second = monte_carlo_risk(returns, horizon_steps=10, n_scenarios=50, seed=3)
    assert first == second
    assert first["horizon_steps"] == 10
    assert first["n_scenarios"] == 50
    assert first["q05"] <= first["median_return"] <= first["q95"]
    assert first["cvar"] <= first["var"]
    assert 0.0 <= first["probability_of_loss"] <= 1.0


def test_correlation_and_covariance_for_two_return_series() -> None:
    rng = np.random.default_rng(9)
    df = pd.DataFrame(
        {
            "A": rng.normal(0.0, 0.01, size=100),
            "B": rng.normal(0.0, 0.01, size=100),
        }
    )
    frame, corr, cov = correlation_and_covariance(df)
    assert list(frame.columns) == ["A", "B"]
    assert corr.shape == (2, 2)
    assert cov.shape == (2, 2)
    assert corr.loc["A", "A"] == pytest.approx(1.0)
    assert cov.loc["A", "A"] == pytest.approx(cov.loc["A", "A"])


def test_single_series_dataset_warns_for_correlation() -> None:
    rng = np.random.default_rng(10)
    df = pd.DataFrame({"close": 100.0 * np.cumprod(1.0 + rng.normal(0, 0.01, 80))})
    analytics = build_risk_analytics(df, df["close"].pct_change().dropna())
    assert analytics.stress_scenarios
    assert analytics.monte_carlo
    assert analytics.correlation_columns == []
    assert any("two numeric return series" in item for item in analytics.warnings)


def test_risk_analytics_to_dict_is_json_safe() -> None:
    rng = np.random.default_rng(11)
    df = pd.DataFrame(
        {
            "A": rng.normal(0.0, 0.01, size=100),
            "B": rng.normal(0.0, 0.01, size=100),
        }
    )
    analytics = build_risk_analytics(df, df["A"])
    encoded = json.dumps(analytics.to_dict(), allow_nan=False)
    assert "stress_scenarios" in encoded
    assert "correlation_matrix" in encoded
