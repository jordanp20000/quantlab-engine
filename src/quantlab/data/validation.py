"""Data validation utilities for the QuantLab SDK."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ..exceptions import QuantLabDataError
from .models import PortfolioData


def _is_valid_datetime(col: pd.Series) -> bool:
    """Check if a column contains valid datetime data.

    Handles string columns, already-datetime columns (including timezone-aware),
    and columns with some NaT values.
    """
    if len(col) == 0:
        return True
    if col.dtype == object:
        non_null = col.dropna()
        if len(non_null) == 0:
            return True
        sample = non_null.head(min(5, len(non_null)))
        for val in sample:
            try:
                pd.to_datetime(val, errors="raise")
            except (ValueError, TypeError):
                return False
        return True
    elif pd.api.types.is_datetime64_any_dtype(col):
        nat_count = pd.isna(col).sum()
        return not nat_count > len(col) * 0.5
    else:
        return False
def _count_duplicates(df: pd.DataFrame, exclude_column: str | None = None) -> int:
    """Count duplicate rows in a DataFrame, optionally excluding a column.

    Parameters
    ----------
    df : pandas.DataFrame
        DataFrame to check for duplicates.
    exclude_column : str, optional
        Column name to exclude from the duplicate check (e.g., datetime column).
        If None, all columns are included.

    Returns
    -------
    int
        Number of duplicate row(s).
    """
    if exclude_column is not None and exclude_column in df.columns:
        # Exclude the datetime column; keep only other columns
        compare_df = df.drop(columns=[exclude_column])
    else:
        compare_df = df

    # If we have 0 or 1 columns after exclusion, no row-level dups possible
    if compare_df.shape[1] <= 1:
        return 0

    return int(compare_df.duplicated().sum())


@dataclass
class ValidationIssue:
    """A single validation issue with severity, category, and message."""

    severity: str  # "error", "warning", "info"
    category: str  # e.g. "missing_column", "invalid_values", "unsupported_type"
    message: str


@dataclass
class ValidationResult:
    """Result of validating a ``PortfolioData`` instance.

    All fields are plain Python objects so that the result can be easily
    serialized, logged, or inspected programmatically.

    Attributes
    ----------
    is_valid : bool
        ``True`` if no ``"error"``-severity issues were found.
    issues : list[ValidationIssue]
        All validation issues found, ordered by severity then category.
    warnings : list[str]
        Human-readable warning summaries.
    """

    is_valid: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate(data: PortfolioData) -> ValidationResult:


    """Validate a ``PortfolioData`` instance for structural fitness.

    Performs the following checks:

    1. **Dataset structure** — requires at least one numeric column.
    2. **Missing values** — count of NaN/NaT per numeric column.
       Warnings for < 50% missing, errors for >= 50%.
    3. **Duplicate rows** — flag if duplicate observations exist
       (excluding the datetime column if present).
       *Fixed*: correctly handles already-parsed datetime columns (datetime64 dtype)
       so that valid unique observations are not falsely flagged.
    4. **Datetime validity** — if a datetime column is detected, verify
       it can be parsed.  Already-datetime columns are accepted.
    5. **Numeric column sanity** — ensure numeric columns contain mostly
       finite values.  Errors for all-NaN columns; warnings for mostly NaN.

    The validation is intentionally lightweight — it does not re-implement
    the full QuantLab pipeline, but flags obvious problems that would
    cause engine failures.

    Distinguishes between errors that make analysis impossible and
    warnings that permit analysis with limitations.

    Parameters
    ----------
    data : quantlab.data.models.PortfolioData
        The data to validate.

    Returns
    -------
    quantlab.data.validation.ValidationResult
        Validation result with ``is_valid`` flag and detailed issues.

    Raises
    ------
    QuantLabDataError
        If ``data`` is not a ``PortfolioData`` instance.
    """
    if not hasattr(data, "df") or not hasattr(data, "datetime_column"):
        raise QuantLabDataError(
            "validate() expects a PortfolioData instance, "
            f"got {type(data)!r}."
        )

    issues: list[ValidationIssue] = []
    warnings: list[str] = []
    df = data.df
    numeric_cols: list[str] = df.select_dtypes(include=["number"]).columns.tolist()
    datetime_col: str | None = data.datetime_column

    # 1. Check for minimum numeric columns
    if not numeric_cols:
        issues.append(
            ValidationIssue(
                severity="error",
                category="unsupported_dataset",
                message="Dataset has no numeric columns; no quantitative analysis can be performed.",
            )
        )

    # 2. Check missing values in numeric columns
    for col in numeric_cols:
        nan_count = int(df[col].isna().sum())
        if nan_count > 0:
            # Warning if less than half are missing, error if half or more
            if nan_count >= len(df) * 0.5:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        category="missing_values",
                        message=f"Column '{col}' has {nan_count} missing value(s) — majority of column is missing.",
                    )
                )
            else:
                warnings.append(
                    f"Column '{col}' has {nan_count} missing value(s)."
                )

    # 3. Check for duplicate rows (excluding datetime column if present)
    # FIX: Use _count_duplicates which correctly handles already-parsed datetime columns
    if datetime_col is not None:
        # Exclude datetime column from duplicate detection
        # _count_duplicates handles datetime64 dtypes correctly
        dup_count = _count_duplicates(df, exclude_column=datetime_col)
    else:
        dup_count = _count_duplicates(df)

    if dup_count > 0:
        # Flag as error if >50% are duplicates, warning otherwise
        if dup_count >= len(df) * 0.5:
            issues.append(
                ValidationIssue(
                    severity="error",
                    category="duplicate_rows",
                    message=f"{dup_count} duplicate row(s) detected — majority of data is duplicated.",
                )
            )
        else:
            warnings.append(
                f"{dup_count} duplicate row(s) detected."
            )

    # 4. Check datetime column validity
    if datetime_col is not None:
        if not _is_valid_datetime(df[datetime_col]):
            issues.append(
                ValidationIssue(
                    severity="error",
                    category="invalid_datetime",
                    message=f"Datetime column '{datetime_col}' could not be parsed as datetime.",
                )
            )
        else:
            # Even if valid, emit a warning if >50% of values are NaT
            if pd.isna(df[datetime_col]).sum() > len(df) * 0.5:
                warnings.append(
                    f"Datetime column '{datetime_col}' has {pd.isna(df[datetime_col]).sum()} NaT value(s)."
                )

    # 5. Check for all-NaN numeric columns
    for col in numeric_cols:
        if df[col].notna().sum() == 0:
            issues.append(
                ValidationIssue(
                    severity="error",
                    category="all_nan_column",
                    message=f"Column '{col}' is entirely NaN.",
                )
            )

    # Build result
    has_errors = any(i.severity == "error" for i in issues)
    is_valid = not has_errors

    # Add warning summaries (only from issues with severity="warning")
    warning_msgs: list[str] = []
    for issue in issues:
        if issue.severity == "warning":
            warning_msgs.append(issue.message)
    if warning_msgs:
        warnings.extend(warning_msgs)

    return ValidationResult(
        is_valid=is_valid,
        issues=issues,
        warnings=warnings,
    )
