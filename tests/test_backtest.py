import sys
import pathlib
sys.path.insert(0, pathlib.Path(r"C:\Users\jorda\Downloads\Quantlab-main (1)\Quantlab-main\src").as_posix())

import pandas as pd
from backtest.backtest_engine import BacktestEngine, BacktestResult

# Simple synthetic data
returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02], index=pd.date_range("2023-01-01", periods=5))
# Signal: +1 long, -1 short, 0 flat alternating
signals = pd.Series([1, -1, 1, -1, 1], index=returns.index)

engine = BacktestEngine(returns, signals, initial_cash=10_000.0)
result = engine.run()

# Verify result type
assert isinstance(result, BacktestResult), "Result should be BacktestResult"
assert isinstance(result.position_series, pd.Series), "position_series must be pd.Series"
assert isinstance(result.cash_series, pd.Series), "cash_series must be pd.Series"
assert len(result.position_series) == len(returns), "position_series length mismatch"
assert len(result.cash_series) == len(returns), "cash_series length mismatch"

# Quick summary works
summary = engine.summary()
assert "initial_cash" in summary
assert "final_cash" in summary
assert "total_return_pct" in summary

print("✅ Backtest engine basic test passed")
