"""Walk-forward predictive validation for QuantLab.

This module checks whether a simple return forecast adds value outside the
sample it was estimated on.  It runs a walk-forward loop: at each step the
forecast uses only earlier observations, then it is scored against the next
realised return.

The result covers:

- out-of-sample forecast errors (MAE, RMSE, bias);
- comparisons with two naive benchmarks (random walk and expanding mean);
- rolling directional accuracy and rolling information coefficient;
- signal stability (sign persistence and first-half vs second-half split);
- a gross long/flat rule on the forecast sign against buy and hold.

The tests are diagnostic.  They do not show that a strategy is profitable
after costs, and a simple forecast is not a trading recommendation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

PRICE_COLUMN_CANDIDATES: tuple[str, ...] = (
    "close",
    "midpoint",
    "price",
    "adj_close",
    "closing_price",
    "settle",
    "settlement",
)

CANDIDATE_MODEL = "Rolling mean return"
RANDOM_WALK_MODEL = "Random walk (zero forecast)"
EXPANDING_MEAN_MODEL = "Expanding mean return"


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


def _finite(value: Any) -> float | None:
    """Return a finite float, or ``None``."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


@dataclass
class PredictiveValidationResult:
    """Structured out-of-sample validation result."""

    column: str = ""
    n_observations: int = 0
    n_predictions: int = 0
    train_window: int = 0
    rolling_window: int = 0
    model: str = CANDIDATE_MODEL
    models: dict[str, dict[str, float | None]] = field(default_factory=dict)
    directional_accuracy: float | None = None
    rolling_accuracy: dict[str, float | None] = field(default_factory=dict)
    rolling_ic: dict[str, float | None] = field(default_factory=dict)
    signal_stability: dict[str, float | None] = field(default_factory=dict)
    sub_periods: list[dict[str, Any]] = field(default_factory=list)
    trading_simulation: dict[str, float | None] = field(default_factory=dict)
    oos_start: str = ""
    oos_end: str = ""
    warnings: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary representation."""
        return _finite_or_none(
            {
                "column": self.column,
                "n_observations": self.n_observations,
                "n_predictions": self.n_predictions,
                "train_window": self.train_window,
                "rolling_window": self.rolling_window,
                "model": self.model,
                "models": self.models,
                "directional_accuracy": self.directional_accuracy,
                "rolling_accuracy": self.rolling_accuracy,
                "rolling_ic": self.rolling_ic,
                "signal_stability": self.signal_stability,
                "sub_periods": self.sub_periods,
                "trading_simulation": self.trading_simulation,
                "oos_start": self.oos_start,
                "oos_end": self.oos_end,
                "warnings": self.warnings,
                "assumptions": self.assumptions,
                "metadata": self.metadata,
            }
        )


def _directional_accuracy(forecast: np.ndarray, realized: np.ndarray) -> float:
    """Return the share of periods where forecast and realised sign agree.

    A zero forecast has no direction, so it is skipped.  When every forecast
    is zero (for example the random-walk benchmark) the result is ``nan``.
    """
    if forecast.size == 0:
        return float("nan")
    nonzero = forecast != 0
    if not np.any(nonzero):
        return float("nan")
    matches = np.sign(forecast[nonzero]) == np.sign(realized[nonzero])
    return float(np.mean(matches))


def _forecast_metrics(forecast: np.ndarray, realized: np.ndarray) -> dict[str, float]:
    """Return forecast error and directional metrics for one model."""
    if forecast.size == 0:
        return {
            "mae": float("nan"),
            "rmse": float("nan"),
            "bias": float("nan"),
            "directional_accuracy": float("nan"),
        }
    error = forecast - realized
    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "bias": float(np.mean(error)),
        "directional_accuracy": _directional_accuracy(forecast, realized),
    }


def _rolling_hit_rate(
    forecast: np.ndarray, realized: np.ndarray, window: int
) -> np.ndarray:
    """Return rolling directional accuracy values, skipping zero forecasts."""
    if window < 1 or forecast.size < window:
        return np.array([], dtype=float)
    values: list[float] = []
    for start in range(forecast.size - window + 1):
        window_forecast = forecast[start : start + window]
        window_realized = realized[start : start + window]
        accuracy = _directional_accuracy(window_forecast, window_realized)
        if math.isfinite(accuracy):
            values.append(accuracy)
    return np.array(values, dtype=float)


def _rolling_ic(forecast: np.ndarray, realized: np.ndarray, window: int) -> np.ndarray:
    """Return rolling correlation between forecast and realised returns."""
    if window < 3 or forecast.size < window:
        return np.array([], dtype=float)
    values: list[float] = []
    for start in range(forecast.size - window + 1):
        left = forecast[start : start + window]
        right = realized[start : start + window]
        if np.std(left) == 0 or np.std(right) == 0:
            continue
        corr = float(np.corrcoef(left, right)[0, 1])
        if math.isfinite(corr):
            values.append(corr)
    return np.array(values, dtype=float)


def _summarize(values: np.ndarray) -> dict[str, float | None]:
    """Summarize a rolling series."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return {"mean": None, "min": None, "max": None, "share_positive": None}
    return {
        "mean": float(np.mean(finite)),
        "min": float(np.min(finite)),
        "max": float(np.max(finite)),
        "share_positive": float(np.mean(finite > 0.0)),
    }


