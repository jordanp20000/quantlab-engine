"""Example 2: Benchmark comparison with QuantLab."""

from math_engine.risk_engine import RiskEngine
import pandas as pd
import numpy as np

# Create returns series and benchmark
np.random.seed(42)
# Simulate a stock with slight outperformance relative to benchmark
np.random.seed(42)
benchmark_returns = pd.Series(np.random.normal(0.001, 0.02, 1000))
# Stock slightly outperforms benchmark with some alpha
returns = pd.Series(benchmark_returns + 0.0005 + np.random.normal(0, 0.01, 1000))

# Construct RiskEngine with benchmark
engine = RiskEngine(returns, benchmark=benchmark_returns)
result = engine.run_all()

# Access metrics
print(f"Max Drawdown: {result.max_drawdown:.4f}")
print(f"Sortino Ratio: {result.sortino_ratio:.4f}")
print(f"Calmar Ratio: {result.calmar_ratio:.4f}")
print(f"Beta: {result.beta:.4f} (relative to benchmark)")
print(f"Historical Volatility: {result.historical_volatility:.4f}")
print(f"Tracking Error: {result.tracking_error:.4f} (active risk)")
print(f"CVaR / Expected Shortfall: {result.cvar_cva_value:.4f}")

# Summary
summary = engine.summary()
print("\nSummary:")
for key, value in summary.items():
    print(f"  {key}: {value:.4f}")
