"""Risk analytics for the QuantLab SDK.

Wraps :class:`math_engine.risk_engine.RiskEngine` to compute risk metrics
from a returns series.

Typical usage::

    import quantlab
    from quantlab.data.models import PortfolioData

    data = quantlab.load_portfolio("prices.csv", datetime_column="date",
                                   price_column="close")
    risk = quantlab.risk(returns_series)
    print(risk.max_drawdown, risk.sortino_ratio, risk.cvar)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..exceptions import QuantLabAnalysisError
from math_engine.risk_engine import RiskEngine
from math_engine.statistics import ewma


@dataclass
class RiskMetricsResult:
    """Risk metrics computed from a returns series.

    Wraps the existing :class:`RiskResult` from ``math_engine`` with a
    simplified interface for SDK consumers.

    Attributes
    ----------
    max_drawdown : float
        Maximum peak-to-trough decline (negative number).
    sortino_ratio : float
        Return per unit of downside risk.
    calmar_ratio : float
        Return per unit of maximum drawdown.
    beta : float
        Systematic risk relative to benchmark; ``NaN`` if no benchmark.
    historical_volatility : float
        Annualized standard deviation of returns.
    tracking_error : float
        Annualized std dev of active returns (returns - benchmark); ``NaN``
        if no benchmark provided.
    cvar : float
        Conditional Value-at-Risk (Expected Shortfall) at 95% confidence.
    ewma_volatility : float
        Exponentially weighted moving average volatility, annualized.
    """

    max_drawdown: float
    sortino_ratio: float
    calmar_ratio: float
    beta: float
    historical_volatility: float
    tracking_error: float
    cvar: float
    ewma_volatility: float


def risk(
    returns: pd.Series,
    *,
    benchmark: pd.Series | None = None,
    periods_per_year: int = 252,
    risk_free_rate: float = 0.0,
) -> RiskMetricsResult:
    """Compute comprehensive risk metrics from a returns series.

    Parameters
    ----------
    returns : pandas.Series
        Series of returns (e.g. daily or minute-level).
    benchmark : pandas.Series, optional
        Benchmark returns for Beta and Tracking Error calculations.
        If ``None``, Beta and Tracking Error will be ``NaN``.
    periods_per_year : int, optional
        Number of periods per year for annualisation (e.g. 252 for daily,
        390 for minute-level).  Default 252.
    risk_free_rate : float, optional
        Annualized risk-free rate.  Default 0.0.

    Returns
    -------
    quantlab.analytics.risk.RiskMetricsResult
        All computed risk metrics.

    Raises
    ------
    QuantLabAnalysisError
        If the returns series is empty or contains no finite values.
    """
    if returns.empty or not np.isfinite(returns).any():
        raise QuantLabAnalysisError(
            "Returns series is empty or contains no finite values."
        )

    engine = RiskEngine(
        returns,
        benchmark=benchmark,
        periods_per_year=periods_per_year,
        risk_free_rate=risk_free_rate,
    )
    result = engine.run_all()

    # CVaR at 95% (default)
    confidence_level = 0.95
    sorted_returns = np.sort(returns.dropna().values.astype(float))
    tail_size = max(1, int((1 - confidence_level) * len(sorted_returns)))
    cvar_value = float(np.mean(sorted_returns[:tail_size]))

    # EWMA volatility
    try:
        ewma_series = ewma(result.returns, span=20)
        ewma_vol = float(ewma_series.iloc[-1]) * np.sqrt(periods_per_year)
    except Exception:
        ewma_vol = float("nan")

    return RiskMetricsResult(
        max_drawdown=result.max_drawdown,
        sortino_ratio=result.sortino_ratio,
        calmar_ratio=result.calmar_ratio,
        beta=result.beta,
        historical_volatility=result.historical_volatility,
        tracking_error=result.tracking_error,
        cvar=cvar_value,
        ewma_volatility=ewma_vol,
    )
