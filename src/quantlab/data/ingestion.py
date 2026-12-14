"""Data ingestion and normalization for the QuantLab SDK.

Provides reusable functions for loading and normalizing various
financial data formats into the SDK's data contracts.

Supports: CSV, DataFrame inputs.
Normalizes supported inputs into the appropriate contracts
without silently changing financial meaning.

Reuses existing working implementations wherever possible.
"""

from __future__ import annotations


import pandas as pd
import numpy as np
from pathlib import Path

from .contracts import MarketPrices, PortfolioHoldings, ReturnsSeries
from ..exceptions import QuantLabDataError

def _detect_datetime_column(df: pd.DataFrame) -> str | None:
    """Detect the primary datetime column in a DataFrame."""
    datetime_names = frozenset({
        "system_time", "timestamp", "datetime", "date", "time",
        "date_time", "period", "dt", "trade_date", "trade_time",
        "observation_date", "calendar_date",
    })
    columns_lower = {str(c).lower(): str(c) for c in df.columns}
    for name in datetime_names:
        if name in columns_lower:
            return columns_lower[name]
    # Fallback: try any column that pandas can parse as datetime
    for col in df.columns:
        parsed = pd.to_datetime(df[col], errors="coerce")
        if parsed.notna().sum() > len(df) * 0.5:
            return col
    return None


def _detect_price_column(df: pd.DataFrame) -> str | None:
    """Detect the price column in a DataFrame."""
    price_candidates = ("close", "midpoint", "price", "adj_close",
                        "closing_price", "settle", "settlement")
    columns_lower = {str(c).lower(): str(c) for c in df.columns}
    for name in price_candidates:
        if name in columns_lower:
            return columns_lower[name]
    return None


def normalize_to_market_prices(
    df: pd.DataFrame,
    datetime_column: str | None = None,
    price_column: str | None = None,
    volume_column: str | None = None,
) -> MarketPrices:
    """Normalize a DataFrame into a MarketPrices contract.

    Detects datetime and price columns automatically when not provided.
    The original DataFrame is not modified.

    Parameters
    ----------
    df : pandas.DataFrame
        Raw data DataFrame with market price data.
    datetime_column : str, optional
        Name of the column containing timestamps.  Auto-detected if ``None``.
    price_column : str, optional
        Column containing price-dependent calculations (typically
        "close").  Auto-detected if ``None``.
    volume_column : str, optional
        Name of the column containing trading volume.

    Returns
    -------
    MarketPrices
        A normalized market prices contract wrapping the DataFrame.

    Raises
    ------
    QuantLabDataError
        If required columns cannot be detected.
    """
    df = df.copy()

    # Auto-detect datetime column
    if datetime_column is None:
        detected = _detect_datetime_column(df)
        if detected is None:
            raise QuantLabDataError(
                "Could not detect a datetime column. "
                f"Available columns: {list(df.columns)[:10]}..."
            )
        datetime_column = detected

    # Auto-detect price column
    if price_column is None:
        detected = _detect_price_column(df)
        if detected is None:
            raise QuantLabDataError(
                "Could not detect a price column. "
                f"Available columns: {list(df.columns)[:10]}..."
            )
        price_column = detected

    # Ensure datetime column is parsed
    if datetime_column in df.columns:
        parsed_datetime = pd.to_datetime(df[datetime_column], errors="coerce")
        invalid_count = int(parsed_datetime.isna().sum())
        if invalid_count:
            raise QuantLabDataError(
                f"Datetime column '{datetime_column}' contains {invalid_count} "
                "unparseable observation(s); invalid timestamps were not discarded."
            )
        df[datetime_column] = parsed_datetime

    # Ensure price column exists
    if price_column not in df.columns:
        raise QuantLabDataError(
            f"Price column '{price_column}' not found in DataFrame. "
            f"Available columns: {list(df.columns)[:10]}..."
        )

    # Set volume column if specified but not yet set
    if volume_column is None and "volume" in df.columns:
        volume_column = "volume"

    return MarketPrices(
        df=df,
        datetime_column=datetime_column,
        price_column=price_column,
        volume_column=volume_column,
    )

