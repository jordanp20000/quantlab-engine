"""Math engine package for QuantLab.

This package provides a comprehensive mathematical framework for
quantitative finance analysis, including descriptive statistics,
linear algebra, optimization, probability models, stochastic processes,
information theory, spectral analysis, hypothesis testing, fractal
analysis, and mathematical utilities.

All mathematical modules return standardized :class:`MathResult` objects
that include the computed value(s), interpretation, assumptions,
warnings, and optional visualization recommendations.

Typical usage::

    from math_engine import RiskEngine, RiskResult

    engine = RiskEngine(returns, benchmark=benchmark_returns)
    result = engine.run_all()
"""

from .math_engine import MathEngine
from .result import MathResult
from .risk_engine import RiskEngine, RiskResult

__all__ = [
    "MathEngine",
    "MathResult",
    "RiskEngine",
    "RiskResult",
]