def _sub_period(
    label: str, forecast: np.ndarray, realized: np.ndarray
) -> dict[str, Any]:
    metrics = _forecast_metrics(forecast, realized)
    return {
        "period": label,
        "predictions": int(forecast.size),
        "hit_rate": metrics["directional_accuracy"],
        "rmse": metrics["rmse"],
        "mae": metrics["mae"],
    }


def walk_forward_validation(
    returns: pd.Series,
    *,
    column: str = "",
    train_window: int = 60,
    rolling_window: int = 20,
    test_step: int = 1,
) -> PredictiveValidationResult:
    """Run a walk-forward out-of-sample check on a return series.

    At each step the forecast is the mean of the previous *train_window*
    returns.  The forecast is compared with the next realised return and
    with a random-walk forecast (zero) and an expanding-mean forecast.
    """
    clean = (
        pd.to_numeric(returns, errors="coerce")
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )
    values = clean.to_numpy(dtype=float)
    n = values.size
    assumptions = [
        "Forecasts use only observations available before the target period.",
        "The candidate model is the mean of the previous training-window returns.",
        "Benchmarks are a random walk (zero forecast) and an expanding mean.",
        "Trading simulation is gross of commissions, slippage, and taxes.",
    ]
    result = PredictiveValidationResult(
        column=column,
        n_observations=n,
        train_window=max(0, int(train_window)),
        rolling_window=max(0, int(rolling_window)),
        assumptions=assumptions,
    )

    if n < 20:
        result.warnings = [
            "At least 20 return observations are needed for walk-forward validation."
        ]
        return result
    test_step = max(test_step, 1)

    effective_train = max(5, min(int(train_window), max(5, n // 3)))
    result.train_window = effective_train
    result.rolling_window = max(5, min(int(rolling_window), max(5, n // 4)))

    candidate: list[float] = []
    random_walk: list[float] = []
    expanding: list[float] = []
    realized: list[float] = []
    positions: list[int] = []

    for target in range(effective_train, n, test_step):
        history = values[:target]
        forecast = float(np.mean(values[target - effective_train : target]))
        realized_value = float(values[target])
        candidate.append(forecast)
        random_walk.append(0.0)
        expanding.append(float(np.mean(history)))
        realized.append(realized_value)
        positions.append(1 if forecast > 0 else 0)

    candidate_arr = np.asarray(candidate, dtype=float)
    realized_arr = np.asarray(realized, dtype=float)
    if candidate_arr.size == 0:
        result.warnings = ["Walk-forward loop produced no predictions."]
        return result

    result.n_predictions = int(candidate_arr.size)
    result.oos_start = str(clean.index[effective_train])
    result.oos_end = str(clean.index[-1])

    result.models = {
        result.model: _forecast_metrics(candidate_arr, realized_arr),
        RANDOM_WALK_MODEL: _forecast_metrics(
            np.asarray(random_walk, dtype=float), realized_arr
        ),
        EXPANDING_MEAN_MODEL: _forecast_metrics(
            np.asarray(expanding, dtype=float), realized_arr
        ),
    }
    result.directional_accuracy = result.models[result.model]["directional_accuracy"]

    window = result.rolling_window
    hit_rates = _rolling_hit_rate(candidate_arr, realized_arr, window)
    rolling_accuracy = _summarize(hit_rates)
    if rolling_accuracy["share_positive"] is not None:
        rolling_accuracy["share_above_half"] = float(np.mean(hit_rates > 0.5))
    else:
        rolling_accuracy["share_above_half"] = None
    result.rolling_accuracy = rolling_accuracy

    ic_values = _rolling_ic(candidate_arr, realized_arr, window)
    result.rolling_ic = _summarize(ic_values)

    signs = np.sign(candidate_arr)
    nonzero = signs[signs != 0]
    if nonzero.size >= 2:
        sign_persistence = float(np.mean(nonzero[1:] == nonzero[:-1]))
    else:
        sign_persistence = float("nan")
    result.signal_stability = {
        "sign_persistence": sign_persistence,
        "share_long": float(np.mean(np.asarray(positions, dtype=float) > 0)),
        "rolling_ic_mean": result.rolling_ic.get("mean"),
        "rolling_ic_share_positive": result.rolling_ic.get("share_positive"),
    }

    midpoint = candidate_arr.size // 2
    if midpoint >= 1:
        first = _sub_period(
            "First half", candidate_arr[:midpoint], realized_arr[:midpoint]
        )
        second = _sub_period(
            "Second half", candidate_arr[midpoint:], realized_arr[midpoint:]
        )
        result.sub_periods = [first, second]
        result.signal_stability["first_half_hit_rate"] = first["hit_rate"]
        result.signal_stability["second_half_hit_rate"] = second["hit_rate"]
        if first["hit_rate"] is not None and second["hit_rate"] is not None:
            result.signal_stability["hit_rate_change"] = float(
                second["hit_rate"] - first["hit_rate"]
            )
        else:
            result.signal_stability["hit_rate_change"] = None

    position_arr = np.asarray(positions, dtype=float)
    strategy_returns = position_arr * realized_arr
    strategy_total = float(np.prod(1.0 + strategy_returns) - 1.0)
    buy_hold_total = float(np.prod(1.0 + realized_arr) - 1.0)
    result.trading_simulation = {
        "strategy_total_return": strategy_total,
        "buy_hold_total_return": buy_hold_total,
        "excess_total_return": strategy_total - buy_hold_total,
        "strategy_mean_return": float(np.mean(strategy_returns)),
        "buy_hold_mean_return": float(np.mean(realized_arr)),
        "average_position": float(np.mean(position_arr)),
    }

    result.warnings = [
        "Forecast errors are measured in return units per period.",
        "Trading results ignore costs and show only the gross signal value.",
    ]
    if result.n_predictions < 30:
        result.warnings.append(
            "Fewer than 30 out-of-sample predictions; treat accuracy as unstable."
        )
    return result


def build_predictive_validation(
    df: pd.DataFrame,
    *,
    column: str | None = None,
    train_window: int = 60,
    rolling_window: int = 20,
) -> PredictiveValidationResult | None:
    """Build a walk-forward result from a price-like column in *df*.

    Returns ``None`` when the frame has no usable price column.  Short
    series return a result with a warning instead of raising.
    """
    if column is None:
        column = next(
            (name for name in PRICE_COLUMN_CANDIDATES if name in df.columns), None
        )
    if column is None or column not in df.columns:
        return None

    prices = (
        pd.to_numeric(df[column], errors="coerce")
        .replace([np.inf, -np.inf], np.nan)
        .dropna()
    )
    if len(prices) < 2:
        return PredictiveValidationResult(
            column=column,
            n_observations=len(prices),
            warnings=["At least 20 return observations are needed for walk-forward validation."],
        )
    returns = prices.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).dropna()
    return walk_forward_validation(
        returns,
        column=column,
        train_window=train_window,
        rolling_window=rolling_window,
    )


__all__ = [
    "CANDIDATE_MODEL",
    "EXPANDING_MEAN_MODEL",
    "PRICE_COLUMN_CANDIDATES",
    "RANDOM_WALK_MODEL",
    "PredictiveValidationResult",
    "build_predictive_validation",
    "walk_forward_validation",
]
