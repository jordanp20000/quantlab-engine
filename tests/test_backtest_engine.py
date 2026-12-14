import numpy as np
import pandas as pd
import pytest

from research.backtest_engine import BacktestEngine, BacktestResult


def _run_position(
    prices: list[float],
    signals: list[float],
    *,
    commission: float = 0.0,
    slippage: float = 0.0,
) -> BacktestResult:
    frame = pd.DataFrame({"close": prices, "signal": signals})
    return BacktestEngine(
        initial_cash=10_000.0,
        commission=commission,
        slippage=slippage,
    ).run(frame, fast_window=1, slow_window=2, signal_col="signal")


def test_backtest_engine_runs_and_reports_trade_metrics() -> None:
    df = pd.DataFrame(
        {
            "open": [100, 101, 102, 103, 104, 105, 106, 107],
            "high": [101, 102, 103, 104, 105, 106, 107, 108],
            "low": [99, 100, 101, 102, 103, 104, 105, 106],
            "close": [100, 102, 101, 103, 105, 104, 106, 108],
            "volume": [1000, 1000, 1000, 1000, 1000, 1000, 1000, 1000],
        }
    )

    engine = BacktestEngine(initial_cash=10_000.0)
    result = engine.run(df, fast_window=2, slow_window=3)

    assert isinstance(result, BacktestResult)
    assert len(result.equity_curve) == len(df)
    assert result.num_trades >= 0
    assert result.total_return >= -1.0
    assert result.final_value > 0


def test_backtest_engine_generates_trade_records() -> None:
    df = pd.DataFrame(
        {
            "open": [10, 11, 12, 13, 14, 15, 16],
            "high": [11, 12, 13, 14, 15, 16, 17],
            "low": [9, 10, 11, 12, 13, 14, 15],
            "close": [10, 12, 11, 13, 15, 14, 16],
            "volume": [100, 100, 100, 100, 100, 100, 100],
        }
    )

    result = BacktestEngine(initial_cash=5_000.0).run(df, fast_window=2, slow_window=3)

    assert result.trades is not None
    assert len(result.trades) >= 0
    if result.trades:
        assert all(trade.pnl >= -1_000_000 for trade in result.trades)


@pytest.mark.parametrize(
    ("side", "exit_price", "expected_pnl"),
    [
        (1.0, 12.0, 1_980.0),
        (1.0, 8.0, -1_980.0),
        (-1.0, 12.0, -1_980.0),
        (-1.0, 8.0, 1_980.0),
    ],
)
def test_uncommissioned_trade_pnl_reconciles_with_final_equity(
    side: float,
    exit_price: float,
    expected_pnl: float,
) -> None:
    result = _run_position(
        [10.0, 10.0, exit_price],
        [side, side, 0.0],
    )
    trade = result.trades[0]

    np.testing.assert_allclose(trade.quantity, 990.0)
    np.testing.assert_allclose(trade.gross_pnl, expected_pnl)
    np.testing.assert_allclose(trade.pnl, expected_pnl)
    np.testing.assert_allclose(result.final_value, 10_000.0 + expected_pnl)
    np.testing.assert_allclose(result.total_return, expected_pnl / 10_000.0)
    np.testing.assert_allclose(result.equity_curve.iloc[-1], result.final_value)


@pytest.mark.parametrize("side", [1.0, -1.0], ids=["long", "short"])
def test_flat_trade_commission_is_charged_on_both_executed_notionals(
    side: float,
) -> None:
    commission = 0.01
    expected_quantity = 9_900.0 / (10.0 * (1.0 + commission))
    expected_fee = expected_quantity * 10.0 * commission

    result = _run_position(
        [10.0, 10.0, 10.0],
        [side, side, 0.0],
        commission=commission,
    )
    trade = result.trades[0]

    np.testing.assert_allclose(trade.quantity, expected_quantity)
    np.testing.assert_allclose(trade.gross_pnl, 0.0, atol=1e-10)
    np.testing.assert_allclose(trade.entry_commission, expected_fee)
    np.testing.assert_allclose(trade.exit_commission, expected_fee)
    np.testing.assert_allclose(trade.pnl, -2.0 * expected_fee)
    np.testing.assert_allclose(
        result.final_value,
        10_000.0 - 2.0 * expected_fee,
    )
    np.testing.assert_allclose(result.equity_curve.iloc[-1], result.final_value)
    np.testing.assert_allclose(result.average_trade_pnl, trade.pnl)


