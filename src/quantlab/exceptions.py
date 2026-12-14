"""QuantLab SDK exception hierarchy.

All SDK exceptions inherit from :class:`QuantLabError`, enabling callers to
catch the base class if they wish to handle all SDK errors uniformly.
"""

from __future__ import annotations


class QuantLabError(Exception):
    """Base exception for all QuantLab SDK errors.

    Attributes
    ----------
    message : str
        Human-readable error description.
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class QuantLabDataError(QuantLabError):
    """Raised when data loading, parsing, or structural validation fails.

    Examples: missing required columns, unsupported file format,
    insufficient observations, type mismatches.
    """


class QuantLabValidationError(QuantLabDataError):
    """Raised when input data fails validation checks.

    Examples: gap < horizon in walk-forward validation,
    unsupported dataset type, missing required columns.
    """


class QuantLabAnalysisError(QuantLabDataError):
    """Raised when a quantitative calculation cannot be performed.

    Examples: insufficient data for the requested window,
    constant series (zero variance), non-finite results.
    """


class QuantLabLeakageError(QuantLabValidationError):
    """Raised when a walk-forward validation configuration permits
    label leakage — i.e. training labels reference observations from
    the test period.

    This is the primary safeguard for reproducible research.
    """


class QuantLabConfigurationError(QuantLabError):
    """Raised when SDK configuration is invalid or inconsistent.

    Examples: incompatible dependency versions, missing optional
    dependencies required for a requested feature.
    """
