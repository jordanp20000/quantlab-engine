"""Evidence findings for the QuantLab statistical engine.

The descriptive functions in :mod:`math_engine.statistics` return numbers.
This module turns those numbers into structured findings that state:

- what is being claimed;
- the estimate and its uncertainty interval;
- the test and p-value;
- the false-discovery-rate adjusted q-value;
- whether the evidence supports the claim.

The public entry point is :func:`build_evidence_findings`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sp_stats

# Column names that usually hold price levels rather than stationary values.
PRICE_LIKE_COLUMNS: frozenset[str] = frozenset(
    {
        "open",
        "high",
        "low",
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


@dataclass(frozen=True)
class Finding:
    """A single evidence-backed statistical claim.

    Attributes
    ----------
    claim : str
        Plain-language claim being tested.
    column : str
        Column or series the claim applies to.
    basis : str
        What data was used, for example ``"level"`` or ``"simple_return"``.
    estimate : float or None
        Point estimate.
    ci_lower, ci_upper : float or None
        Confidence interval bounds.  ``None`` when unavailable.
    test : str
        Name of the statistical test.
    statistic : float or None
        Test statistic or other score.
    p_value : float or None
        Raw p-value.
    q_value : float or None
        Benjamini-Hochberg adjusted p-value.
    n : int
        Number of observations used.
    verdict : str
        One of ``supported``, ``weak``, ``not_supported``, or ``unclear``.
    rule : str
        Decision rule used for the verdict.  ``two_condition`` requires the
        adjusted q-value and the interval to agree.  ``q_only`` uses the
        adjusted q-value alone, for tests that have no interval.
    interpretation : str
        Plain-language reading of the result.
    warnings : list of str
        Limits of the evidence.
    metadata : dict
        Additional machine-readable details.
    """

    claim: str
    column: str
    basis: str = "level"
    estimate: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    test: str = ""
    statistic: float | None = None
    p_value: float | None = None
    q_value: float | None = None
    n: int = 0
    verdict: str = "unclear"
    rule: str = "two_condition"
    interpretation: str = ""
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe dictionary representation."""
        return {
            "claim": self.claim,
            "column": self.column,
            "basis": self.basis,
            "estimate": _finite_or_none(self.estimate),
            "ci_lower": _finite_or_none(self.ci_lower),
            "ci_upper": _finite_or_none(self.ci_upper),
            "test": self.test,
            "statistic": _finite_or_none(self.statistic),
            "p_value": _finite_or_none(self.p_value),
            "q_value": _finite_or_none(self.q_value),
            "n": self.n,
            "verdict": self.verdict,
            "rule": self.rule,
            "interpretation": self.interpretation,
            "warnings": list(self.warnings),
            "metadata": dict(self.metadata),
        }


def _finite_or_none(value: Any) -> float | None:
    """Convert a value to a finite float, or ``None``."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


# ---------------------------------------------------------------------------
# Multiple-testing correction
# ---------------------------------------------------------------------------


def benjamini_hochberg(p_values: Iterable[float | None]) -> list[float | None]:
    """Return Benjamini-Hochberg adjusted p-values (q-values).

    Missing or non-finite p-values stay ``None`` and are not counted in the
    number of tests.
    """
    values = list(p_values)
    indexed = [
        (index, float(p))
        for index, p in enumerate(values)
        if p is not None and math.isfinite(float(p))
    ]
    result: list[float | None] = [None] * len(values)
    if not indexed:
        return result

    m = len(indexed)
    ranked = sorted(indexed, key=lambda item: item[1])
    adjusted = [0.0] * m
    running = 1.0
    for position in range(m - 1, -1, -1):
        _, p = ranked[position]
        rank = position + 1
        running = min(running, p * m / rank)
        adjusted[position] = min(running, 1.0)
    for (index, _), q in zip(ranked, adjusted):
        result[index] = float(q)
    return result


# ---------------------------------------------------------------------------
# Time-series helpers
# ---------------------------------------------------------------------------


def is_price_like(column: str) -> bool:
    """Return ``True`` when a column name usually holds a price level."""
    return str(column).strip().lower() in PRICE_LIKE_COLUMNS


def analysis_series(
    series: pd.Series,
    *,
    column: str = "",
    use_returns: bool = True,
) -> tuple[pd.Series, str]:
    """Return the series to analyse and a label for its basis.

    Price-like columns are converted to simple returns when *use_returns*
    is true.  Other columns are used at level.
    """
    clean = pd.to_numeric(series, errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    )
    if use_returns and is_price_like(column):
        returns = clean.pct_change(fill_method=None).replace(
            [np.inf, -np.inf], np.nan
        )
        return returns.dropna(), "simple_return"
    return clean.dropna(), "level"


def moving_block_indices(
    n: int,
    block_size: int,
    n_bootstrap: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Draw circular moving-block bootstrap index rows of length *n*."""
    if n <= 0:
        raise ValueError("n must be positive")
    block_size = max(1, min(int(block_size), n))
    n_blocks = math.ceil(n / block_size)
    starts = rng.integers(0, n, size=(n_bootstrap, n_blocks))
    offsets = np.arange(block_size)
    indices = (starts[:, :, None] + offsets[None, None, :]) % n
    return indices.reshape(n_bootstrap, n_blocks * block_size)[:, :n]


