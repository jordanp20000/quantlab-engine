import sys
import pathlib

sys.path.insert(0, pathlib.Path(r"C:\Users\jorda\Downloads\Quantlab-main (1)\Quantlab-main\src").as_posix())

import pandas as pd
from backtest.backtest_engine import BacktestResult, BacktestEngine


def test_engine_populates_series():
    """Verify that BacktestEngine.run() returns position_series and cash_series of correct type and length."""
    returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02], index=pd.date_range("2023-01-01", periods=5))
    signals = pd.Series([1, -1, 1, -1, 1], index=returns.index)

    engine = BacktestEngine(returns, signals, initial_cash=10_000.0)
    result = engine.run()

    assert isinstance(result, BacktestResult)
    assert isinstance(result.position_series, pd.Series)
    assert isinstance(result.cash_series, pd.Series)
    assert len(result.position_series) == len(returns)
    assert len(result.cash_series) == len(returns)
    # Verify first position is the first signal
    assert result.position_series.iloc[0] == signals.iloc[0]
    # Verify cash starts at initial cash
    assert abs(result.cash_series.iloc[0] - 10_000.0) < 1e-6
    print("test_engine_populates_series PASSED")


def test_summary_contains_core_fields():
    """Ensure engine.summary() contains the core numeric fields (initial, final, return%)."""
    returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02], index=pd.date_range("2023-01-01", periods=5))
    signals = pd.Series([1, -1, 1, -1, 1], index=returns.index)

    engine = BacktestEngine(returns, signals, initial_cash=10_000.0)
    summary = engine.summary()

    assert "initial_cash" in summary
    assert "final_cash" in summary
    assert "total_return_pct" in summary
    assert "num_periods" in summary
    assert "final_position" in summary
    print("test_summary_contains_core_fields PASSED")


def test_result_fields_are_accessible():
    """Verify that the new RiskResult fields (position_series, cash_series) are present and typed."""
    from math_engine.risk_engine import RiskEngine
    import pandas as pd

    returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02])
    engine = RiskEngine(returns)
    result = engine.run_all()

    assert hasattr(result, "position_series"), "missing position_series"
    assert hasattr(result, "cash_series"), "missing cash_series"
    assert isinstance(result.position_series, pd.Series)
    assert isinstance(result.cash_series, pd.Series)
    print("test_result_fields_are_accessible PASSED")


if __name__ == "__main__":
    test_engine_populates_series()
    test_summary_contains_core_fields()
    test_result_fields_are_accessible()
    print("\n✅ All detail tests passed")