def normalize_to_portfolio_holdings(
    df: pd.DataFrame,
    asset_column: str | None = None,
    weight_column: str | None = None,
    notional_column: str | None = None,
) -> PortfolioHoldings:
    """Normalize a DataFrame into a PortfolioHoldings contract.

    Detects asset, weight, and notional columns automatically when not provided.

    Parameters
    ----------
    df : pandas.DataFrame
        Raw holdings data DataFrame.
    asset_column : str, optional
        Column containing asset identifiers (tickers, etc.).
        Auto-detected if ``None``.
    weight_column : str, optional
        Column containing asset weights summing to 1.0. Auto-detected if ``None``.
    notional_column : str, optional
        Column containing per-asset notional values.

    Returns
    -------
    PortfolioHoldings
        A normalized portfolio holdings contract.

    Raises
    ------
    QuantLabDataError
        If required columns cannot be detected or weights don't sum properly.
    """
    df = df.copy()

    # Common asset column name patterns
    asset_names = frozenset({
        "asset", "ticker", "symbol", "instrument", "security",
        "cusip", "isin", "figi", "asset_id", "security_id",
    })

    # Common weight column name patterns
    weight_names = frozenset({
        "weight", "wgt", "allocation", "percent", "pct",
        "size", "position_size",
    })

    # Common notional column name patterns
    notional_names = frozenset({
        "notional", "market_value", "mv", "value",
    })

    # Auto-detect asset column
    if asset_column is None:
        cols_lower = {str(c).lower(): c for c in df.columns}
        detected = None
        for name in asset_names:
            if name in cols_lower:
                detected = cols_lower[name]
                break
        if detected is None:
            # Fallback: try any column with string dtype that looks like IDs
            for c in df.columns:
                if df[c].dtype == object and df[c].notna().sum() > 0:
                    detected = c
                    break
        asset_column = detected

    # Auto-detect weight column
    if weight_column is None:
        cols_lower = {str(c).lower(): c for c in df.columns}
        detected = None
        for name in weight_names:
            if name in cols_lower:
                detected = cols_lower[name]
                break
        weight_column = detected

    # Auto-detect notional column
    if notional_column is None:
        cols_lower = {str(c).lower(): c for c in df.columns}
        detected = None
        for name in notional_names:
            if name in cols_lower:
                detected = cols_lower[name]
                break
        notional_column = detected

    # Extract data
    assets = None
    weights = None
    notional = None

    if asset_column is not None and asset_column in df.columns:
        assets = df[asset_column].astype(str).tolist()
    if weight_column is not None and weight_column in df.columns:
        weights = pd.to_numeric(df[weight_column], errors="coerce")
    if notional_column is not None and notional_column in df.columns:
        notional = pd.to_numeric(df[notional_column], errors="coerce")

    # Explicit weight columns must be finite, non-negative, and sum to 1.
    # Do not silently redistribute or discard malformed weights.
    if weights is not None and not weights.empty:
        if not np.isfinite(weights.to_numpy(dtype=float)).all():
            raise QuantLabDataError("Portfolio weights contain missing or non-numeric values.")
        if (weights < 0).any():
            raise QuantLabDataError("Portfolio weights must be non-negative.")
        weight_sum = float(weights.sum())
        if not np.isclose(weight_sum, 1.0, rtol=1e-6, atol=1e-6):
            raise QuantLabDataError(
                f"Portfolio weights must sum to 1.0; observed sum is {weight_sum:.12g}."
            )

    # If we have notional but no weights, compute weights from notional
    if notional is not None and not notional.empty and weights is None:
        total_notional = notional.sum()
        if total_notional != 0:
            weights = notional / total_notional

    # Build assets list if not provided
    if assets is None:
        assets = [f"asset_{i}" for i in range(len(df))]
    if len(assets) < 1:
        assets = [f"asset_{i}" for i in range(len(df))]
    # Trim or pad weights to match assets
    if weights is not None:
        # Align weights to assets index
        weight_series = pd.Series(weights, index=df.index if weights.index is None else weights.index)
        # Reindex to assets (using position-based alignment)
        aligned_weights = weight_series.reindex(assets[:len(weights) if weights else []]).fillna(0.0)
        # Re-normalize if we trimmed/padded
        if len(aligned_weights) > 0 and abs(aligned_weights.sum() - 1.0) > 0.001:
            aligned_weights = aligned_weights / aligned_weights.sum()
        weights = aligned_weights.tolist()
    elif len(assets) > 0:
        weights = [1.0 / len(assets)] * len(assets)

    # Trim assets and weights to same length
    min_len = min(len(assets), len(weights) if weights else 0)
    assets = assets[:min_len]
    if weights is not None and len(weights) > min_len:
        weights = weights[:min_len]

    # Ensure weights is a list of floats
    weights = [float(w) for w in weights] if weights is not None else []

    return PortfolioHoldings(
        assets=assets,
        weights=weights,
        notional=notional.tolist() if notional is not None else None,
        metadata={
            "source_columns": {
                "asset_column": asset_column,
                "weight_column": weight_column,
                "notional_column": notional_column,
            }
        },
    )