def default_block_size(n: int) -> int:
    """Rule-of-thumb block length: cube root of the sample size."""
    return max(1, math.ceil(n ** (1.0 / 3.0))) if n > 0 else 1


def block_bootstrap_ci(
    series: pd.Series,
    statistic: Callable[[np.ndarray], float] | None = None,
    *,
    n_bootstrap: int = 400,
    block_size: int | None = None,
    alpha: float = 0.05,
    seed: int = 42,
) -> tuple[float | None, float | None, np.ndarray]:
    """Return a percentile confidence interval from a block bootstrap.

    Returns ``(lower, upper, bootstrap_statistics)``.  Bounds are ``None``
    when the series is too short or the statistic is not finite.
    """
    clean = pd.to_numeric(series, errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    ).dropna()
    values = clean.to_numpy(dtype=float)
    n = values.size
    if n < 3 or n_bootstrap < 1:
        return None, None, np.array([], dtype=float)

    stat_fn = statistic or (lambda sample: float(np.mean(sample)))
    block = block_size or default_block_size(n)
    rng = np.random.default_rng(seed)
    indices = moving_block_indices(n, block, n_bootstrap, rng)
    bootstrap_values = np.empty(n_bootstrap, dtype=float)
    for row in range(n_bootstrap):
        try:
            bootstrap_values[row] = stat_fn(values[indices[row]])
        except (ValueError, TypeError, ZeroDivisionError, FloatingPointError):
            bootstrap_values[row] = np.nan

    finite = bootstrap_values[np.isfinite(bootstrap_values)]
    if finite.size == 0:
        return None, None, bootstrap_values
    lower, upper = np.quantile(finite, [alpha / 2.0, 1.0 - alpha / 2.0])
    return float(lower), float(upper), bootstrap_values


def ljung_box_test(series: pd.Series, lags: int = 10) -> tuple[float, float]:
    """Return the Ljung-Box Q statistic and p-value for serial correlation."""
    clean = pd.to_numeric(series, errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    ).dropna()
    n = len(clean)
    if n < 3:
        return float("nan"), float("nan")
    lags = max(1, min(int(lags), n - 1))
    q_stat = 0.0
    used = 0
    for lag in range(1, lags + 1):
        corr = clean.autocorr(lag=lag)
        if np.isfinite(corr):
            q_stat += corr * corr / (n - lag)
            used += 1
    if used == 0:
        return float("nan"), float("nan")
    q_stat *= n * (n + 2)
    p_value = float(sp_stats.chi2.sf(q_stat, used))
    return float(q_stat), p_value


RULE_TWO_CONDITION = "two_condition"
RULE_Q_ONLY = "q_only"


def _verdict(
    p_value: float | None,
    q_value: float | None,
    ci: tuple[float | None, float | None],
    rule: str = RULE_TWO_CONDITION,
) -> str:
    """Classify evidence strength with the rule that fits the test.

    Tests with an interval (mean, serial correlation) use
    ``two_condition``: both the adjusted q-value and the interval must
    agree.  Tests without an interval (normality / Jarque-Bera) use
    ``q_only`` and are judged on the adjusted q-value alone.
    """
    has_q = q_value is not None and math.isfinite(q_value)
    has_p = p_value is not None and math.isfinite(p_value)

    if rule == RULE_Q_ONLY:
        if has_q:
            return "supported" if q_value < 0.05 else "not_supported"
        if has_p:
            return "supported" if p_value < 0.05 else "not_supported"
        return "unclear"

    lower, upper = ci
    excludes_zero = (
        lower is not None
        and upper is not None
        and math.isfinite(lower)
        and math.isfinite(upper)
        and (lower > 0 or upper < 0)
    )

    if not has_q and not has_p and lower is None:
        return "unclear"
    if has_q and q_value < 0.05 and excludes_zero:
        return "supported"
    if (has_q and q_value < 0.05) or (has_p and p_value < 0.05) or excludes_zero:
        return "weak"
    return "not_supported"


