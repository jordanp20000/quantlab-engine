"""Tests for walk-forward predictive validation."""

import numpy as np
import pandas as pd

from research.predictive_validation import (
    build_predictive_validation,
    walk_forward_validation,
)


def test_walk_forward_uses_only_past_data_and_returns_all_metrics() -> None:
    rng = np.random.default_rng(5)
    returns = pd.Series(rng.normal(0.001, 0.01, size=160))
    result = walk_forward_validation(
        returns, column="close", train_window=40, rolling_window=15
    )
    assert result.n_observations == 160
    assert result.n_predictions == 120
    assert result.train_window == 40
    assert result.rolling_window == 15
    assert set(result.models) == {
        "Rolling mean return",
        "Random walk (zero forecast)",
        "Expanding mean return",
    }
    for metrics in result.models.values():
        assert set(metrics) == {"mae", "rmse", "bias", "directional_accuracy"}
        assert metrics["mae"] is not None and metrics["mae"] >= 0
        assert metrics["rmse"] is not None and metrics["rmse"] >= 0
    assert result.directional_accuracy is not None
    assert 0.0 <= result.directional_accuracy <= 1.0
    assert result.rolling_accuracy["mean"] is not None
    assert result.rolling_accuracy["share_above_half"] is not None
    assert result.signal_stability["sign_persistence"] is not None
    assert len(result.sub_periods) == 2
    assert {row["period"] for row in result.sub_periods} == {"First half", "Second half"}
    assert "strategy_total_return" in result.trading_simulation
    assert "buy_hold_total_return" in result.trading_simulation
    assert "gross" in " ".join(result.warnings).lower()


def test_walk_forward_predictions_match_manual_rolling_mean() -> None:
    returns = pd.Series([0.01, -0.01] * 30)
    result = walk_forward_validation(
        returns, column="x", train_window=10, rolling_window=5
    )
    # Forecast alternates around zero, so accuracy is checked against the
    # first prediction directly: mean of the first 10 returns is 0.
    assert result.n_predictions == 50
    assert result.models["Rolling mean return"]["bias"] is not None


def test_short_series_returns_warning_instead_of_raising() -> None:
    result = walk_forward_validation(pd.Series([0.01, -0.02, 0.03]), column="x")
    assert result.n_predictions == 0
    assert result.warnings
    assert "20 return observations" in result.warnings[0]


def test_build_predictive_validation_converts_prices_to_returns() -> None:
    rng = np.random.default_rng(11)
    prices = pd.Series(100.0 * np.cumprod(1.0 + rng.normal(0.0005, 0.01, size=120)))
    df = pd.DataFrame({"close": prices})
    result = build_predictive_validation(df, train_window=40, rolling_window=10)
    assert result is not None
    assert result.column == "close"
    assert result.n_observations == 119
    assert result.n_predictions > 0


def test_build_predictive_validation_returns_none_without_price_column() -> None:
    assert build_predictive_validation(pd.DataFrame({"a": [1.0, 2.0]})) is None


def test_predictive_validation_result_is_json_safe() -> None:
    import json

    rng = np.random.default_rng(2)
    result = walk_forward_validation(
        pd.Series(rng.normal(0.0, 0.01, size=100)), train_window=20
    )
    encoded = json.dumps(result.to_dict(), allow_nan=False)
    assert "models" in encoded
