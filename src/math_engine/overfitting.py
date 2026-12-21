"""Backtest overfitting and data-snooping tests for QuantLab.

This module provides tools that ask whether a result is real or the product
of selection:

- Probabilistic Sharpe Ratio (PSR)
- Deflated Sharpe Ratio (DSR)
- Probability of Backtest Overfitting (PBO) via CSCV
- White's Reality Check
- Hansen's Superior Predictive Ability (SPA) test

References
----------
Bailey, D. H. and Lopez de Prado, M. (2014).  "The Deflated Sharpe Ratio:
Correcting for Selection Bias, Backtest Overfitting, and Non-Normality."
Journal of Portfolio Management, 40(5), 94-107.

Bailey, D. H., Borwein, J. M., Lopez de Prado, M., and Zhu, Q. J. (2017).
"The Probability of Backtest Overfitting." Journal of Computational Finance,
20(4), 39-69.

White, H. (2000).  "A Reality Check for Data Snooping." Econometrica,
68(5), 1097-1126.

Hansen, P. R. (2005).  "A Test for Superior Predictive Ability." Journal of
Business & Economic Statistics, 23(4), 365-380.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

from .statistical_evidence import default_block_size, moving_block_indices

EULER_GAMMA = 0.5772156649015329


def _clean_vector(values: Any, name: str = "returns") -> np.ndarray:
    """Return a finite 1-D float array."""
    if isinstance(values, pd.DataFrame):
        raise TypeError(f"{name} must be one-dimensional, not a DataFrame.")
    arr = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(dtype=float)
    arr = arr[np.isfinite(arr)]
    return arr


def _sharpe_per_period(values: np.ndarray) -> float:
    """Return the per-period Sharpe ratio, or ``nan`` if undefined."""
    if values.size < 2:
        return float("nan")
    std = float(np.std(values, ddof=1))
    if std == 0.0:
        return float("nan")
    return float(np.mean(values) / std)


def sharpe_ratio(returns: Any, periods_per_year: int = 252) -> float:
    """Return the annualized Sharpe ratio of a return series.

    The risk-free rate is assumed to be zero.  Returns ``nan`` when there
    are fewer than two observations or the standard deviation is zero.
    """
    values = _clean_vector(returns)
    sr = _sharpe_per_period(values)
    if not math.isfinite(sr):
        return float("nan")
    return sr * math.sqrt(periods_per_year)


def _psr_from_period_sr(
    values: np.ndarray,
    sr_period: float,
    benchmark_period: float,
) -> float:
    """Probabilistic Sharpe Ratio from a per-period Sharpe ratio."""
    n = values.size
    if n < 3 or not math.isfinite(sr_period) or not math.isfinite(benchmark_period):
        return float("nan")
    series = pd.Series(values)
    skew = float(series.skew())
    excess_kurt = float(series.kurt())
    if not math.isfinite(skew) or not math.isfinite(excess_kurt):
        return float("nan")
    pearson_kurt = excess_kurt + 3.0
    variance_term = (
        1.0
        - skew * sr_period
        + ((pearson_kurt - 1.0) / 4.0) * sr_period * sr_period
    )
    if variance_term <= 0.0:
        return float("nan")
    z_score = (sr_period - benchmark_period) * math.sqrt(n - 1.0) / math.sqrt(
        variance_term
    )
    return float(sp_stats.norm.cdf(z_score))


def probabilistic_sharpe_ratio(
    returns: Any,
    benchmark_sr: float = 0.0,
    periods_per_year: int = 252,
) -> float:
    """Probability that the true Sharpe ratio exceeds *benchmark_sr*.

    Parameters
    ----------
    returns : array-like
        Periodic return series.
    benchmark_sr : float
        Annualized benchmark Sharpe ratio.  Default 0.
    periods_per_year : int
        Periods in one year, used for annualization.  Default 252.

    Returns
    -------
    float
        Probability between 0 and 1.  ``nan`` if it cannot be computed.
    """
    values = _clean_vector(returns)
    sr_period = _sharpe_per_period(values)
    benchmark_period = benchmark_sr / math.sqrt(periods_per_year)
    return _psr_from_period_sr(values, sr_period, benchmark_period)


def expected_maximum_sharpe(
    n_trials: int,
    trial_sharpe_variance: float,
) -> float:
    """Expected maximum annualized Sharpe from *n_trials* with no skill.

    Uses the extreme-value approximation of Bailey and Lopez de Prado.
    *trial_sharpe_variance* is the variance of annualized Sharpes across
    trials.
    """
    if n_trials < 1:
        raise ValueError("n_trials must be at least 1.")
    if trial_sharpe_variance < 0:
        raise ValueError("trial_sharpe_variance must be non-negative.")
    if n_trials == 1:
        return 0.0
    sd = math.sqrt(trial_sharpe_variance)
    q1 = sp_stats.norm.ppf(1.0 - 1.0 / n_trials)
    q2 = sp_stats.norm.ppf(1.0 - 1.0 / (n_trials * math.e))
    return float(sd * ((1.0 - EULER_GAMMA) * q1 + EULER_GAMMA * q2))


def deflated_sharpe_ratio(
    returns: Any,
    n_trials: int = 1,
    benchmark_sr: float = 0.0,
    trial_sharpe_variance: float | None = None,
    periods_per_year: int = 252,
) -> float:
    """Return the Deflated Sharpe Ratio.

    The threshold is the benchmark Sharpe plus the expected maximum Sharpe
    from *n_trials* skill-less trials.  When *trial_sharpe_variance* is
    omitted, the null variance of the annualized Sharpe estimator is used:
    ``periods_per_year / (n - 1)``.

    A value of 0.95 or higher is the usual 5% significance threshold.
    """
    values = _clean_vector(returns)
    n = values.size
    if n < 3:
        return float("nan")
    if trial_sharpe_variance is None:
        trial_sharpe_variance = float(periods_per_year) / max(n - 1, 1)
    expected_max = expected_maximum_sharpe(n_trials, trial_sharpe_variance)
    sr_period = _sharpe_per_period(values)
    threshold_period = (benchmark_sr + expected_max) / math.sqrt(periods_per_year)
    return _psr_from_period_sr(values, sr_period, threshold_period)


def _column_sharpes(matrix: np.ndarray) -> np.ndarray:
    """Return per-period Sharpe ratios for each column of a 2-D array."""
    means = np.mean(matrix, axis=0)
    stds = np.std(matrix, axis=0, ddof=1)
    out = np.full(matrix.shape[1], -np.inf, dtype=float)
    valid = stds > 0
    out[valid] = means[valid] / stds[valid]
    return out


def probability_of_backtest_overfitting(
    returns_matrix: pd.DataFrame | np.ndarray,
    n_splits: int = 8,
) -> float:
    """Estimate the Probability of Backtest Overfitting (PBO).

    Uses combinatorially symmetric cross-validation.  Rows are observations
    and columns are strategy variants.  The best variant in each in-sample
    half is ranked on the out-of-sample half.  PBO is the share of splits
    where the selected variant lands at or below the out-of-sample median.

    Parameters
    ----------
    returns_matrix : DataFrame or 2-D array
        Return series for every variant.  Rows must align by time.
    n_splits : int
        Even number of contiguous time blocks.  Default 8.

    Returns
    -------
    float
        Probability between 0 and 1.  ``nan`` if there are too few rows or
        variants.
    """
    frame = pd.DataFrame(returns_matrix).apply(pd.to_numeric, errors="coerce")
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna()
    n_rows, n_strategies = frame.shape
    if n_splits % 2 != 0:
        raise ValueError("n_splits must be even.")
    if n_splits < 4:
        raise ValueError("n_splits must be at least 4.")
    if n_strategies < 2:
        raise ValueError("At least 2 strategy variants are needed.")
    if n_rows < n_splits * 2:
        return float("nan")

    matrix = frame.to_numpy(dtype=float)
    blocks = [block for block in np.array_split(np.arange(n_rows), n_splits) if block.size]
    if len(blocks) < n_splits:
        return float("nan")

    half = n_splits // 2
    combinations = list(itertools.combinations(range(n_splits), half))
    below_median = 0
    valid_splits = 0

    for in_sample_ids in combinations:
        out_sample_ids = [i for i in range(n_splits) if i not in in_sample_ids]
        is_rows = np.concatenate([blocks[i] for i in in_sample_ids])
        oos_rows = np.concatenate([blocks[i] for i in out_sample_ids])
        is_sharpes = _column_sharpes(matrix[is_rows])
        if not np.any(np.isfinite(is_sharpes)):
            continue
        best = int(np.argmax(is_sharpes))
        oos_sharpes = _column_sharpes(matrix[oos_rows])
        if not np.isfinite(oos_sharpes[best]):
            continue
        ranks = sp_stats.rankdata(oos_sharpes, method="average")
        relative_rank = float(ranks[best]) / (n_strategies + 1.0)
        if not 0.0 < relative_rank < 1.0:
            continue
        logit = math.log(relative_rank / (1.0 - relative_rank))
        valid_splits += 1
        if logit <= 0.0:
            below_median += 1

    if valid_splits == 0:
        return float("nan")
    return float(below_median / valid_splits)


@dataclass(frozen=True)
class RealityCheckResult:
    """Result of White's Reality Check or Hansen's SPA test."""

    method: str
    statistic: float
    p_value: float
    best_candidate: int
    n_candidates: int
    n_observations: int
    n_bootstrap: int
    block_size: int
    interpretation: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary representation."""
        return {
            "method": self.method,
            "statistic": _none_if_nonfinite(self.statistic),
            "p_value": _none_if_nonfinite(self.p_value),
            "best_candidate": self.best_candidate,
            "n_candidates": self.n_candidates,
            "n_observations": self.n_observations,
            "n_bootstrap": self.n_bootstrap,
            "block_size": self.block_size,
            "interpretation": self.interpretation,
        }