def _mean_finding(
    column: str,
    series: pd.Series,
    basis: str,
    *,
    n_bootstrap: int,
    block_size: int | None,
    alpha: float,
    seed: int,
) -> Finding:
    values = series.to_numpy(dtype=float)
    n = values.size
    warnings: list[str] = []
    if n < 3:
        return Finding(
            claim=f"{column}: mean is different from zero",
            column=column,
            basis=basis,
            n=n,
            verdict="unclear",
            interpretation="Not enough observations to test the mean.",
            warnings=["At least 3 observations are needed."],
        )

    estimate = float(np.mean(values))
    lower, upper, _ = block_bootstrap_ci(
        series,
        n_bootstrap=n_bootstrap,
        block_size=block_size,
        alpha=alpha,
        seed=seed,
    )
    if n >= 2 and np.std(values, ddof=1) > 0:
        t_result = sp_stats.ttest_1samp(values, 0.0)
        statistic = float(t_result.statistic)
        p_value = float(t_result.pvalue)
    elif n >= 2:
        statistic, p_value = 0.0, 1.0
    else:
        statistic, p_value = None, None

    if np.std(values, ddof=1) == 0:
        warnings.append("Series is constant; the mean test is not informative.")
    warnings.append(
        "The t-test assumes independent observations.  Use the interval as "
        "the primary guide for dependent series."
    )
    return Finding(
        claim=f"{column}: mean is different from zero",
        column=column,
        basis=basis,
        estimate=estimate,
        ci_lower=lower,
        ci_upper=upper,
        test="one-sample t-test",
        statistic=statistic,
        p_value=p_value,
        n=n,
        interpretation=(
            f"Mean {basis} is {estimate:.6g} with a "
            f"{1 - alpha:.0%} block-bootstrap interval "
            f"[{_format_bound(lower)}, {_format_bound(upper)}]."
        ),
        warnings=warnings,
        metadata={"block_bootstrap_samples": n_bootstrap, "seed": seed},
    )


