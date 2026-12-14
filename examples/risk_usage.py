"""Example 1: Basic risk analysis with QuantLab."""

from math_engine.risk_engine import RiskEngine
import pandas as pd
import numpy as np

# Create a sample returns series
np.random.seed(42)
returns = pd.Series(np.random.normal(0.001, 0.02, 1000))

# Construct RiskEngine and run analysis
engine = RiskEngine(returns)
result = engine.run_all()

# Access metrics from RiskResult
print(f"Max Drawdown: {result.max_drawdown:.4f}")
print(f"Sortino Ratio: {result.sortino_ratio:.4f}")
print(f"Calmar Ratio: {result.calmar_ratio:.4f}")
print(f"Beta: {result.beta:.4f}")
print(f"Historical Volatility: {result.historical_volatility:.4f}")
print(f"Tracking Error: {result.tracking_error:.4f}")
print(f"CVaR / Expected Shortfall: {result.cvar_cva_value:.4f}")
print(f"Max Drawdown Duration: {result.max_drawdown_duration:.1f} periods")
print(f"Current Drawdown Duration: {result.current_drawdown_duration:.1f} periods")
print(f"Completed Drawdown Durations: {result.completed_drawdown_durations}")

# Print summary
summary = engine.summary()
print("\nSummary:")
for key, value in summary.items():
    print(f"  {key}: {value:.4f}")
"""Examples for using QuantLab as an embeddable library."""
