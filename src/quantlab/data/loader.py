"""Data loading utilities for the QuantLab SDK.

Provides :func:`load_portfolio` and :func:`load_dataframe` for importing
CSV and DataFrame data into the SDK, with automatic datetime detection and
column normalisation.
"""

from __future__ import annotations

import pandas as pd
from pathlib import Path

from ..exceptions import QuantLabDataError
from .models import PortfolioData


def _detect_datetime_column(df: pd.DataFrame) -> str | None:
    """Detect the primary datetime column in a DataFrame.

    Uses the same column-name patterns as QuantLab's core ``DataInspector``.
    """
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
    """Detect the price column in a DataFrame.

    Uses the same candidate patterns as QuantLab's ``app.py``.
    """
    price_candidates = ("close", "midpoint", "price", "adj_close",
                        "closing_price", "settle", "settlement")
    columns_lower = {str(c).lower(): str(c) for c in df.columns}
    for name in price_candidates:
        if name in columns_lower:
            return columns_lower[name]
    return None


def load_csv(path: str | Path) -> pd.DataFrame:
    """Load a CSV file into a pandas DataFrame.

    Parameters
    ----------
    path : str or pathlib.Path
        Path to the CSV file.  Encoded as UTF-8; Latin-1 not supported.

    Returns
    -------
    pandas.DataFrame
        The loaded data.

    Raises
    ------
    QuantLabDataError
        If the file cannot be read or contains no columns.
    """
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise QuantLabDataError(
            f"Could not read CSV file at {path!r}: {exc}"
        ) from exc
    if df.shape[1] == 0:
        raise QuantLabDataError(
            f"CSV file at {path!r} contains no columns."
        )
    return df


def load_portfolio(
    source: str | Path | pd.DataFrame,
    *,
    datetime_column: str | None = None,
    price_column: str | None = None,
) -> PortfolioData:
    """Load portfolio data from a CSV path, DataFrame, or file-like object.

    This is the primary entry point for bringing data into the SDK.  The
    method automatically detects datetime and price columns when they are
    not explicitly provided.

    Parameters
    ----------
    source : str, pathlib.Path, or pandas.DataFrame
        File path to a CSV, or an already-loaded DataFrame.
    datetime_column : str, optional
        Explicit name of the datetime column.  If ``None`` (default), the
        column is auto-detected using standard name patterns.
    price_column : str, optional
        Explicit name of the price/return column.  If ``None`` (default),
        the column is auto-detected using standard name patterns.

    Returns
    -------
    quantlab.data.models.PortfolioData
        A :class:`PortfolioData` wrapping the loaded DataFrame with
        detected metadata.

    Raises
    ------
    QuantLabDataError
        If the data cannot be loaded or critical columns are missing.
    """
    from .models import PortfolioData

    if isinstance(source, pd.DataFrame):
        df = source.copy()
    elif isinstance(source, (str, Path)):
        df = load_csv(Path(source))
    else:
        raise QuantLabDataError(
            f"Unsupported source type: {type(source)!r}. "
            "Expected str, pathlib.Path, or pandas.DataFrame."
        )

    # Auto-detect datetime column if not provided
    if datetime_column is None:
        datetime_column = _detect_datetime_column(df)
    # Auto-detect price column if not provided
    if price_column is None:
        price_column = _detect_price_column(df)

    # Ensure datetime column is parsed as datetime
    if datetime_column is not None and datetime_column in df.columns:
        parsed_datetime = pd.to_datetime(df[datetime_column], errors="coerce")
        invalid_count = int(parsed_datetime.isna().sum())
        if invalid_count:
            raise QuantLabDataError(
                f"Datetime column '{datetime_column}' contains {invalid_count} "
                "unparseable observation(s); invalid timestamps were not discarded."
            )
        df[datetime_column] = parsed_datetime

    # Ensure price column exists
    if price_column is not None and price_column not in df.columns:
        raise QuantLabDataError(
            f"Price column '{price_column}' not found in DataFrame. "
            f"Available columns: {list(df.columns)[:10]}..."
        )

    return PortfolioData(df, datetime_column, price_column)


def load_dataframe(
    source: str | Path | pd.DataFrame,
    *,
    datetime_column: str | None = None,
) -> pd.DataFrame:
    """Load data into a pandas DataFrame without the ``PortfolioData`` wrapper.

    Parameters
    ----------
    source : str, pathlib.Path, or pandas.DataFrame
        File path or DataFrame to load.
    datetime_column : str, optional
        Explicit name of the datetime column.  If ``None``, auto-detection
        is used (same as :func:`load_portfolio`).

    Returns
    -------
    pandas.DataFrame
        The loaded DataFrame.
    """
    data = load_portfolio(source, datetime_column=datetime_column)
    return data.df