def _autocorrelation_finding(
    column: str,
    series: pd.Series,
    basis: str,
    *,
    n_bootstrap: int,
    block_size: int | None,
    alpha: float,
    seed: int,
) -> Finding:
    values = series.to_numpy(dtype=float)
    n = values.size
    if n < 5:
        return Finding(
            claim=f"{column}: serial correlation is present",
            column=column,
            basis=basis,
            n=n,
            verdict="unclear",
            interpretation="Not enough observations to test serial correlation.",
            warnings=["At least 5 observations are needed."],
        )

    lag_one = float(pd.Series(values).autocorr(lag=1))
    lags = min(10, max(1, n // 5))
    q_stat, p_value = ljung_box_test(pd.Series(values), lags=lags)

    def lag_one_stat(sample: np.ndarray) -> float:
        left = sample[:-1]
        right = sample[1:]
        if left.size < 2 or np.std(left) == 0 or np.std(right) == 0:
            return float("nan")
        return float(np.corrcoef(left, right)[0, 1])

    lower, upper, _ = block_bootstrap_ci(
        pd.Series(values),
        statistic=lag_one_stat,
        n_bootstrap=n_bootstrap,
        block_size=block_size,
        alpha=alpha,
        seed=seed + 1,
    )
    warnings: list[str] = []
    if np.std(values, ddof=1) == 0:
        warnings.append("Series is constant; autocorrelation is undefined.")
    return Finding(
        claim=f"{column}: serial correlation is present",
        column=column,
        basis=basis,
        estimate=lag_one,
        ci_lower=lower,
        ci_upper=upper,
        test=f"Ljung-Box test (lags=1..{lags})",
        statistic=q_stat,
        p_value=p_value,
        n=n,
        interpretation=(
            f"Lag-1 autocorrelation is {lag_one:.4f} with interval "
            f"[{_format_bound(lower)}, {_format_bound(upper)}]; "
            f"Ljung-Box p-value is {_format_p(p_value)}."
        ),
        warnings=warnings,
        metadata={"lags": lags, "seed": seed + 1},
    )


def _normality_finding(
    column: str,
    series: pd.Series,
    basis: str,
) -> Finding:
    values = series.to_numpy(dtype=float)
    n = values.size
    if n < 8:
        return Finding(
            claim=f"{column}: distribution departs from normality",
            column=column,
            basis=basis,
            n=n,
            verdict="unclear",
            interpretation="Not enough observations to test normality.",
            warnings=["At least 8 observations are needed."],
        )

    excess_kurtosis = float(pd.Series(values).kurt())
    skew = float(pd.Series(values).skew())
    jb = sp_stats.jarque_bera(values)
    statistic = float(jb.statistic)
    p_value = float(jb.pvalue)
    return Finding(
        claim=f"{column}: distribution departs from normality",
        column=column,
        basis=basis,
        estimate=excess_kurtosis,
        test="Jarque-Bera test",
        statistic=statistic,
        p_value=p_value,
        n=n,
        rule=RULE_Q_ONLY,
        interpretation=(
            f"Excess kurtosis is {excess_kurtosis:.4f} and skewness is "
            f"{skew:.4f}; Jarque-Bera p-value is {_format_p(p_value)}."
        ),
        warnings=["Large samples can make small departures significant."],
        metadata={"skewness": skew, "excess_kurtosis": excess_kurtosis},
    )


def _format_bound(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.6g}"


def _format_p(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "n/a"
    return f"{value:.4g}"


def _apply_fdr(family: list[Finding]) -> None:
    """Set q-values with Benjamini-Hochberg; Finding is frozen, so replace."""
    q_values = benjamini_hochberg([finding.p_value for finding in family])
    for index, finding in enumerate(family):
        q = q_values[index]
        if q is not None:
            family[index] = Finding(
                **{
                    **finding.__dict__,
                    "q_value": q,
                }
            )


def _finalize(family: list[Finding]) -> list[Finding]:
    """Attach q-values and verdicts to one test family."""
    _apply_fdr(family)
    finalized: list[Finding] = []
    for finding in family:
        q = finding.q_value
        verdict = _verdict(
            finding.p_value,
            q,
            (finding.ci_lower, finding.ci_upper),
            rule=finding.rule,
        )
        finalized.append(
            Finding(
                **{
                    **finding.__dict__,
                    "verdict": verdict,
                }
            )
        )
    return finalized


def build_evidence_findings(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    *,
    window: int = 20,  # kept for API symmetry; findings do not use rolling windows
    n_bootstrap: int = 400,
    block_size: int | None = None,
    alpha: float = 0.05,
    seed: int = 42,
    use_returns: bool = True,
) -> list[Finding]:
    """Build evidence findings for numeric columns in *df*.

    Findings cover mean, serial correlation, and normality.  Multiple-testing
    correction is applied within each family across columns.
    """
    del window
    if columns is None:
        columns = df.select_dtypes(include="number").columns.tolist()
    else:
        columns = [col for col in columns if col in df.columns]

    mean_family: list[Finding] = []
    autocorr_family: list[Finding] = []
    normality_family: list[Finding] = []

    for index, column in enumerate(columns):
        raw = df[column]
        if not isinstance(raw, pd.Series):
            continue
        series, basis = analysis_series(raw, column=column, use_returns=use_returns)
        column_seed = seed + index * 10
        mean_family.append(
            _mean_finding(
                column,
                series,
                basis,
                n_bootstrap=n_bootstrap,
                block_size=block_size,
                alpha=alpha,
                seed=column_seed,
            )
        )
        autocorr_family.append(
            _autocorrelation_finding(
                column,
                series,
                basis,
                n_bootstrap=n_bootstrap,
                block_size=block_size,
                alpha=alpha,
                seed=column_seed,
            )
        )
        normality_family.append(_normality_finding(column, series, basis))

    findings = (
        _finalize(mean_family)
        + _finalize(autocorr_family)
        + _finalize(normality_family)
    )
    return findings


__all__ = [
    "PRICE_LIKE_COLUMNS",
    "RULE_Q_ONLY",
    "RULE_TWO_CONDITION",
    "Finding",
    "analysis_series",
    "benjamini_hochberg",
    "block_bootstrap_ci",
    "build_evidence_findings",
    "default_block_size",
    "is_price_like",
    "ljung_box_test",
    "moving_block_indices",
]
