"""QuantLab SDK configuration.

Manages SDK-wide settings and defaults.  Configuration is immutable after
initialisation and can be overridden on a per-call basis where appropriate.

Typical usage::

    from quantlab import get_config, SDKConfig

    # Use defaults
    config = get_config()

    # Override specific settings
    config = SDKConfig(risk_free_rate=0.03, periods_per_year=365)
    result = quantlab.risk(returns, config=config)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SDKConfig:
    """Immutable configuration for the QuantLab SDK.

    Attributes
    ----------
    risk_free_rate : float
        Annualized risk-free rate used in ratio calculations (Sortino, Calmar).
        Default 0.0.
    periods_per_year : int
        Number of periods per year for annualisation. Default 252 (daily).
    leakage_gap_policy : str
        Controls gap enforcement for walk-forward validation. Options:
        - ``"safe"`` (default): automatically set gap = prediction horizon,
          preventing label leakage.
        - ``"explicit"``: require caller to supply gap; raise
          :class:`~quantlab.exceptions.QuantLabLeakageError` if gap < horizon.
        - ``"unsafe"``: permit gap < horizon; emit a warning but proceed.
        warnings_threshold : float
            Fraction of folds (0-1) beyond which stability warnings are emitted.
            Default 0.5.
        random_seed : int or None
            Optional reproducibility seed for stochastic SDK operations.
    """

    risk_free_rate: float = 0.0
    periods_per_year: int = 252
    leakage_gap_policy: str = "safe"
    warnings_threshold: float = 0.5
    random_seed: int | None = None

    def __post_init__(self) -> None:
        if self.risk_free_rate < 0:
            raise ValueError("risk_free_rate must be non-negative")
        if self.periods_per_year <= 0:
            raise ValueError("periods_per_year must be positive")
        if self.leakage_gap_policy not in {"safe", "explicit", "unsafe"}:
            raise ValueError(
                f"Invalid leakage_gap_policy: {self.leakage_gap_policy}. "
                "Must be one of: 'safe', 'explicit', 'unsafe'."
            )
        if not 0.0 <= self.warnings_threshold <= 1.0:
            raise ValueError("warnings_threshold must be in [0.0, 1.0]")
        if self.random_seed is not None and not isinstance(self.random_seed, int):
            raise ValueError("random_seed must be an integer or None")


_config: SDKConfig | None = None


def get_config() -> SDKConfig:
    """Return the global SDK configuration.

    Returns
    -------
    SDKConfig
        The current configuration.  Returns defaults if none has been set.
    """
    global _config  # noqa: PLW0603
    if _config is None:
        _config = SDKConfig()
    return _config


def set_config(config: SDKConfig) -> None:
    """Set the global SDK configuration.

    Parameters
    ----------
    config : SDKConfig
        The configuration to install as the global default.
    """
    global _config  # noqa: PLW0603
    _config = config
