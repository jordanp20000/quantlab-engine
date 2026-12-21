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

from math_engine.overfitting import (
    RealityCheckResult,
    deflated_sharpe_ratio,
    expected_maximum_sharpe,
    hansen_spa_test,
    probabilistic_sharpe_ratio,
    probability_of_backtest_overfitting,
    sharpe_ratio,
    white_reality_check,
)

from .analytics.performance import performance
from .analytics.risk import risk
from .analytics.statistics import statistics
from .config import SDKConfig, get_config
from .data.ingestion import load_and_normalize

# Core public API — re-export from internal modules
from .data.loader import load_dataframe, load_portfolio
from .data.models import PortfolioData
from .data.validation import validate
from .exceptions import (
    QuantLabAnalysisError,
    QuantLabDataError,
    QuantLabError,
    QuantLabLeakageError,
    QuantLabValidationError,
)
from .reporting import (
    AnalysisReport,
    build_report,
    repeatability_check,
    summarize_dataframe,
)
from .results.base import QuantLabResult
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
    "RealityCheckResult",
    "SDKConfig",
    "ScenarioResult",
    "bootstrap_portfolio",
    "build_report",
    "deflated_sharpe_ratio",
    "expected_maximum_sharpe",
    "get_config",
    "hansen_spa_test",
    "historical_scenario",
    "hypothetical_scenario",
    "load_and_normalize",
    "load_dataframe",
    "load_portfolio",
    "monte_carlo_portfolio",
    "performance",
    "portfolio_stress_test",
    "probabilistic_sharpe_ratio",
    "probability_of_backtest_overfitting",
    "repeatability_check",
    "risk",
    "scenario_comparison",
    "sensitivity_analysis",
    "sharpe_ratio",
    "statistics",
    "summarize_dataframe",
    "validate",
    "white_reality_check",
]
