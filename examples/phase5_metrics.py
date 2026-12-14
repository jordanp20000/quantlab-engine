"""Example 3: Phase 5 metrics with QuantLab."""

from math_engine.risk_engine import RiskEngine
import pandas as pd
import numpy as np

# Create a declining returns series to draw down periods
np.random.seed(42)
# Create returns with a clear downward trend followed by recovery
base = np.linspace(0.002, -0.002, 200)  # declining trend
noise = np.random.normal(0, 0.01, 200)
returns = pd.Series(base + noise)

# Construct RiskEngine
engine = RiskEngine(returns)
result = engine.run_all()

# Access Phase 5 metrics
print(f"Max Drawdown: {result.max_drawdown:.4f}")
print(f"Max Drawdown Duration: {result.max_drawdown_duration:.1f} periods")
print(f"Current Drawdown Duration: {result.current_drawdown_duration:.1f} periods")
print(f"Completed Drawdown Durations: {result.completed_drawdown_durations}")

# Summary includes drawdown duration metrics
summary = engine.summary()
print("\nSummary:")
for key, value in summary.items():
    print(f"  {key}: {value}")

# Demonstrate CVaR convention
print(f"\nCVaR / Expected Shortfall (cvar_cva_value): {result.cvar_cva_value:.4f}")
print("Note: CVaR uses historical estimator with tail_size = max(1, int((1 - 0.95) * n))")
print("      at 95% confidence level by default.")
