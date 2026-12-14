import sys
import pathlib

sys.path.insert(0, pathlib.Path(r"C:\Users\jorda\Downloads\Quantlab-main (1)\Quantlab-main\src").as_posix())

import pandas as pd
from math_engine.risk_engine import RiskEngine


def test_information_ratio_with_benchmark():
    """information_ratio = (port_ret - bench_ret) / tracking_error"""
    port_returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02])
    bench_returns = pd.Series([0.005, 0.002, 0.01, -0.001, 0.015])

    engine = RiskEngine(port_returns, benchmark=bench_returns)
    result = engine.run_all()

    # When benchmark is provided, tracking_error should be computed
    assert not pd.isna(result.tracking_error), "tracking_error should not be NaN when benchmark is given"
    # information_ratio should be computed (may be NaN if tracking_error == 0)
    ir = result.information_ratio
    print(f"information_ratio={ir}, tracking_error={result.tracking_error}")

    # Verify the manual calculation
    port_annual = port_returns.mean() * 252
    bench_annual = bench_returns.mean() * 252
    te_annual = result.tracking_error
    expected_ir = (port_annual - bench_annual) / te_annual if te_annual != 0 else float("nan")
    assert abs(ir - expected_ir) < 1e-6 or (pd.isna(ir) and pd.isna(expected_ir)), \
        f"IR mismatch: {ir} vs {expected_ir}"
    print("test_information_ratio_with_benchmark PASSED")


def test_profit_factor():
    """profit_factor = gross_profits / gross_losses"""
    # All positive returns => profit_factor = inf
    pos_returns = pd.Series([0.01, 0.02, 0.015])
    engine = RiskEngine(pos_returns)
    result = engine.run_all()
    assert result.profit_factor == float("inf"), f"expected inf, got {result.profit_factor}"
    print("test_profit_factor (all positive) PASSED")

    # Mixed returns
    mixed_returns = pd.Series([0.01, -0.02, 0.015, -0.005, 0.02])
    engine2 = RiskEngine(mixed_returns)
    result2 = engine2.run_all()
    # gross profits sum of positive returns, gross losses absolute sum of negative
    pos_sum = mixed_returns[mixed_returns > 0].sum()
    neg_sum = abs(mixed_returns[mixed_returns < 0].sum())
    expected_pf = pos_sum / neg_sum if neg_sum != 0 else float("inf")
    assert abs(result2.profit_factor - expected_pf) < 1e-6, \
        f"PF mismatch: {result2.profit_factor} vs {expected_pf}"
    print(f"test_profit_factor (mixed) PASSED, pf={result2.profit_factor}")


if __name__ == "__main__":
    test_information_ratio_with_benchmark()
    test_profit_factor()
    print("\nAll risk-metric tests passed")
