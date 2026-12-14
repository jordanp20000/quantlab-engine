"""QuantLab internal quantitative application modules.

These modules provide the calculation and reporting layer used by the
standalone QuantLab application. They are not a public third-party SDK
contract for this product direction.

Key features:
- Mathematical correctness with documented assumptions.
- Transparent methodology with explicit gap enforcement for walk-forward validation.
- Data validation and quality reporting.
- Reproducible calculations with optional random seeds.
- Developer-friendly Python API.
- Lightweight, offline-first deployment (no cloud, no REST API required).
"""

from __future__ import annotations

from .config import SDKConfig, get_config
from .exceptions import (
    QuantLabError,
    QuantLabDataError,
    QuantLabValidationError,
    QuantLabAnalysisError,
    QuantLabLeakageError,
)
from .results.base import QuantLabResult

# Core public API — re-export from internal modules
from .data.loader import load_portfolio, load_dataframe
from .data.validation import validate
from .data.models import PortfolioData
from .data.ingestion import load_and_normalize

from .analytics.performance import performance
from .analytics.risk import risk
from .analytics.statistics import statistics

from .simulation import (
    MonteCarloResult,
    ScenarioResult,
    bootstrap_portfolio,
    historical_scenario,
    hypothetical_scenario,
    monte_carlo_portfolio,
    portfolio_stress_test,
    scenario_comparison,
    sensitivity_analysis,
)
from .reporting import (
    AnalysisReport,
    build_report,
    repeatability_check,
    summarize_dataframe,
)

__all__ = [
    "AnalysisReport",
    "MonteCarloResult",
    "PortfolioData",
    "QuantLabAnalysisError",
    "QuantLabDataError",
    "QuantLabError",
    "QuantLabLeakageError",
    "QuantLabResult",
    "QuantLabValidationError",
    "SDKConfig",
    "ScenarioResult",
    "bootstrap_portfolio",
    "build_report",
    "get_config",
    "historical_scenario",
    "hypothetical_scenario",
    "load_and_normalize",
    "load_dataframe",
    "load_portfolio",
    "monte_carlo_portfolio",
    "performance",
    "portfolio_stress_test",
    "repeatability_check",
    "risk",
    "scenario_comparison",
    "sensitivity_analysis",
    "statistics",
    "summarize_dataframe",
    "validate",
]