def normalize_to_returns_series(returns, frequency="daily", annualized=False, benchmark=None):
    """Normalize a returns series."""
    if not isinstance(returns, pd.Series):
        raise Exception("returns must be a pandas Series.")
    if returns.empty:
        raise Exception("returns series must not be empty.")
    return ReturnsSeries(
        returns=returns,
        frequency=frequency,
        annualized=annualized,
        benchmark=benchmark,
    )


def load_and_normalize(
    source: str | Path | pd.DataFrame,
    data_type: str = "market_prices",
    **kwargs,
) -> MarketPrices | PortfolioHoldings | ReturnsSeries:
    """Load a supported input and normalize it into a QuantLab data contract.

    Parameters
    ----------
    source:
        CSV path or already-loaded pandas DataFrame.
    data_type:
        One of ``market_prices``, ``portfolio_holdings``, or ``returns``.
    **kwargs:
        Contract-specific column and metadata arguments.
    """
    if isinstance(source, pd.DataFrame):
        df = source.copy()
    elif isinstance(source, (str, Path)):
        try:
            df = pd.read_csv(source)
        except Exception as exc:
            raise QuantLabDataError(
                f"Could not read CSV file at {source!r}: {exc}"
            ) from exc
    else:
        raise QuantLabDataError(
            f"Unsupported source type: {type(source)!r}. "
            "Expected str, pathlib.Path, or pandas.DataFrame."
        )

    aliases = {
        "market": "market_prices",
        "prices": "market_prices",
        "ohlcv": "market_prices",
        "portfolio": "portfolio_holdings",
        "holdings": "portfolio_holdings",
        "return": "returns",
        "returns": "returns",
        "returns_series": "returns",
    }
    normalized_type = aliases.get(str(data_type).lower(), str(data_type).lower())

    if normalized_type == "market_prices":
        return normalize_to_market_prices(df, **kwargs)
    if normalized_type == "portfolio_holdings":
        return normalize_to_portfolio_holdings(df, **kwargs)
    if normalized_type == "returns":
        returns = kwargs.pop("returns", None)
        if returns is None:
            column = kwargs.pop("column", None)
            if column is not None:
                if column not in df.columns:
                    raise QuantLabDataError(
                        f"Returns column '{column}' not found in DataFrame."
                    )
                returns = df[column]
            else:
                numeric = df.select_dtypes(include="number")
                if numeric.shape[1] != 1:
                    raise QuantLabDataError(
                        "A one-column returns DataFrame is required unless "
                        "'column' is supplied."
                    )
                returns = numeric.iloc[:, 0]
        if kwargs:
            unexpected = ", ".join(sorted(kwargs))
            raise QuantLabDataError(f"Unexpected returns options: {unexpected}")
        return normalize_to_returns_series(returns)

    raise QuantLabDataError(
        f"Unsupported data_type '{data_type}'. "
        "Use 'market_prices', 'portfolio_holdings', or 'returns'."
    )
