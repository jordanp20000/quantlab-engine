"""Scenario analysis and simulation tools for the QuantLab SDK.

These tools are explicitly model-based research utilities, not forecasts or
guarantees.  Parametric simulations assume the supplied distributions and
covariance structure are valid for the scenario being evaluated.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from .exceptions import QuantLabAnalysisError, QuantLabDataError

_MAX_HORIZON_STEPS = 100_000
_MAX_SCENARIOS = 1_000_000
_MAX_BLOCK_SIZE = 100_000


def _finite_vector(values: Any, name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    arr = arr.ravel()
    if arr.size == 0 or not np.isfinite(arr).all():
        raise QuantLabDataError(f"{name} must contain finite values.")
    return arr


def _validate_weights(weights: Any, n_assets: int) -> np.ndarray:
    w = _finite_vector(weights, "weights")
    if w.size != n_assets:
        raise QuantLabDataError("weights length must match the asset count.")
    if (w < 0).any():
        raise QuantLabDataError("simulation weights must be non-negative.")
    if not math.isclose(float(w.sum()), 1.0, rel_tol=1e-7, abs_tol=1e-8):
        raise QuantLabDataError("simulation weights must sum to 1.0.")
    return w


def _tail_metrics(values: np.ndarray, confidence_level: float) -> dict[str, float]:
    if not 0 < confidence_level < 1:
        raise QuantLabDataError("confidence_level must be between 0 and 1.")
    quantile = float(np.quantile(values, 1.0 - confidence_level))
    tail = values[values <= quantile]
    return {
        "var": quantile,
        "cvar": float(tail.mean()) if tail.size else quantile,
        "probability_of_loss": float(np.mean(values < 0)),
    }


@dataclass
class MonteCarloResult:
    terminal_values: np.ndarray
    terminal_returns: np.ndarray
    mean_return: float
    median_return: float
    volatility: float
    var: float
    cvar: float
    probability_of_loss: float
    quantiles: dict[str, float]
    seed: int
    assumptions: list[str]
    warnings: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "terminal_values": self.terminal_values.tolist(),
            "terminal_returns": self.terminal_returns.tolist(),
            "mean_return": self.mean_return,
            "median_return": self.median_return,
            "volatility": self.volatility,
            "var": self.var,
            "cvar": self.cvar,
            "probability_of_loss": self.probability_of_loss,
            "quantiles": self.quantiles,
            "seed": self.seed,
            "assumptions": self.assumptions,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


@dataclass
class ScenarioResult:
    portfolio_returns: pd.Series
    mean_return: float
    volatility: float
    cumulative_return: float
    var: float
    cvar: float
    probability_of_loss: float
    quantiles: dict[str, float]
    assumptions: list[str]
    warnings: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "portfolio_returns": self.portfolio_returns.to_dict(),
            "mean_return": self.mean_return,
            "volatility": self.volatility,
            "cumulative_return": self.cumulative_return,
            "var": self.var,
            "cvar": self.cvar,
            "probability_of_loss": self.probability_of_loss,
            "quantiles": self.quantiles,
            "assumptions": self.assumptions,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


def monte_carlo_portfolio(
    mean_returns: Any,
    covariance: Any,
    weights: Any,
    *,
    initial_value: float = 1.0,
    horizon_steps: int = 252,
    n_scenarios: int = 10000,
    confidence_level: float = 0.95,
    seed: int | None = None,
) -> MonteCarloResult:
    """Simulate terminal portfolio values using multivariate normal returns."""
    if not math.isfinite(initial_value) or initial_value <= 0:
        raise QuantLabDataError("initial_value must be finite and positive.")
    if horizon_steps < 1 or n_scenarios < 2:
        raise QuantLabDataError("horizon_steps and n_scenarios must be positive.")
    if horizon_steps > _MAX_HORIZON_STEPS:
        raise QuantLabDataError(
            f"horizon_steps must not exceed {_MAX_HORIZON_STEPS}."
        )
    if n_scenarios > _MAX_SCENARIOS:
        raise QuantLabDataError(
            f"n_scenarios must not exceed {_MAX_SCENARIOS}."
        )

    mu = _finite_vector(mean_returns, "mean_returns")
    w = _validate_weights(weights, mu.size)
    cov = np.asarray(covariance, dtype=float)
    if cov.shape != (mu.size, mu.size):
        raise QuantLabDataError("covariance dimensions must match mean_returns.")
    if not np.isfinite(cov).all():
        raise QuantLabDataError("covariance must contain only finite values.")
    if not np.allclose(cov, cov.T, rtol=1e-8, atol=1e-10):
        raise QuantLabDataError("covariance must be symmetric.")
    eigenvalues = np.linalg.eigvalsh(cov)
    scale = max(1.0, float(np.max(np.abs(cov))))
    if float(eigenvalues.min()) < -1e-8 * scale:
        raise QuantLabDataError("covariance must be positive semidefinite.")

    eigenvalues = np.maximum(eigenvalues, 0.0)
    eigenvectors = np.linalg.eigh(cov)[1]
    psd_cov = (eigenvectors * eigenvalues) @ eigenvectors.T
    if seed is not None and not isinstance(seed, int):
        raise QuantLabDataError("seed must be an integer or None.")
    rng = np.random.default_rng(seed)

    terminal_returns = np.empty(n_scenarios)
    terminal_values = np.empty(n_scenarios)
    for i in range(n_scenarios):
        simulated_asset_returns = rng.multivariate_normal(
            mu,
            psd_cov,
            size=horizon_steps,
            check_valid="raise",
        )
        portfolio_returns = simulated_asset_returns @ w
        compound = float(np.prod(1.0 + portfolio_returns))
        terminal_value = initial_value * compound
        terminal_values[i] = terminal_value
        terminal_returns[i] = terminal_value / initial_value - 1.0

    tail = _tail_metrics(terminal_returns, confidence_level)
    quantiles = {
        "q05": float(np.quantile(terminal_returns, 0.05)),
        "q25": float(np.quantile(terminal_returns, 0.25)),
        "q50": float(np.quantile(terminal_returns, 0.50)),
        "q75": float(np.quantile(terminal_returns, 0.75)),
        "q95": float(np.quantile(terminal_returns, 0.95)),
    }
    warnings = []
    if seed is None:
        warnings.append("No random seed was supplied; results are not repeatable.")
    if float(eigenvalues.min()) < 1e-10:
        warnings.append("Near-singular covariance used a positive-semidefinite projection.")

    return MonteCarloResult(
        terminal_values=terminal_values,
        terminal_returns=terminal_returns,
        mean_return=float(terminal_returns.mean()),
        median_return=float(np.median(terminal_returns)),
        volatility=float(terminal_returns.std(ddof=1)),
        var=tail["var"],
        cvar=tail["cvar"],
        probability_of_loss=tail["probability_of_loss"],
        quantiles=quantiles,
        seed=-1 if seed is None else seed,
        assumptions=[
            "Independent, multivariate-normally distributed period returns.",
            "Constant supplied mean return vector and covariance.",
            "Returns compound multiplicatively.",
            "Simulation results are not forecasts or guarantees.",
        ],
        warnings=warnings,
        metadata={
            "initial_value": initial_value,
            "horizon_steps": horizon_steps,
            "n_scenarios": n_scenarios,
            "confidence_level": confidence_level,
            "seed": seed,
            "weights": w.tolist(),
        },
    )


def historical_scenario(
    historical_returns: pd.DataFrame,
    weights: Any,
    *,
    confidence_level: float = 0.95,
) -> ScenarioResult:
    """Calculate a portfolio outcome from observed historical asset returns."""
    if not isinstance(historical_returns, pd.DataFrame):
        raise QuantLabDataError("historical_returns must be a pandas DataFrame.")
    if historical_returns.empty:
        raise QuantLabDataError("historical_returns must contain at least one observation.")
    if not np.isfinite(historical_returns.to_numpy(dtype=float)).all():
        raise QuantLabDataError("historical_returns must contain finite numeric values.")
    w = _validate_weights(weights, historical_returns.shape[1])
    portfolio_returns = pd.Series(
        historical_returns.to_numpy(dtype=float) @ w,
        index=historical_returns.index,
        name="portfolio_return",
    )
    if portfolio_returns.empty:
        raise QuantLabAnalysisError("historical scenario contains no observations.")
    tail = _tail_metrics(portfolio_returns.to_numpy(), confidence_level)
    quantiles = {
        f"q{int(q * 100):02d}": float(portfolio_returns.quantile(q))
        for q in (0.05, 0.25, 0.50, 0.75, 0.95)
    }
    cumulative = float(np.prod(1.0 + portfolio_returns.to_numpy()) - 1.0)
    return ScenarioResult(
        portfolio_returns=portfolio_returns,
        mean_return=float(portfolio_returns.mean()),
        volatility=float(portfolio_returns.std(ddof=1)) if len(portfolio_returns) > 1 else 0.0,
        cumulative_return=cumulative,
        var=tail["var"],
        cvar=tail["cvar"],
        probability_of_loss=tail["probability_of_loss"],
        quantiles=quantiles,
        assumptions=[
            "Future outcomes are represented by observed historical periods.",
            "Observed periods are assumed representative of the scenario.",
            "Returns compound multiplicatively.",
        ],
        warnings=["Historical scenario is not a forecast."],
        metadata={
            "confidence_level": confidence_level,
            "weights": w.tolist(),
            "n_observations": len(portfolio_returns),
        },
    )


def hypothetical_scenario(
    asset_returns: pd.DataFrame,
    weights: Any,
    shocks: Mapping[str, float] | pd.Series,
) -> ScenarioResult:
    """Apply additive per-asset shocks to a historical return DataFrame."""
    if not isinstance(asset_returns, pd.DataFrame):
        raise QuantLabDataError("asset_returns must be a pandas DataFrame.")
    w = _validate_weights(weights, asset_returns.shape[1])
    shock_map = shocks.to_dict() if isinstance(shocks, pd.Series) else dict(shocks)
    unknown = [column for column in shock_map if column not in asset_returns.columns]
    missing = [column for column in asset_returns.columns if column not in shock_map]
    if unknown:
        raise QuantLabDataError(f"shocks contain unknown asset columns: {unknown}")
    if missing:
        raise QuantLabDataError(f"shocks must specify every asset: {missing}")
    if not all(math.isfinite(float(shock_map[column])) for column in asset_returns.columns):
        raise QuantLabDataError("all shocks must be finite.")

    shocked = asset_returns.copy()
    for column in shocked.columns:
        shocked[column] = shocked[column] + float(shock_map[column])
    if not np.isfinite(shocked.to_numpy(dtype=float)).all():
        raise QuantLabDataError("hypothetical scenario produced non-finite returns.")
    result = historical_scenario(shocked, w)
    result.assumptions = [
        "Hypothetical additive shocks are applied uniformly to every observation.",
        "No transaction costs, liquidity changes, or market impact are modeled.",
        "Hypothetical results are stress scenarios, not forecasts.",
    ]
    result.metadata["shocks"] = {column: float(shock_map[column]) for column in asset_returns.columns}
    return result


def bootstrap_portfolio(
    historical_returns: pd.DataFrame,
    weights: Any,
    *,
    n_samples: int = 10000,
    horizon_steps: int = 252,
    block_size: int = 1,
    confidence_level: float = 0.95,
    seed: int | None = None,
) -> MonteCarloResult:
    """Bootstrap portfolio paths, with optional block resampling."""
    if not isinstance(historical_returns, pd.DataFrame):
        raise QuantLabDataError("historical_returns must be a pandas DataFrame.")
    if historical_returns.empty:
        raise QuantLabDataError("historical_returns must contain at least one observation.")
    if not np.isfinite(historical_returns.to_numpy(dtype=float)).all():
        raise QuantLabDataError("historical_returns must contain finite numeric values.")
    if block_size < 1 or horizon_steps < 1 or n_samples < 2:
        raise QuantLabDataError("block_size, horizon_steps, and n_samples must be positive.")
    if horizon_steps > _MAX_HORIZON_STEPS:
        raise QuantLabDataError(
            f"horizon_steps must not exceed {_MAX_HORIZON_STEPS}."
        )
    if n_samples > _MAX_SCENARIOS:
        raise QuantLabDataError(f"n_samples must not exceed {_MAX_SCENARIOS}.")
    if block_size > _MAX_BLOCK_SIZE:
        raise QuantLabDataError(
            f"block_size must not exceed {_MAX_BLOCK_SIZE}."
        )
    w = _validate_weights(weights, historical_returns.shape[1])
    rng = np.random.default_rng(seed)
    observations = historical_returns.to_numpy(dtype=float)
    n_observations = len(observations)
    terminal_returns = np.empty(n_samples)
    terminal_values = np.empty(n_samples)

    for i in range(n_samples):
        sampled = []
        while sum(len(block) for block in sampled) < horizon_steps:
            start = int(rng.integers(0, n_observations))
            block = observations[start:min(start + block_size, n_observations)]
            sampled.append(block)
        path = np.vstack(sampled)[:horizon_steps]
        portfolio_path = path @ w
        terminal_values[i] = float(np.prod(1.0 + portfolio_path))
        terminal_returns[i] = terminal_values[i] - 1.0

    tail = _tail_metrics(terminal_returns, confidence_level)
    quantiles = {
        f"q{int(q * 100):02d}": float(np.quantile(terminal_returns, q))
        for q in (0.05, 0.25, 0.50, 0.75, 0.95)
    }
    return MonteCarloResult(
        terminal_values=terminal_values,
        terminal_returns=terminal_returns,
        mean_return=float(terminal_returns.mean()),
        median_return=float(np.median(terminal_returns)),
        volatility=float(terminal_returns.std(ddof=1)),
        var=tail["var"],
        cvar=tail["cvar"],
        probability_of_loss=tail["probability_of_loss"],
        quantiles=quantiles,
        seed=-1 if seed is None else seed,
        assumptions=[
            "Future paths are resampled from observed return periods.",
            f"Block size is {block_size}; block size 1 is ordinary IID bootstrap.",
            "Returns compound multiplicatively.",
        ],
        warnings=[] if seed is not None else ["No random seed was supplied; results are not repeatable."],
        metadata={
            "n_observations": n_observations,
            "n_samples": n_samples,
            "horizon_steps": horizon_steps,
            "block_size": block_size,
            "confidence_level": confidence_level,
            "seed": seed,
            "weights": w.tolist(),
        },
    )


def portfolio_stress_test(
    historical_returns: pd.DataFrame,
    weights: Any,
    scenarios: Mapping[str, Mapping[str, float]],
) -> dict[str, ScenarioResult]:
    """Evaluate named additive stress scenarios against one portfolio."""
    results: dict[str, ScenarioResult] = {}
    for name, shocks in scenarios.items():
        results[str(name)] = hypothetical_scenario(historical_returns, weights, shocks)
    if not results:
        raise QuantLabDataError("at least one named stress scenario is required.")
    return results


def scenario_comparison(results: Mapping[str, ScenarioResult]) -> pd.DataFrame:
    """Create a compact, machine-readable comparison of scenario results."""
    rows = []
    for name, result in results.items():
        rows.append({
            "scenario": name,
            "mean_return": result.mean_return,
            "volatility": result.volatility,
            "cumulative_return": result.cumulative_return,
            "var": result.var,
            "cvar": result.cvar,
            "probability_of_loss": result.probability_of_loss,
        })
    return pd.DataFrame(rows).set_index("scenario")


def sensitivity_analysis(
    historical_returns: pd.DataFrame,
    weights: Any,
    asset: str,
    shock_levels: Any,
) -> pd.DataFrame:
    """Compare cumulative and tail outcomes across additive shocks for one asset."""
    if asset not in historical_returns.columns:
        raise QuantLabDataError(f"asset '{asset}' was not found in historical_returns.")
    levels = _finite_vector(shock_levels, "shock_levels")
    rows = []
    for level in levels:
        shocks = dict.fromkeys(historical_returns.columns, 0.0)
        shocks[asset] = float(level)
        result = hypothetical_scenario(historical_returns, weights, shocks)
        rows.append({
            "shock": float(level),
            "mean_return": result.mean_return,
            "cumulative_return": result.cumulative_return,
            "volatility": result.volatility,
            "var": result.var,
            "cvar": result.cvar,
            "probability_of_loss": result.probability_of_loss,
        })
    return pd.DataFrame(rows).set_index("shock")


__all__ = [
    "MonteCarloResult",
    "ScenarioResult",
    "bootstrap_portfolio",
    "historical_scenario",
    "hypothetical_scenario",
    "monte_carlo_portfolio",
    "portfolio_stress_test",
    "scenario_comparison",
    "sensitivity_analysis",
]
