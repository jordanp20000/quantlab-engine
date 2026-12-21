"""Report-level risk analytics for QuantLab.

This module adds three analyses that sit beside the core risk metrics:

- **Stress and historical scenario analysis**: the worst observed period,
  worst rolling 5- and 20-period windows, and 2-sigma / 3-sigma down periods.
- **Monte Carlo portfolio simulation**: a seeded terminal-return distribution
  built from the observed mean and covariance.
- **Correlation and covariance**: return matrices when the dataset has two or
  more numeric return series.

These are descriptive and model-based diagnostics, not forecasts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from pandas_utils import as_series

PRICE_LEVEL_COLUMNS: frozenset[str] = frozenset(
    {
        "close",
        "adj_close",
        "adj close",
        "price",
        "midpoint",
        "mid_price",
        "midprice",
        "settle",
        "settlement",
        "nav",
    }
)
EXCLUDED_RETURN_COLUMNS: frozenset[str] = frozenset(
    {"open", "high", "low", "volume", "year", "month", "day", "weekday", "date"}
)


def _finite_or_none(value: Any) -> Any:
    """Recursively make a value JSON-safe, replacing non-finite floats with None."""
    if isinstance(value, dict):
        return {str(key): _finite_or_none(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite_or_none(item) for item in value]
    if isinstance(value, np.ndarray):
        return [_finite_or_none(item) for item in value.tolist()]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


@dataclass
class RiskAnalytics:
    """Container for extended risk analyses shown in the report."""

    stress_scenarios: list[dict[str, Any]] = field(default_factory=list)
    monte_carlo: dict[str, Any] = field(default_factory=dict)
    correlation_columns: list[str] = field(default_factory=list)
    correlation_matrix: dict[str, dict[str, float | None]] = field(default_factory=dict)
    covariance_matrix: dict[str, dict[str, float | None]] = field(default_factory=dict)
    n_matrix_observations: int = 0
    warnings: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary representation."""
        return _finite_or_none(
            {
                "stress_scenarios": self.stress_scenarios,
                "monte_carlo": self.monte_carlo,
                "correlation_columns": self.correlation_columns,
                "correlation_matrix": self.correlation_matrix,
                "covariance_matrix": self.covariance_matrix,
                "n_matrix_observations": self.n_matrix_observations,
                "warnings": self.warnings,
                "assumptions": self.assumptions,
                "metadata": self.metadata,
            }
        )


def _clean_series(returns: pd.Series) -> pd.Series:
    return (
        pd.to_numeric(returns, errors="coerce")
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )


def stress_scenarios(returns: pd.Series) -> list[dict[str, Any]]:
    """Return historical and sigma-based stress scenarios for one return series."""
    clean = _clean_series(returns)
    values = clean.to_numpy(dtype=float)
    if values.size == 0:
        return []

    rows: list[dict[str, Any]] = [
        {
            "scenario": "Worst observed period",
            "horizon_periods": 1,
            "cumulative_return": float(np.min(values)),
            "per_period_return": float(np.min(values)),
        }
    ]
    for horizon in (5, 20):
        if values.size < horizon:
            continue
        windows = [
            float(np.prod(1.0 + values[start : start + horizon]) - 1.0)
            for start in range(values.size - horizon + 1)
        ]
        worst = float(min(windows))
        per_period = (
            float((1.0 + worst) ** (1.0 / horizon) - 1.0) if worst > -1.0 else -1.0
        )
        rows.append(
            {
                "scenario": f"Worst {horizon}-period window",
                "horizon_periods": horizon,
                "cumulative_return": worst,
                "per_period_return": per_period,
            }
        )
    if values.size >= 2:
        mean = float(np.mean(values))
        std = float(np.std(values, ddof=1))
        if std > 0:
            rows.append(
                {
                    "scenario": "2-sigma down period",
                    "horizon_periods": 1,
                    "cumulative_return": mean - 2.0 * std,
                    "per_period_return": mean - 2.0 * std,
                }
            )
            rows.append(
                {
                    "scenario": "3-sigma down period",
                    "horizon_periods": 1,
                    "cumulative_return": mean - 3.0 * std,
                    "per_period_return": mean - 3.0 * std,
                }
            )
    return rows