@pytest.mark.parametrize(
    ("side", "expected_entry", "expected_exit"),
    [
        (1.0, 10.1, 9.9),
        (-1.0, 9.9, 10.1),
    ],
    ids=["long-buy-then-sell", "short-sell-then-cover"],
)
def test_slippage_is_adverse_for_each_fill_side(
    side: float,
    expected_entry: float,
    expected_exit: float,
) -> None:
    slippage = 0.01
    result = _run_position(
        [10.0, 10.0, 10.0],
        [side, side, 0.0],
        slippage=slippage,
    )
    trade = result.trades[0]
    expected_quantity = 9_900.0 / expected_entry
    expected_pnl = side * expected_quantity * (expected_exit - expected_entry)

    np.testing.assert_allclose(trade.entry_price, expected_entry)
    np.testing.assert_allclose(trade.exit_price, expected_exit)
    np.testing.assert_allclose(trade.pnl, expected_pnl)
    np.testing.assert_allclose(result.final_value, 10_000.0 + expected_pnl)


def test_reversal_closes_and_opens_positions_with_reconciling_trade_ledger() -> None:
    result = _run_position(
        [10.0, 10.0, 12.0, 12.0, 8.0],
        [1.0, 1.0, -1.0, -1.0, -1.0],
    )

    assert [trade.side for trade in result.trades] == ["long", "short"]
    np.testing.assert_allclose(result.trades[0].pnl, 1_980.0)
    np.testing.assert_allclose(result.trades[1].pnl, 3_953.4)
    np.testing.assert_allclose(
        sum(trade.pnl for trade in result.trades),
        result.final_value - result.initial_cash,
    )
    np.testing.assert_allclose(result.final_value, 15_933.4)
    np.testing.assert_allclose(result.equity_curve.iloc[-1], result.final_value)


def test_signal_closes_position_before_final_bar() -> None:
    result = _run_position(
        [10.0, 10.0, 12.0, 11.0],
        [1.0, 0.0, 0.0, 0.0],
    )

    assert len(result.trades) == 1
    assert result.trades[0].entry_index == 1
    assert result.trades[0].exit_index == 2
    np.testing.assert_allclose(result.equity_curve.iloc[2:], [11_980.0, 11_980.0])
    np.testing.assert_allclose(result.final_value, 11_980.0)


def test_zero_signal_keeps_cash_unchanged_without_creating_a_trade() -> None:
    result = _run_position([10.0, 11.0, 9.0], [0.0, 0.0, 0.0])

    assert result.trades == []
    np.testing.assert_allclose(result.equity_curve, [10_000.0] * 3)
    np.testing.assert_allclose(result.final_value, 10_000.0)
    np.testing.assert_allclose(result.total_return, 0.0)


@pytest.mark.parametrize(
    "invalid_price",
    [0.0, -1.0, float("inf"), float("-inf")],
    ids=["zero", "negative", "positive-infinity", "negative-infinity"],
)
def test_nonpositive_or_nonfinite_prices_are_rejected(invalid_price: float) -> None:
    with pytest.raises(ValueError, match="Price values must be finite"):
        _run_position(
            [10.0, 10.0, invalid_price],
            [0.0, 1.0, 1.0],
        )


@pytest.mark.parametrize(
    "invalid_signal",
    [0.5, 2.0, float("nan"), float("inf")],
    ids=["fractional", "out-of-range", "nan", "infinity"],
)
def test_invalid_signal_position_sizes_are_rejected(invalid_signal: float) -> None:
    with pytest.raises(ValueError, match="Signal values must be finite"):
        _run_position(
            [10.0, 10.0, 10.0],
            [0.0, invalid_signal, 0.0],
        )


def test_missing_signal_value_is_rejected() -> None:
    with pytest.raises(ValueError, match="Signal values must be finite"):
        _run_position(
            [10.0, 10.0, 10.0],
            [0.0, float("nan"), 0.0],
        )


def test_position_size_that_underflows_to_zero_is_rejected() -> None:
    with pytest.raises(ValueError, match="Calculated position size"):
        _run_position(
            [1e308, 1e308, 1e308],
            [0.0, 1.0, 1.0],
            commission=1e308,
        )


def test_all_missing_prices_are_rejected_after_cleaning() -> None:
    with pytest.raises(ValueError, match="No valid price data"):
        _run_position(
            [float("nan"), float("nan")],
            [0.0, 1.0],
        )


@pytest.mark.parametrize(
    ("initial_cash", "commission", "slippage", "message"),
    [
        (0.0, 0.0, 0.0, "initial_cash"),
        (float("inf"), 0.0, 0.0, "initial_cash"),
        (10_000.0, -0.01, 0.0, "commission"),
        (10_000.0, float("nan"), 0.0, "commission"),
        (10_000.0, 0.0, -0.01, "slippage"),
        (10_000.0, 0.0, 1.0, "slippage"),
    ],
)
def test_invalid_accounting_parameters_are_rejected(
    initial_cash: float,
    commission: float,
    slippage: float,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        BacktestEngine(
            initial_cash=initial_cash,
            commission=commission,
            slippage=slippage,
        )
