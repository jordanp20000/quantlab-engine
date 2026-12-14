#!/usr/bin/env python3
"""Research signal evaluation for QuantLab."""


import numpy as np
import pandas as pd


def _align_signal_and_returns(
    signal: pd.Series,
    returns: pd.Series,
) -> tuple[pd.Series, pd.Series]:
    if not isinstance(signal, pd.Series) or not isinstance(returns, pd.Series):
        raise TypeError("signal and returns must be pandas Series.")
    if signal.index.has_duplicates or returns.index.has_duplicates:
        raise ValueError("signal and returns indices must not contain duplicate timestamps.")
    aligned_returns = returns.shift(-1)
    combined = pd.concat([signal, aligned_returns], axis=1, join="inner").dropna()
    if combined.empty:
        return pd.Series(dtype=float), pd.Series(dtype=float)
    return combined.iloc[:, 0], combined.iloc[:, 1]


def information_coefficient(signal: pd.Series, returns: pd.Series) -> float:
    """Information Coefficient: corr(signal_t, R_{t+1})."""
    signal_values_series, return_values_series = _align_signal_and_returns(signal, returns)
    if len(signal_values_series) < 2:
        return float("nan")
    signal_values = signal_values_series.values
    return_values = return_values_series.values
    if np.var(signal_values) == 0 or np.var(return_values) == 0:
        return float("nan")
    return float(np.corrcoef(signal_values, return_values)[0, 1])


def rank_information_coefficient(signal: pd.Series, returns: pd.Series) -> float:
    """Rank Information Coefficient: corr(rank(signal_t), R_{t+1})."""
    signal_values_series, return_values_series = _align_signal_and_returns(signal, returns)
    if len(signal_values_series) < 2:
        return float("nan")
    signal_ranks = signal_values_series.rank(method="average")
    return_ranks = return_values_series.rank(method="average")
    if signal_ranks.nunique() < 2 or return_ranks.nunique() < 2:
        return float("nan")
    return float(signal_ranks.corr(return_ranks, method="pearson"))


def ic_stability(
    signal: pd.Series,
    returns: pd.Series,
    window: int | None = None,
) -> float:
    """IC stability: fraction of available periods where IC is positive."""
    signal_values_series, return_values_series = _align_signal_and_returns(signal, returns)
    if len(signal_values_series) < 2:
        return float("nan")
    if window is None:
        ic = information_coefficient(signal, returns)
        return float(np.mean(ic > 0)) if np.isfinite(ic) else float("nan")
    if window < 2:
        raise ValueError("window must be at least 2.")
    positive = []
    for start in range(len(signal_values_series) - window + 1):
        s = signal_values_series.iloc[start:start + window]
        r = return_values_series.iloc[start:start + window]
        if np.var(s.to_numpy()) == 0 or np.var(r.to_numpy()) == 0:
            continue
        ic = float(np.corrcoef(s.to_numpy(), r.to_numpy())[0, 1])
        if np.isfinite(ic):
            positive.append(ic > 0)
    return float(np.mean(positive)) if positive else float("nan")


def hit_rate(signal: pd.Series, returns: pd.Series) -> tuple[float, int]:
    """Hit Rate: fraction of times signal * return > 0."""
    signal_values_series, return_values_series = _align_signal_and_returns(signal, returns)
    if len(signal_values_series) < 1:
        return (float("nan"), 0)
    signal_values = signal_values_series.values
    return_values = return_values_series.values
    n = len(signal_values)
    correct = float(np.sum(np.sign(signal_values) * np.sign(return_values) > 0))
    hit_rate_value = correct / n if n > 0 else float("nan")
    return (hit_rate_value, n)


def coverage(non_missing: int, total: int) -> tuple[float, bool]:
    """Coverage: non-missing / (N * T)."""
    if total <= 0:
        return (float("nan"), False)
    cov = non_missing / total
    sparse_warning = cov < 0.30
    return (cov, sparse_warning)


def signal_return(signal: pd.Series, returns: pd.Series, quantile: float = 0.2) -> float:
    r"""Signal Return: quintile spread.

    Signal Return: quintile spread = mean(R | signal \in top q) - mean(R | signal \in bottom q).
    """
    signal_values_series, return_values_series = _align_signal_and_returns(signal, returns)
    if len(signal_values_series) < 10:
        return float("nan")
    signal_values = signal_values_series.values
    return_values = return_values_series.values
    q = int(len(signal_values) * quantile)
    if q < 1:
        return float("nan")
    top_threshold = np.percentile(signal_values, 100 * (1 - quantile))
    bottom_threshold = np.percentile(signal_values, 100 * quantile)
    top_returns = return_values[signal_values >= top_threshold]
    bottom_returns = return_values[signal_values <= bottom_threshold]
    if len(top_returns) == 0 or len(bottom_returns) == 0:
        return float("nan")
    return float(np.mean(top_returns) - np.mean(bottom_returns))


__all__ = [
    "coverage",
    "hit_rate",
    "ic_stability",
    "information_coefficient",
    "rank_information_coefficient",
    "signal_return",
]
