"""Input/Output data contracts for the QuantLab SDK.

Defines standardized representations for market data, portfolio data,
returns series, and result structures. These contracts build on existing
working implementations (PortfolioData, the 11 workflow functions) rather
than replacing them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Market price representations
# ---------------------------------------------------------------------------

@dataclass
class MarketPrices:
    """Standardized market price data container.

    Wraps a DataFrame with OHLCV (Open, High, Low, Close, Volume) data
    plus optional metadata. Compatible with existing PortfolioData workflows.

    Attributes
    ----------
    df : pd.DataFrame
        DataFrame with at minimum a ``close`` column.  Additional columns
        such as ``open``, ``high``, ``low``, ``volume`` are optional.
    datetime_column : str
        Name of the column containing observation timestamps.
    price_column : str
        Name of the column used for price-dependent calculations (typically
        ``"close``).
    volume_column : str, optional
        Name of the column containing trading volume.
    """

    df: pd.DataFrame
    datetime_column: str
    price_column: str = "close"
    volume_column: str | None = None

    def __post_init__(self) -> None:
        if self.datetime_column not in self.df.columns:
            raise ValueError(
                f"datetime_column '{self.datetime_column}' not in DataFrame columns."
            )
        if self.price_column not in self.df.columns:
            raise ValueError(
                f"price_column '{self.price_column}' not in DataFrame columns."
            )


# ---------------------------------------------------------------------------
# Portfolio holdings representations
# ---------------------------------------------------------------------------

@dataclass
class PortfolioHoldings:
    """Standardized portfolio holdings container.

    Wraps asset-level holdings data with weights, costs, and metadata.
    Compatible with existing QuantLab data flow.

    Attributes
    ----------
    assets : List[str]
        List of asset identifiers (tickers, CUSIPs, etc.).
    weights : pd.Series
        Asset weights summing to 1.0 (or normalized).
    costs : pd.Series, optional
        Per-asset transaction costs or management fees.
    notional : pd.Series, optional
        Per-asset notional value.
    metadata : Dict, optional
        Additional asset-level metadata.
    """

    assets: list[str]
    weights: pd.Series
    costs: pd.Series | None = None
    notional: pd.Series | None = None
    metadata: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not self.assets:
            raise ValueError("assets list must not be empty.")
        if len(self.assets) != len(self.weights):
            raise ValueError(
                f"assets length ({len(self.assets)}) != weights length ({len(self.weights)})."
            )
        if self.weights.sum() == 0:
            raise ValueError("weights series must not sum to zero.")


# ---------------------------------------------------------------------------
# Returns series representations
# ---------------------------------------------------------------------------

@dataclass
class ReturnsSeries:
    """Standardized returns series container.

    Wraps a pandas Series of period returns with metadata about
    annualization, frequency, and benchmark.

    Attributes
    ----------
    returns : pd.Series
        Series of period returns (simple or log, as documented).
    frequency : str
        Frequency descriptor (e.g. ``"daily"``, ``"monthly"``).
    annualized : bool
        Whether the returns are already annualized.
    benchmark : Optional[str], optional
        Identifier for a benchmark series, if applicable.
    metadata : Dict[str, Any], optional
        Additional metadata (e.g. calculation method, assumptions).
    """

    returns: pd.Series
    frequency: str = "daily"
    annualized: bool = False
    benchmark: str | None = None
    metadata: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.returns, pd.Series):
            raise TypeError("returns must be a pandas Series.")
        if self.returns.empty:
            raise ValueError("returns series must not be empty.")


# ---------------------------------------------------------------------------
# Standardized result contracts
# ---------------------------------------------------------------------------

@dataclass
class SDKResult:
    """Base result contract for all QuantLab calculations.

    Every analytical function should return an object conforming to this
    contract (or a subclass) so that callers can reliably inspect:
    - The computed value
    - Assumptions made in the calculation
    - Warnings generated during the calculation
    - Additional metadata

    Subclasses should add type-specific fields while preserving these
    common ones.
    """

    value: Any = field(default=None)
    """The primary computed value."""

    interpretation: str = field(default="")
    """Human-readable interpretation of the result."""

    assumptions: list[str] = field(default_factory=list)
    """Assumptions made in the calculation.  Callers MUST NOT silently
    ignore these; they should be surfaced to end users."""

    warnings: list[str] = field(default_factory=list)
    """Warnings generated during the calculation.  Non-empty indicates
    something unusual was encountered."""

    metadata: dict[str, Any] = field(default_factory=dict)
    """Additional metadata (e.g. computation timestamp, configuration
    used, data quality notes)."""

    def to_dict(self) -> dict:
        """Convert result to dictionary for serialization."""
        return self.__dict__.copy()


@dataclass
class RiskResult(SDKResult):
    """Result contract for risk calculations.

    Contains risk-specific fields with consistent naming across all
    risk functions (Sharpe, Sortino, Calmar, Max Drawdown, CVaR, etc.).
    """

    max_drawdown: float = field(default=0.0)
    """Maximum peak-to-trough decline (negative number)."""

    volatility: float = field(default=0.0)
    """Annualized standard deviation of returns."""

    cvar: float = field(default=0.0)
    """Conditional Value-at-Risk at 95% confidence."""

    beta: float = field(default=np.nan)
    """Systematic risk relative to benchmark; NaN if no benchmark."""

    sharpe_ratio: float = field(default=0.0)
    """Sharpe ratio (return per unit of total volatility)."""

    sortino_ratio: float = field(default=0.0)
    """Sortino ratio (return per unit of downside deviation)."""

    calmar_ratio: float = field(default=0.0)
    """Calmar ratio (annualized return over max drawdown)."""


@dataclass
class StatisticalResult(SDKResult):
    """Result contract for statistical analysis.

    Contains descriptive statistics and distribution parameters with
    consistent field names.
    """

    summary: pd.DataFrame = field(default_factory=pd.DataFrame)
    """Transposed DataFrame with count, mean, std, min, quartiles, max."""

    skewness: dict[str, float] = field(default_factory=dict)
    """Per-column skewness coefficients."""

    kurtosis: dict[str, float] = field(default_factory=dict)
    """Per-column kurtosis coefficients."""

    autocorrelation: dict[str, float] = field(default_factory=dict)
    """Per-column lag-1 autocorrelation coefficients."""

    correlation_matrix: pd.DataFrame = field(default_factory=pd.DataFrame)
    """Pairwise Pearson correlation matrix."""

    covariance_matrix: pd.DataFrame = field(default_factory=pd.DataFrame)
    """Pairwise covariance matrix."""


@dataclass
class PerformanceResult(SDKResult):
    """Result contract for performance analysis.

    Contains performance metrics with consistent field names across
    all time-period calculations.
    """

    simple_returns: pd.Series = field(default_factory=pd.Series)
    """Simple period-over-period returns."""

    log_returns: pd.Series = field(default_factory=pd.Series)
    """Log-period returns."""

    cumulative_returns: pd.Series = field(default_factory=pd.Series)
    """Cumulative return curve (1 + r).cumprod()."""

    total_return: float = field(default=0.0)
    """Total return from first to last observation."""

    annualized_volatility: float = field(default=0.0)
    """Annualized standard deviation of simple returns."""

    max_drawdown: float = field(default=0.0)
    """Maximum drawdown (most negative peak-to-trough decline)."""

    sharpe_ratio: float = field(default=0.0)
    """Sharpe ratio (risk-free adjusted, annualized)."""

    sortino_ratio: float = field(default=0.0)
    """Sortino ratio (downside deviation adjusted, annualized)."""

    calmar_ratio: float = field(default=0.0)
    """Calmar ratio (annualized return over max drawdown)."""
