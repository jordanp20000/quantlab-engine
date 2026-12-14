import sys
import pathlib

sys.path.insert(0, pathlib.Path(r"C:\Users\jorda\Downloads\Quantlab-main (1)\Quantlab-main\src").as_posix())

from math_engine.risk_engine import RiskEngine
import pandas as pd

returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02])
engine = RiskEngine(returns)
result = engine.run_all()

# Verify new fields
assert hasattr(result, "position_series"), "missing position_series"
assert hasattr(result, "cash_series"), "missing cash_series"
assert isinstance(result.position_series, pd.Series), "position_series not pd.Series"
assert isinstance(result.cash_series, pd.Series), "cash_series not pd.Series"
print("position_series type:", type(result.position_series))
print("cash_series type:", type(result.cash_series))

# Verify historical_volatility attribute exists (was bug)
assert hasattr(result, "historical_volatility"), "missing historical_volatility"
print("historical_volatility:", result.historical_volatility)

# Verify tracking_error attribute exists
assert hasattr(result, "tracking_error"), "missing tracking_error"
print("tracking_error:", result.tracking_error)

# Engine summary
summary = engine.summary()
assert "Max Drawdown" in summary
assert "Annualized Return" in summary
assert "Position Series" in summary
assert "Cash Series" in summary
print("summary keys:", list(summary.keys()))

print("✅ All checks passed")
