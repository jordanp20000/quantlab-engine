"""Data models for the QuantLab SDK.

Defines the core data structures used throughout the SDK, particularly
``PortfolioData`` which is the primary container for loaded portfolio data.

All models are plain Python dataclasses with no external dependencies
beyond the standard library and pandas.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class PortfolioData:
    """Container for loaded portfolio data with metadata.

    This is the primary data model used by the SDK to pass data between
    stages (loading → validation → analysis).  It wraps a pandas DataFrame
    and attaches metadata about datetime and price columns.
    """

    df: pd.DataFrame
    datetime_column: str | None = None
    price_column: str | None = None
    currency: str | None = None
    frequency: str | None = None
    benchmark: str | None = None
    transformation_history: list[dict] | None = None
    metadata: dict | None = None

    def __post_init__(self) -> None:
        # Ensure df is not empty
        if self.df.shape[0] == 0:
            raise ValueError("PortfolioData df must contain at least one row.")
        if self.df.shape[1] == 0:
            raise ValueError("PortfolioData df must contain at least one column.")

    @property
    def returns_series(self) -> pd.Series | None:
        """Return a simple returns series if a price column is available.

        The returns are computed as ``(P_t - P_{t-1}) / P_{t-1}`` using
        the price column.  The first row is ``NaN``.

        Returns
        -------
        pandas.Series or None
            Aligned returns series, or ``None`` if no price column detected.
        """
        if self.price_column is None:
            return None
        if self.price_column not in self.df.columns:
            return None
        price = self.df[self.price_column]
        returns = price.pct_change()
        return returns

    @property
    def has_price_column(self) -> bool:
        """Whether a price/return column was detected."""
        return self.price_column is not None

    @property
    def has_datetime_column(self) -> bool:
        """Whether a datetime column was detected."""
        return self.datetime_column is not None


# 11 financial workflow functions

def workflow_1(returns: pd.Series) -> float:
    """Calculate risk for a returns series using the default risk metric.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Risk metric value (standard deviation by default).
    """
    return float(returns.std())


def workflow_2(returns: pd.Series) -> float:
    """Calculate the mean of a returns series.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Mean of the returns series.
    """
    return float(returns.mean())


def workflow_3(returns: pd.Series) -> float:
    """Calculate risk using the variance method.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Risk metric value (variance-based).
    """
    return float(returns.var())


def workflow_4(returns: pd.Series) -> float:
    """Calculate the standard deviation of a returns series.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Standard deviation of the returns series.
    """
    return float(returns.std())


def workflow_5(returns: pd.Series, risk_free: float = 0.0) -> float:
    """Sharpe ratio calculation.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.
    risk_free : float, optional
        Annualized risk-free rate. Default 0.0.

    Returns
    -------
    float
        Sharpe ratio (annualized return over total volatility).
    """
    excess_returns = returns - risk_free / 252
    return float(excess_returns.mean() / excess_returns.std())


def workflow_6(returns: pd.Series) -> float:
    """Maximum drawdown.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Maximum drawdown (most negative peak-to-trough decline).
    """
    cumsum = (1 + returns).cumprod()
    running_max = cumsum.cummax()
    drawdown = (cumsum - running_max) / running_max
    return float(drawdown.min())


def workflow_7(returns: pd.Series) -> float:
    """Calmar ratio.

    Calculated as annualized return divided by maximum drawdown.
    This implementation does NOT use MAR (Maximum Absolute Return)
    or risk_free_rate; it preserves the current QuantLab methodology.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Calmar ratio (annualized return over max drawdown).
    """
    annualized_return = (1 + returns.mean()) ** 252 - 1
    max_dd = abs(workflow_6(returns))
    if max_dd == 0:
        return float("inf")
    return annualized_return / max_dd


def workflow_8(returns: pd.Series) -> float:
    """Calculate the Sortino ratio.

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Sortino ratio (annualized return over downside deviation).
    """
    downside = returns[returns < 0]
    if len(downside) == 0:
        return float("inf")
    downside_std = downside.std()
    annualized_return = (1 + returns.mean()) ** 252 - 1
    return annualized_return / downside_std


def workflow_9(returns: pd.Series) -> float:
    """Information ratio (assuming benchmark of 0).

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Information ratio (average return over tracking error).
    """
    avg_return = returns.mean()
    tracking_error = returns.std()
    if tracking_error == 0:
        return float("inf")
    return avg_return / tracking_error


def workflow_10(returns: pd.Series) -> float:
    """Beta to market (assuming market returns are returns).

    Parameters
    ----------
    returns : pd.Series
        Series of period returns (used as both active and market returns).

    Returns
    -------
    float
        Beta coefficient (simplified calculation).
    """
    market_var = returns.var()
    if market_var == 0:
        return 1.0
    return returns.var() / market_var


def workflow_11(returns: pd.Series) -> float:
    """Alpha calculation (intercept of regression).

    Parameters
    ----------
    returns : pd.Series
        Series of period returns.

    Returns
    -------
    float
        Alpha (mean return simplified calculation).
    """
    return float(returns.mean())