def _none_if_nonfinite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _prepare_candidates(
    candidates: pd.DataFrame | np.ndarray,
    benchmark: Any,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Align candidates and benchmark to finite rows."""
    frame = pd.DataFrame(candidates).apply(pd.to_numeric, errors="coerce")
    bench = pd.to_numeric(pd.Series(benchmark), errors="coerce")
    if len(frame) != len(bench):
        raise ValueError("candidates and benchmark must have the same length.")
    frame = frame.replace([np.inf, -np.inf], np.nan)
    bench = bench.replace([np.inf, -np.inf], np.nan)
    combined = frame.copy()
    combined["__benchmark__"] = bench.to_numpy()
    combined = combined.dropna()
    names = [str(col) for col in frame.columns]
    if combined.shape[0] < 3:
        raise ValueError("At least 3 aligned observations are needed.")
    if frame.shape[1] < 1:
        raise ValueError("At least 1 candidate is needed.")
    return (
        combined[frame.columns].to_numpy(dtype=float),
        combined["__benchmark__"].to_numpy(dtype=float),
        names,
    )


def _newey_west_mean_se(values: np.ndarray, max_lag: int | None = None) -> float:
    """Return a Newey-West standard error for the sample mean."""
    n = values.size
    if n < 2:
        return float("nan")
    centered = values - np.mean(values)
    gamma0 = float(np.dot(centered, centered) / n)
    if max_lag is None:
        max_lag = math.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))
    max_lag = max(0, min(max_lag, n - 1))
    long_run_var = gamma0
    for lag in range(1, max_lag + 1):
        weight = 1.0 - lag / (max_lag + 1.0)
        gamma = float(np.dot(centered[lag:], centered[:-lag]) / n)
        long_run_var += 2.0 * weight * gamma
    variance = max(long_run_var, 0.0) / n
    return math.sqrt(variance)


def _bootstrap_maxima(
    differentials: np.ndarray,
    n_bootstrap: int,
    block_size: int,
    seed: int,
    *,
    studentize: bool = False,
) -> np.ndarray:
    """Return bootstrap maxima of mean differentials."""
    n, n_candidates = differentials.shape
    means = np.mean(differentials, axis=0)
    centered = differentials - means
    rng = np.random.default_rng(seed)
    indices = moving_block_indices(n, block_size, n_bootstrap, rng)
    if studentize:
        ses = np.array([_newey_west_mean_se(differentials[:, k]) for k in range(n_candidates)])
        safe_ses = np.where(ses > 0, ses, np.inf)
        maxima = np.empty(n_bootstrap, dtype=float)
        for row in range(n_bootstrap):
            boot_means = np.mean(centered[indices[row]], axis=0)
            maxima[row] = np.max(boot_means / safe_ses)
        return maxima

    maxima = np.empty(n_bootstrap, dtype=float)
    for row in range(n_bootstrap):
        maxima[row] = np.max(np.mean(centered[indices[row]], axis=0))
    return maxima


def white_reality_check(
    candidates: pd.DataFrame | np.ndarray,
    benchmark: Any,
    *,
    n_bootstrap: int = 1000,
    block_size: int | None = None,
    seed: int = 42,
) -> RealityCheckResult:
    """Run White's Reality Check for data snooping.

    The null hypothesis is that no candidate has positive mean return
    difference versus the benchmark.  A circular block bootstrap preserves
    serial dependence and uses the same resampled dates for every candidate.
    """
    cand, bench, _ = _prepare_candidates(candidates, benchmark)
    n, k = cand.shape
    block = block_size or default_block_size(n)
    differentials = cand - bench[:, None]
    observed = float(np.max(np.mean(differentials, axis=0)))
    best = int(np.argmax(np.mean(differentials, axis=0)))
    maxima = _bootstrap_maxima(differentials, n_bootstrap, block, seed)
    p_value = float((1 + np.sum(maxima >= observed)) / (n_bootstrap + 1))
    supported = p_value < 0.05 and observed > 0
    interpretation = (
        "At least one candidate beats the benchmark after accounting for the "
        "number of candidates."
        if supported
        else "The best candidate is not significant after accounting for the "
        "number of candidates."
    )
    return RealityCheckResult(
        method="White's Reality Check",
        statistic=observed,
        p_value=p_value,
        best_candidate=best,
        n_candidates=k,
        n_observations=n,
        n_bootstrap=n_bootstrap,
        block_size=block,
        interpretation=interpretation,
    )


def hansen_spa_test(
    candidates: pd.DataFrame | np.ndarray,
    benchmark: Any,
    *,
    n_bootstrap: int = 1000,
    block_size: int | None = None,
    seed: int = 42,
) -> RealityCheckResult:
    """Run Hansen's Superior Predictive Ability (SPA) test.

    The statistic is the maximum studentized mean return difference versus
    the benchmark.  Standard errors use a Newey-West estimate.  The p-value
    is the bootstrap probability of a larger maximum under the centered null.
    """
    cand, bench, _ = _prepare_candidates(candidates, benchmark)
    n, k = cand.shape
    block = block_size or default_block_size(n)
    differentials = cand - bench[:, None]
    means = np.mean(differentials, axis=0)
    ses = np.array([_newey_west_mean_se(differentials[:, j]) for j in range(k)])
    safe_ses = np.where(ses > 0, ses, np.inf)
    studentized = means / safe_ses
    observed = float(np.max(studentized))
    best = int(np.argmax(studentized))
    maxima = _bootstrap_maxima(
        differentials,
        n_bootstrap,
        block,
        seed,
        studentize=True,
    )
    p_value = float((1 + np.sum(maxima >= observed)) / (n_bootstrap + 1))
    supported = p_value < 0.05 and observed > 0
    interpretation = (
        "At least one candidate has superior predictive ability after "
        "studentizing and accounting for the search."
        if supported
        else "No candidate shows significant superior predictive ability."
    )
    return RealityCheckResult(
        method="Hansen's SPA test",
        statistic=observed,
        p_value=p_value,
        best_candidate=best,
        n_candidates=k,
        n_observations=n,
        n_bootstrap=n_bootstrap,
        block_size=block,
        interpretation=interpretation,
    )


__all__ = [
    "RealityCheckResult",
    "deflated_sharpe_ratio",
    "expected_maximum_sharpe",
    "hansen_spa_test",
    "probabilistic_sharpe_ratio",
    "probability_of_backtest_overfitting",
    "sharpe_ratio",
    "white_reality_check",
]
