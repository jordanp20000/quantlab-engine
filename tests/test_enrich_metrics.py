"""Tests for app.enrich_market_metrics — the metric-adding pipeline wiring.

Verifies that derived market-metric columns are added in a capability-gated,
dataset-agnostic way (order book, OHLCV, and generic datasets each get only
the metrics their columns support), that the input DataFrame is never
mutated, and that the dashboard snapshot reflects the enrichment.
"""

import math
from collections.abc import Callable
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from app import compute_liquidity_metrics, enrich_market_metrics, print_summary
from pandas_utils import as_series

_REGIMES = {"High Liquidity", "Low Liquidity", "Volatile", "Balanced"}


def _order_book_frame(n: int = 40) -> pd.DataFrame:
    """Build a small order-book-style dataset (asset-agnostic)."""
    rng = np.random.default_rng(42)
    base = rng.uniform(50_000, 60_000, size=n)
    data: dict[str, object] = {
        "system_time": pd.date_range("2024-01-01", periods=n, freq="min"),
        "midpoint": base,
        "spread": rng.uniform(0.5, 5.0, size=n),
        "buys": rng.integers(100, 1000, size=n),
        "sells": rng.integers(100, 1000, size=n),
    }
    for i in range(15):
        data[f"bids_notional_{i}"] = rng.uniform(1_000, 50_000, size=n)
        data[f"asks_notional_{i}"] = rng.uniform(1_000, 50_000, size=n)
    return pd.DataFrame(data)


def _ohlcv_frame(n: int = 40) -> pd.DataFrame:
    """Build a small OHLCV bar dataset (asset-agnostic)."""
    rng = np.random.default_rng(7)
    close = 100 + np.cumsum(rng.normal(0, 1, size=n))
    return pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="5min"),
        "open": close + rng.normal(0, 0.2, size=n),
        "high": close + abs(rng.normal(0, 0.5, size=n)),
        "low": close - abs(rng.normal(0, 0.5, size=n)),
        "close": close,
        "volume": rng.integers(1_000, 10_000, size=n),
    })


def _generic_frame(n: int = 30) -> pd.DataFrame:
    """Build a generic time-series dataset with no finance columns."""
    rng = np.random.default_rng(3)
    return pd.DataFrame({
        "observation_date": pd.date_range("2024-01-01", periods=n, freq="D"),
        "sensor_reading": rng.normal(20, 2, size=n),
        "site": ["alpha"] * n,
    })


class TestEnrichMarketMetricsOrderBook:
    """Order-book datasets receive the full derived-metric set."""

    def test_all_derived_columns_present(self) -> None:
        df = _order_book_frame()
        enriched = enrich_market_metrics(df)

        expected = {
            "returns", "volume_imbalance", "rolling_spread",
            "rolling_volatility", "total_bid_liquidity",
            "total_ask_liquidity", "order_book_imbalance",
            "liquidity_score", "market_regime",
        }
        assert expected.issubset(enriched.columns)

    def test_input_dataframe_not_mutated(self) -> None:
        df = _order_book_frame()
        original_columns = list(df.columns)
        enriched = enrich_market_metrics(df)

        assert list(df.columns) == original_columns
        assert enriched is not df

    def test_liquidity_score_in_valid_range(self) -> None:
        enriched = enrich_market_metrics(_order_book_frame())
        scores = as_series(enriched["liquidity_score"]).dropna()
        assert not scores.empty
        assert ((scores >= 0) & (scores <= 100)).all()

    def test_market_regime_values_valid(self) -> None:
        enriched = enrich_market_metrics(_order_book_frame())
        assert set(enriched["market_regime"].unique()).issubset(_REGIMES)


class TestEnrichMarketMetricsOhlcv:
    """OHLCV datasets get price metrics but no order-book metrics."""

    def test_price_metrics_added(self) -> None:
        enriched = enrich_market_metrics(_ohlcv_frame())
        assert "returns" in enriched.columns
        assert "rolling_volatility" in enriched.columns

    def test_order_book_metrics_absent(self) -> None:
        enriched = enrich_market_metrics(_ohlcv_frame())
        absent = {
            "rolling_spread", "volume_imbalance", "total_bid_liquidity",
            "liquidity_score", "market_regime",
        }
        assert absent.isdisjoint(enriched.columns)


class TestEnrichMarketMetricsGeneric:
    """Datasets without any recognized inputs get no derived columns."""

    def test_no_derived_columns_added(self) -> None:
        df = _generic_frame()
        enriched = enrich_market_metrics(df)
        assert list(enriched.columns) == list(df.columns)

    def test_generic_snapshot_graceful(self) -> None:
        df = _generic_frame()
        snapshot = compute_liquidity_metrics(enrich_market_metrics(df))
        assert snapshot["returns_count"] == 0
        assert snapshot["avg_spread"] is None
        assert snapshot["avg_liquidity_score"] is None
        assert snapshot["current_market_regime"] is None


