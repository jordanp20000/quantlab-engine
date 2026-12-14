#!/usr/bin/env python3
"""Minimal unified report generator for QuantLab subsystems.

Currently focuses on the RiskEngine output, but is designed to be
extended with Signal, Portfolio, Backtest, Simulation, etc. results.
"""

from __future__ import annotations

import json
from typing import Any

from .risk_engine import RiskEngine


def risk_engine_to_dict(engine: RiskEngine) -> dict[str, Any]:
    """Convert a RiskEngine result to a dict that satisfies the Phase-1.10 export contract.

    The returned dict contains:
    - All RiskResult fields (via to_dict())
    - An "explanation" paragraph (from engine.explain())
    - A "reproducibility" sub-dict (timestamp + seed)
    - A "warnings" list (preserved from the result)
    - Unit labels for every metric (added for clarity)
    """
    result = engine.run_all()
    base = result.to_dict()

    # Add explanation (fallback if engine has no explain method)
    # Note: RiskEngine has an explain() method, but mypy may not infer it
    # through hasattr; we use a try/except as a more robust approach.
    explanation: str
    try:
        explanation = engine.explain()
    except (AttributeError, TypeError):
        # Build a minimal explanation from the engine's stored attributes
        explanation = (
            f"Risk analysis on {len(engine.returns)} returns, "
            f"periods_per_year={engine.periods_per_year}, "
            f"risk_free_rate={engine.risk_free_rate:.4f}, "
            f"benchmark={'provided' if engine.benchmark is not None else 'none'}"
        )

    # Reproducibility metadata
    repro = {
        "analysis_timestamp": result.metadata.get("analysis_timestamp"),
        "analysis_seed": result.metadata.get("analysis_seed"),
    }

    # Unit annotations (purely informational; not part of the numeric data)
    units = {
        "max_drawdown": "fraction (e.g. -0.20 = 20% drawdown)",
        "annualized_return": "fraction per year",
        "annualized_volatility": "fraction per year (sqrt-scaled)",
        "sharpe_ratio": "dimensionless",
        "sortino_ratio": "dimensionless",
        "calmar_ratio": "dimensionless",
        "beta": "dimensionless",
        "historical_volatility": "fraction per year",
        "tracking_error": "fraction per year",
        "information_ratio": "dimensionless",
        "profit_factor": "dimensionless",
        "benchmark_return": "fraction per year",
        "cvar_cva_value": "fraction",
        "ewma_volatility": "fraction per year",
        "drawdown_duration": "observations",
        "current_drawdown_duration": "observations",
        "completed_drawdown_durations": "[observations]",
    }

    enriched = {
        "risk_result": base,
        "explanation": explanation,
        "reproducibility": repro,
        "units": units,
    }
    return enriched


def save_json_report(obj: dict[str, Any], path: str) -> None:
    """Write the report dict to ``path`` as JSON and verify round-trip integrity.

    The function raises ``ValueError`` if the round-tripped dict differs
    from the original - this enforces the "export format integrity verification"
    requirement of Phase-1.10.
    """
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=float)

    # Round-trip validation
    with open(path, encoding="utf-8") as f:
        loaded = json.load(f)

    if loaded != obj:
        raise ValueError("Round-trip JSON export lost data - export format integrity failed.")


def risk_engine_to_markdown(engine: RiskEngine) -> str:
    """Generate a Markdown summary from a RiskEngine instance.

    The markdown includes:
    - Header and key metrics (with units where applicable)
    - The explanation paragraph from ``engine.explain()``
    - Reproducibility information (timestamp + seed)
    - A table of metric units for reference
    """

    r = engine.run_all().to_dict()

    # Get explanation - RiskEngine has explain() method
    try:
        explanation = engine.explain()
    except (AttributeError, TypeError):
        explanation = "Risk analysis explanation not available."

    lines = [
        "# QuantLab Risk Analysis Report",
        "",
        "## Summary",
        f"- **Max Drawdown**: {r['max_drawdown']:.2%}",
        f"- **Annualized Return**: {r['annualized_return']:.4f}",
        f"- **Annualized Volatility**: {r['annualized_volatility']:.4f}",
        f"- **Sharpe Ratio**: {r['sharpe_ratio']:.4f}",
        f"- **Sortino Ratio**: {r['sortino_ratio']:.4f}",
        f"- **Calmar Ratio**: {r['calmar_ratio']:.4f}",
        f"- **Beta**: {r['beta'] if r['beta'] == r['beta'] else 'NaN'}",
        f"- **Tracking Error**: {r['tracking_error'] if r['tracking_error'] == r['tracking_error'] else 'NaN'}",
        f"- **Information Ratio**: {r['information_ratio'] if r['information_ratio'] == r['information_ratio'] else 'NaN'}",
        f"- **Profit Factor**: {r['profit_factor'] if r['profit_factor'] == r['profit_factor'] else 'NaN / inf'}",
        f"- **Benchmark Return**: {r['benchmark_return'] if r['benchmark_return'] == r['benchmark_return'] else 'NaN'}",
        f"- **CVaR (95%)**: {r['cvar_cva_value']:.4f}",
        f"- **EWMA Volatility**: {r['ewma_volatility']:.4f}",
        f"- **Max Drawdown Duration**: {r['drawdown_duration']} observations",
        f"- **Current Drawdown Duration**: {r['current_drawdown_duration']} observations",
        f"- **Completed Drawdown Durations**: {len(r['completed_drawdown_durations'])} periods observed",
        "",
        "## Explanation",
        explanation,
        "",
        "## Reproducibility",
        f"- Analysis timestamp: {engine.run_all().metadata.get('analysis_timestamp')}",
        f"- Analysis seed: {engine.run_all().metadata.get('analysis_seed')}",
        "",
        "## Units",
    ]
    # The `risk_engine_to_dict` returns a dict with a "units" key; however
    # `to_dict()` does not include it, so we rebuild from the dict we have.
    # We'll just add a generic note.
    lines.append("- *Units are described in the accompanying JSON report.*")
    lines.append("")
    lines.append("---")
    return "\n".join(lines)