def monte_carlo_risk(
    returns: pd.Series,
    *,
    horizon_steps: int = 20,
    n_scenarios: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Return a seeded Monte Carlo summary from the observed mean and variance."""
    clean = _clean_series(returns)
    if len(clean) < 2:
        return {}
    from quantlab.simulation import monte_carlo_portfolio

    frame = clean.to_frame(name="asset")
    means = frame.mean().to_numpy(dtype=float)
    covariance = frame.cov().to_numpy(dtype=float)
    try:
        result = monte_carlo_portfolio(
            means,
            covariance,
            [1.0],
            horizon_steps=int(horizon_steps),
            n_scenarios=int(n_scenarios),
            seed=int(seed),
        )
    except (ValueError, TypeError, FloatingPointError):
        return {}
    return {
        "horizon_steps": int(horizon_steps),
        "n_scenarios": int(n_scenarios),
        "seed": int(seed),
        "mean_return": float(result.mean_return),
        "median_return": float(result.median_return),
        "volatility": float(result.volatility),
        "var": float(result.var),
        "cvar": float(result.cvar),
        "probability_of_loss": float(result.probability_of_loss),
        "q05": float(result.quantiles.get("q05", float("nan"))),
        "q95": float(result.quantiles.get("q95", float("nan"))),
    }


def _series_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Return aligned return-like series from a dataset for matrix analysis."""
    if df is None or df.empty:
        return pd.DataFrame()
    numeric = df.select_dtypes(include="number")
    series_map: dict[str, pd.Series] = {}
    for column in numeric.columns:
        name = str(column)
        lowered = name.strip().lower()
        if lowered in EXCLUDED_RETURN_COLUMNS:
            continue
        values = _clean_series(as_series(numeric[column]))
        if lowered in PRICE_LEVEL_COLUMNS:
            values = values.pct_change(fill_method=None).replace(
                [np.inf, -np.inf], np.nan
            ).dropna()
        if values.empty:
            continue
        series_map[name] = values.rename(name)
    if not series_map:
        return pd.DataFrame()
    return pd.concat(series_map.values(), axis=1, join="inner").dropna()


def correlation_and_covariance(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return aligned series, correlation matrix, and covariance matrix."""
    frame = _series_frame(df)
    if frame.empty or frame.shape[1] < 2 or len(frame) < 3:
        return frame, pd.DataFrame(), pd.DataFrame()
    return frame, frame.corr(), frame.cov()


def build_risk_analytics(
    df: pd.DataFrame | None,
    returns: pd.Series,
) -> RiskAnalytics:
    """Build the extended risk analytics used by the research report."""
    clean = _clean_series(returns)
    analytics = RiskAnalytics(
        stress_scenarios=stress_scenarios(clean),
        monte_carlo=monte_carlo_risk(clean),
        assumptions=[
            "Stress scenarios use observed history and standard-deviation shocks.",
            "Monte Carlo assumes constant mean and covariance with normal period returns.",
            "Simulation and stress results are diagnostics, not forecasts.",
        ],
    )
    if len(clean) < 2:
        analytics.warnings.append(
            "At least two return observations are needed for stress and simulation analysis."
        )
    if not analytics.monte_carlo:
        analytics.warnings.append(
            "Monte Carlo simulation was skipped because the return series was too short."
        )

    if df is not None:
        frame, corr, cov = correlation_and_covariance(df)
        if not corr.empty:
            analytics.correlation_columns = [str(column) for column in frame.columns]
            analytics.correlation_matrix = {
                str(row): {
                    str(column): (float(value) if pd.notna(value) else None)
                    for column, value in corr.loc[row].items()
                }
                for row in corr.index
            }
            analytics.covariance_matrix = {
                str(row): {
                    str(column): (float(value) if pd.notna(value) else None)
                    for column, value in cov.loc[row].items()
                }
                for row in cov.index
            }
            analytics.n_matrix_observations = len(frame)
        else:
            analytics.warnings.append(
                "Correlation and covariance need at least two numeric return series."
            )
    return analytics


__all__ = [
    "RiskAnalytics",
    "build_risk_analytics",
    "correlation_and_covariance",
    "monte_carlo_risk",
    "stress_scenarios",
]