class TestEnrichMarketMetricsPartial:
    """Missing optional inputs skip exactly their dependent metrics."""

    def test_order_book_without_spread_skips_score(self) -> None:
        df = _order_book_frame().drop(columns=["spread"])
        enriched = enrich_market_metrics(df)

        assert {"total_bid_liquidity", "total_ask_liquidity",
                "order_book_imbalance"}.issubset(enriched.columns)
        assert "liquidity_score" not in enriched.columns
        assert "market_regime" not in enriched.columns

    def test_invalid_depth_is_unavailable_not_zero(self) -> None:
        df = _order_book_frame(n=2)
        depth_cols = [
            f"{side}_notional_{level}"
            for side in ("bids", "asks")
            for level in range(15)
        ]
        df.loc[:, depth_cols] = np.nan
        df["spread"] = [np.nan, np.inf]

        enriched = enrich_market_metrics(df)

        assert bool(as_series(enriched["total_bid_liquidity"]).isna().all())
        assert bool(as_series(enriched["total_ask_liquidity"]).isna().all())
        assert bool(as_series(enriched["liquidity_score"]).isna().all())
        summary = compute_liquidity_metrics(enriched)
        assert summary["avg_spread"] is None
        assert summary["avg_liquidity_score"] is None

    def test_valid_order_book_rows_survive_other_invalid_rows(self) -> None:
        df = _order_book_frame(n=2)
        depth_cols = [
            f"{side}_notional_{level}"
            for side in ("bids", "asks")
            for level in range(15)
        ]
        df.loc[1, depth_cols] = np.nan
        df.loc[1, "spread"] = np.nan

        enriched = enrich_market_metrics(df)

        assert math.isfinite(float(enriched.loc[0, "liquidity_score"]))
        assert math.isnan(float(enriched.loc[1, "liquidity_score"]))
        summary = compute_liquidity_metrics(enriched)
        assert summary["avg_spread"] == float(df.loc[0, "spread"])
        assert math.isfinite(summary["avg_liquidity_score"])


def test_valid_zero_spread_and_liquidity_are_not_unavailable() -> None:
    summary = compute_liquidity_metrics(
        pd.DataFrame({"spread": [0.0], "liquidity_score": [0.0]})
    )

    assert summary["avg_spread"] == 0.0
    assert summary["avg_liquidity_score"] == 0.0


def test_cli_summary_explains_unavailable_microstructure_metrics(
    capsys: pytest.CaptureFixture[str],
) -> None:
    df = _ohlcv_frame()
    summary = {
        "classification": SimpleNamespace(dataset_type="OHLCV Market Data", confidence=1.0),
        "plan": SimpleNamespace(engines=[]),
    }
    research = {"score": None, "risk_result": None, "prob_result": None}

    print_summary(df, summary, research, metrics_df=enrich_market_metrics(df))
    output = capsys.readouterr().out

    assert "avg_spread: unavailable" in output
    assert "OHLCV prices are not used as a substitute" in output
    assert "avg_liquidity_score: unavailable" in output
    assert "missing spread, bid depth, ask depth" in output
    assert "avg_spread: nan" not in output
    assert "avg_liquidity_score: nan" not in output


class TestDashboardSnapshotWiring:
    """compute_liquidity_metrics reflects the enriched frame."""

    def test_returns_count_counts_non_nan(self) -> None:
        enriched = enrich_market_metrics(_order_book_frame())
        snapshot = compute_liquidity_metrics(enriched)
        assert snapshot["returns_count"] == len(enriched) - 1

    def test_liquidity_snapshot_populated(self) -> None:
        enriched = enrich_market_metrics(_order_book_frame())
        snapshot = compute_liquidity_metrics(enriched)
        assert not math.isnan(snapshot["avg_liquidity_score"])
        assert not math.isnan(snapshot["avg_rolling_volatility"])
        assert snapshot["current_market_regime"] in _REGIMES

    def test_enrichment_preserves_row_count(self) -> None:
        df = _order_book_frame()
        assert len(enrich_market_metrics(df)) == len(df)


@pytest.mark.parametrize("frame_factory", [_order_book_frame, _ohlcv_frame, _generic_frame])
def test_enrichment_warning_free(frame_factory: Callable[[], pd.DataFrame]) -> None:
    """Enrichment runs clean on every supported dataset shape."""
    enriched = enrich_market_metrics(frame_factory())
    assert isinstance(enriched, pd.DataFrame)
