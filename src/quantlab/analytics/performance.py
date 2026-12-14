"""Performance analytics for the QuantLab SDK.

Wraps pure functions from src/metrics.py to provide a convenient interface
for computing returns, cumulative returns, volatility, and drawdown metrics
from price data or returns series.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..data.models import PortfolioData
from ..exceptions import QuantLabDataError


@dataclass
class PerformanceResult:
    """Performance metrics from price data."""
    simple_returns: pd.Series
    log_returns: pd.Series
    cumulative_returns: pd.Series
    total_return: float
    annualized_volatility: float
    max_drawdown: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float


def performance(data: PortfolioData, risk_free_rate: float = 0.0,
                periods_per_year: int = 252) -> PerformanceResult:
    price_col = data.price_column
    if price_col is None or price_col not in data.df.columns:
        raise QuantLabDataError("No price column available")

    price = data.df[price_col].astype(float)
    simple_returns = price.pct_change().dropna()
    if simple_returns.empty:
        raise QuantLabDataError("At least two valid prices are required")
    log_returns = np.log1p(simple_returns)
    cumulative_returns = (1 + simple_returns).cumprod()
    cumulative_returns = pd.Series(
        cumulative_returns.to_numpy(),
        index=price.index[1:] if len(price.index) > 1 else price.index,
    )
    total_return = float(cumulative_returns.iloc[-1] - 1.0) if len(cumulative_returns) else 0.0

    ann_vol = float(simple_returns.std(ddof=1)) * np.sqrt(periods_per_year) if len(simple_returns) > 1 else 0.0

    running_max = cumulative_returns.cummax()
    drawdown = (cumulative_returns - running_max) / running_max
    max_drawdown = float(drawdown.min())

    mean_ret = float(simple_returns.mean())
    rf_per_period = risk_free_rate / periods_per_year

    if len(simple_returns) > 1 and ann_vol > 0:
        sharpe = (mean_ret - rf_per_period) / (ann_vol / np.sqrt(periods_per_year))
    else:
        sharpe = float("nan") if ann_vol == 0 else float("inf")

    excess = simple_returns - rf_per_period
    downside = excess[excess < 0]
    if len(downside) > 0:
        downside_dev = np.sqrt((downside ** 2).mean())
        sortino = (mean_ret - rf_per_period) / downside_dev
    else:
        sortino = float("inf") if ann_vol > 0 else float("nan")

    years = len(simple_returns) / periods_per_year
    annualized_return = (
        (1.0 + total_return) ** (1.0 / years) - 1.0
        if years > 0
        else total_return
    )
    if max_drawdown != 0 and np.isfinite(max_drawdown):
        calmar = (annualized_return - risk_free_rate) / abs(max_drawdown)
    else:
        calmar = float("nan")

    return PerformanceResult(
        simple_returns=simple_returns,
        log_returns=log_returns,
        cumulative_returns=cumulative_returns,
        total_return=total_return,
        annualized_volatility=ann_vol,
        max_drawdown=max_drawdown,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar,
    )
