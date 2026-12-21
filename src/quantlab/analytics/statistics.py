"""Statistical analytics for the QuantLab SDK.

Wraps :class:`math_engine.statistical_engine.StatisticalEngine` to compute
descriptive statistics, distribution parameters, autocorrelation, and correlation
matrices from a DataFrame of numeric data.

Typical usage::

    import quantlab
    from quantlab.data.models import PortfolioData

    data = quantlab.load_portfolio("data.csv", datetime_column="date")
    stats = quantlab.statistics(data)
    print(stats.skewness, stats.kurtosis, stats.correlation_matrix)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from math_engine.statistical_engine import StatisticalEngine, StatisticalResult

from ..data.models import PortfolioData


@dataclass
class StatisticalMetrics:
    """Statistical metrics computed from numeric DataFrame data.

    Wraps the existing :class:`StatisticalResult` from ``math_engine`` with
    a simplified interface for SDK consumers.

    Attributes
    ----------
    summary : pandas.DataFrame
        Descriptive statistics (count, mean, std, min, quartiles, max)
        for each numeric column, transposed.
    skewness : dict[str, float]
        Per-column skewness coefficients.
    kurtosis : dict[str, float]
        Per-column kurtosis coefficients.
    autocorrelation : dict[str, float]
        Per-column lag-1 autocorrelation coefficients.
    correlation_matrix : pandas.DataFrame
        Pairwise Pearson correlation matrix.
    covariance_matrix : pandas.DataFrame
        Pairwise covariance matrix.
    findings : list
        Evidence findings with intervals, tests, and verdicts.
    """

    summary: pd.DataFrame
    skewness: dict[str, float]
    kurtosis: dict[str, float]
    autocorrelation: dict[str, float]
    correlation_matrix: pd.DataFrame
    covariance_matrix: pd.DataFrame
    findings: list[object] = field(default_factory=list)


def statistics(data: PortfolioData, window: int = 20) -> StatisticalMetrics:
    """Compute comprehensive statistical metrics from numeric data.

    Parameters
    ----------
    data : quantlab.data.models.PortfolioData
        DataFrame must contain numeric columns.
    window : int, optional
        Rolling window size for time-series stats.  Default 20.

    Returns
    -------
    quantlab.analytics.statistical.StatisticalMetrics
        All computed statistical metrics.

    Raises
    ------
    ValueError
        If no numeric columns are available in the data.
    """
    numeric_cols = data.df.select_dtypes(include=["number"]).columns.tolist()
    if not numeric_cols:
        raise ValueError("No numeric columns available in the data.")

    engine = StatisticalEngine(data.df, window=window, columns=numeric_cols)
    result: StatisticalResult = engine.run()

    # Extract skewness as dict
    skewness = {}
    if hasattr(result, "skewness") and result.skewness:
        if isinstance(result.skewness, dict):
            skewness = result.skewness
        elif isinstance(result.skewness, dict):
            skewness = {str(k): float(v) for k, v in result.skewness.items()}

    # Extract kurtosis as dict
    kurtosis = {}
    if (
        hasattr(result, "kurtosis")
        and result.kurtosis
        and isinstance(result.kurtosis, dict)
    ):
        kurtosis = result.kurtosis

    # Extract autocorrelation as dict
    autocorr = {}
    if (
        hasattr(result, "autocorrelation")
        and result.autocorrelation
        and isinstance(result.autocorrelation, dict)
    ):
        autocorr = result.autocorrelation

    # Correlation and covariance matrices
    corr_matrix = result.correlation_matrix if hasattr(result, "correlation_matrix") else data.df[numeric_cols].corr()
    cov_matrix = result.covariance_matrix if hasattr(result, "covariance_matrix") else data.df[numeric_cols].cov()

    # Summary DataFrame
    summary = result.summary if hasattr(result, "summary") else data.df[numeric_cols].describe().T

    return StatisticalMetrics(
        summary=summary,
        skewness=skewness,
        kurtosis=kurtosis,
        autocorrelation=autocorr,
        correlation_matrix=corr_matrix,
        covariance_matrix=cov_matrix,
        findings=list(getattr(result, "findings", [])),
    )
