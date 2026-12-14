"""Simple vectorized backtesting utilities for QuantLab.

This module provides a lightweight moving-average crossover backtester that fits
QuantLab's research-oriented workflow without forcing a heavy backtesting stack
such as VectorBT into the core project.
"""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass, field
import math
from typing import Any

import pandas as pd
from pandas_utils import as_series, scalar_float


@dataclass
class Trade:
    """A completed trade, with fill prices and commission-adjusted PnL."""

    entry_index: Hashable
    exit_index: Hashable
    side: str
    entry_price: float
    exit_price: float
    quantity: float
    pnl: float
    gross_pnl: float = 0.0
    entry_commission: float = 0.0
    exit_commission: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "entry_index": self.entry_index,
            "exit_index": self.exit_index,
            "side": self.side,
            "entry_price": self.entry_price,
            "exit_price": self.exit_price,
            "quantity": self.quantity,
            "pnl": self.pnl,
            "gross_pnl": self.gross_pnl,
            "entry_commission": self.entry_commission,
            "exit_commission": self.exit_commission,
        }


@dataclass
class BacktestResult:
    """Summary metrics from a completed backtest."""

    equity_curve: pd.Series
    trades: list[Trade] = field(default_factory=list)
    initial_cash: float = 0.0
    final_value: float = 0.0
    total_return: float = 0.0
    num_trades: int = 0
    win_rate: float = 0.0
    average_trade_pnl: float = 0.0
    position_series: pd.Series | None = None
    cash_series: pd.Series | None = None
    assumptions: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    annualized_return: float = 0.0
    annualized_volatility: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0
    profit_factor: float = 0.0
    benchmark_return: float | None = None
    tracking_error: float | None = None
    information_ratio: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "initial_cash": self.initial_cash,
            "final_value": self.final_value,
            "total_return": self.total_return,
            "num_trades": self.num_trades,
            "win_rate": self.win_rate,
            "average_trade_pnl": self.average_trade_pnl,
            "equity_curve": self.equity_curve.to_dict(),
            "trades": [trade.to_dict() for trade in self.trades],
            "position_series": self.position_series.to_dict() if self.position_series is not None else None,
            "cash_series": self.cash_series.to_dict() if self.cash_series is not None else None,
            "assumptions": self.assumptions,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


class BacktestEngine:
    """Backtest a simple moving-average crossover strategy.

    Parameters
    ----------
    initial_cash : float
        Cash available at the start of the backtest.
    commission : float, default 0.0
        Fractional commission applied on each trade.
    slippage : float, default 0.0
        Fractional adverse slippage applied to each execution fill.
    allow_short : bool, default True
        If False, only long positions are allowed.

    Each new position is sized so its notional plus entry commission uses at
    most 99% of current equity. Short-sale proceeds are restricted collateral;
    borrow fees, availability, and margin calls are not modeled. Any open
    position is liquidated at the final close.
    """

    def __init__(
        self,
        initial_cash: float = 10_000.0,
        commission: float = 0.0,
        slippage: float = 0.0,
        allow_short: bool = True,
    ) -> None:
        self.initial_cash = float(initial_cash)
        self.commission = float(commission)
        self.slippage = float(slippage)
        self.allow_short = allow_short
        if not math.isfinite(self.initial_cash) or self.initial_cash <= 0:
            raise ValueError("initial_cash must be a finite positive value.")
        if not math.isfinite(self.commission) or self.commission < 0:
            raise ValueError("commission must be a finite non-negative value.")
        if not math.isfinite(self.slippage) or not 0 <= self.slippage < 1:
            raise ValueError("slippage must be finite and in the range [0, 1).")

    def run(
        self,
        df: pd.DataFrame,
        fast_window: int = 10,
        slow_window: int = 20,
        price_col: str = "close",
        signal_col: str | None = None,
    ) -> BacktestResult:
        """Run a moving-average crossover backtest on a price DataFrame."""
        if df.empty:
            raise ValueError("DataFrame is empty.")
        if price_col not in df.columns:
            raise ValueError(f"Price column '{price_col}' not found in DataFrame.")
        if signal_col is not None and signal_col not in df.columns:
            raise ValueError(f"Signal column '{signal_col}' not found in DataFrame.")
        if fast_window <= 0 or slow_window <= 0:
            raise ValueError("Window sizes must be positive integers.")
        if fast_window >= slow_window:
            raise ValueError("fast_window must be smaller than slow_window.")

        working = df.copy()
        working["close"] = pd.to_numeric(as_series(working[price_col]), errors="coerce")
        working = working.dropna(subset=["close"]).copy()

        if working.empty:
            raise ValueError("No valid price data available after cleaning.")

        close = as_series(working["close"])
        close_values = close.to_numpy(dtype=float)
        if any(not math.isfinite(value) or value <= 0 for value in close_values):
            raise ValueError("Price values must be finite and greater than zero.")

        fast_ma = as_series(
            close.rolling(window=fast_window, min_periods=fast_window).mean()
        )
        slow_ma = as_series(
            close.rolling(window=slow_window, min_periods=slow_window).mean()
        )

        if signal_col is not None:
            signal = as_series(
                pd.to_numeric(as_series(working[signal_col]), errors="coerce")
            )
            if signal.isna().any():
                raise ValueError(
                    "Signal values must be finite and one of -1, 0, or 1."
                )
            signal_values = signal.to_numpy(dtype=float)
            if any(
                not math.isfinite(value) or value not in (-1.0, 0.0, 1.0)
                for value in signal_values
            ):
                raise ValueError(
                    "Signal values must be finite and one of -1, 0, or 1."
                )
        else:
            signal = pd.Series(0, index=working.index, dtype=float)
            fast_values = fast_ma.to_numpy(dtype=float)
            slow_values = slow_ma.to_numpy(dtype=float)
            signal.iloc[fast_values > slow_values] = 1.0
            signal.iloc[fast_values < slow_values] = -1.0

        position = pd.Series(0.0, index=working.index, dtype=float)
        if self.allow_short:
            position = as_series(signal.shift(1).fillna(0.0))
        else:
            position = as_series(signal.shift(1).fillna(0.0).clip(lower=0.0))

        cash = self.initial_cash
        units = 0.0
        entry_price = 0.0
        entry_commission = 0.0
        short_proceeds = 0.0
        entry_bar: Hashable = 0
        last_bar: Hashable = 0
        trades: list[Trade] = []
        equity_curve: list[float] = []

        def close_position(close_price: float, exit_bar: Hashable) -> None:
            nonlocal cash, units, entry_price, entry_commission, short_proceeds

            if units == 0:
                return

            exit_price = close_price * (
                1.0 + self.slippage if units < 0 else 1.0 - self.slippage
            )
            quantity = abs(units)
            exit_commission = quantity * exit_price * self.commission
            gross_pnl = units * (exit_price - entry_price)
            net_pnl = gross_pnl - entry_commission - exit_commission
            if not all(
                math.isfinite(value)
                for value in (exit_price, exit_commission, gross_pnl, net_pnl)
            ) or exit_price <= 0:
                raise ValueError("Trade accounting produced an invalid or non-finite value.")

            if units > 0:
                cash_after_exit = cash + units * exit_price - exit_commission
            else:
                cash_after_exit = (
                    cash + short_proceeds - quantity * exit_price - exit_commission
                )
            if not math.isfinite(cash_after_exit):
                raise ValueError("Trade accounting produced non-finite account cash.")
            cash = cash_after_exit

            trades.append(
                Trade(
                    entry_index=entry_bar,
                    exit_index=exit_bar,
                    side="long" if units > 0 else "short",
                    entry_price=entry_price,
                    exit_price=exit_price,
                    quantity=quantity,
                    pnl=net_pnl,
                    gross_pnl=gross_pnl,
                    entry_commission=entry_commission,
                    exit_commission=exit_commission,
                )
            )
            units = 0.0
            entry_price = 0.0
            entry_commission = 0.0
            short_proceeds = 0.0

        def open_position(target: float, close_price: float, entry_idx: Hashable) -> None:
            nonlocal cash, units, entry_price, entry_commission, short_proceeds, entry_bar

            if cash <= 0:
                raise ValueError("Cannot open a position with non-positive account equity.")

            entry_price = close_price * (
                1.0 + self.slippage if target > 0 else 1.0 - self.slippage
            )
            if not math.isfinite(entry_price) or entry_price <= 0:
                raise ValueError("Calculated entry fill price is invalid.")
            budget = cash * 0.99
            quantity = budget / (entry_price * (1.0 + self.commission))
            entry_commission = quantity * entry_price * self.commission
            if (
                not math.isfinite(quantity)
                or quantity <= 0
                or not math.isfinite(entry_commission)
            ):
                raise ValueError("Calculated position size or entry cost is invalid.")
            entry_bar = entry_idx

            if target > 0:
                units = quantity
                cash_after_entry = cash - quantity * entry_price - entry_commission
            else:
                units = -quantity
                cash_after_entry = cash - entry_commission
                short_proceeds = quantity * entry_price
            if not math.isfinite(cash_after_entry):
                raise ValueError("Position entry produced non-finite account cash.")
            cash = cash_after_entry

        for bar_position, idx in enumerate(working.index):
            last_bar = idx
            close_price = float(close_values[bar_position])
            target_position = scalar_float(position.iloc[bar_position])

            current_side = 1.0 if units > 0 else -1.0 if units < 0 else 0.0
            if units != 0 and target_position != current_side:
                close_position(close_price, idx)
            if target_position != 0 and units == 0:
                open_position(target_position, close_price, idx)

            if units > 0:
                portfolio_value = cash + units * close_price
            elif units < 0:
                portfolio_value = cash + short_proceeds - abs(units) * close_price
            else:
                portfolio_value = cash
            if not math.isfinite(portfolio_value):
                raise ValueError("Portfolio equity became non-finite.")
            equity_curve.append(portfolio_value)

        if units != 0:
            close_position(float(close_values[-1]), last_bar)
            equity_curve[-1] = cash

        equity_series = pd.Series(equity_curve, index=working.index)
        final_value = float(cash)
        if trades:
            pnl_values = [trade.pnl for trade in trades]
            win_rate = sum(1 for pnl in pnl_values if pnl > 0) / len(pnl_values)
            average_trade_pnl = sum(pnl_values) / len(pnl_values)
        else:
            win_rate = 0.0
            average_trade_pnl = 0.0

        total_return = (final_value - self.initial_cash) / self.initial_cash
        if not math.isfinite(total_return):
            raise ValueError("Backtest total return is non-finite.")

        # Calculate returns series from equity curve
        if len(equity_series) > 1:
            log_returns = equity_series.pct_change().dropna()
        else:
            log_returns = pd.Series(dtype=float)

        # Annualized return (assuming 252 trading days per year, simple compounding)
        trading_days = 252
        if len(log_returns) > 0:
            years = len(log_returns) / trading_days
            annualized_return = (
                (1 + total_return) ** (1 / years) - 1
                if years > 0
                else total_return
            )
        else:
            annualized_return = total_return

        # Annualized volatility (using sample std, ddof=1)
        if len(log_returns) > 1:
            annualized_volatility = log_returns.std(ddof=1) * math.sqrt(trading_days)
        else:
            annualized_volatility = 0.0

        # Calculate maximum drawdown
        if len(equity_series) > 1:
            rolling_max = equity_series.cummax()
            drawdown = (equity_series - rolling_max) / rolling_max
            max_drawdown = drawdown.min()
        else:
            max_drawdown = 0.0

        # Sharpe ratio (using risk-free rate = 0)
        if annualized_volatility > 0:
            sharpe_ratio = annualized_return / annualized_volatility
        else:
            if annualized_return == 0:
                sharpe_ratio = 0.0
            else:
                sharpe_ratio = float("inf") if annualized_return > 0 else float("-inf")

        # Sortino ratio (using downside deviation)
        if len(log_returns) > 0:
            downside_returns = log_returns[log_returns < 0]
            if len(downside_returns) > 0:
                downside_deviation = downside_returns.std(ddof=1) * math.sqrt(252)
            else:
                downside_deviation = 0.0
        else:
            downside_deviation = 0.0

        if downside_deviation > 0:
            sortino_ratio = annualized_return / downside_deviation
        else:
            if annualized_return == 0:
                sortino_ratio = 0.0
            else:
                sortino_ratio = float("inf") if annualized_return > 0 else float("-inf")

        # Calmar ratio
        if max_drawdown != 0:
            calmar_ratio = annualized_return / abs(max_drawdown)
        else:
            if annualized_return == 0:
                calmar_ratio = 0.0
            else:
                calmar_ratio = float("inf") if annualized_return > 0 else float("-inf")

        # Profit factor
        if trades:
            gross_pnl_values = [trade.gross_pnl for trade in trades]
            total_gross_wins = sum(pnl for pnl in gross_pnl_values if pnl > 0)
            total_gross_losses = abs(sum(pnl for pnl in gross_pnl_values if pnl < 0))
            if total_gross_losses > 0:
                profit_factor = total_gross_wins / total_gross_losses
            elif total_gross_wins > 0:
                profit_factor = float("inf")
            else:
                profit_factor = 0.0
        else:
            profit_factor = 0.0

        # Benchmark-relative performance (if benchmark column exists)
        benchmark_return = None
        tracking_error = None
        information_ratio = None
        if "benchmark" in working.columns:
            benchmark_series = pd.to_numeric(working["benchmark"], errors="coerce").dropna()
            if len(benchmark_series) > 1:
                bm_ret = benchmark_series.pct_change().dropna()
                common_idx = log_returns.index.intersection(bm_ret.index)
                if len(common_idx) > 1:
                    ret_aligned = log_returns.loc[common_idx]
                    bm_aligned = bm_ret.loc[common_idx]
                    excess_returns = ret_aligned - bm_aligned
                    benchmark_return = bm_aligned.mean()
                    tracking_error = excess_returns.std(ddof=1)
                    if tracking_error != 0:
                        information_ratio = excess_returns.mean() / tracking_error
                    else:
                        information_ratio = 0.0 if excess_returns.mean() == 0 else float("inf") if excess_returns.mean() > 0 else float("-inf")

        # warnings for edge cases
        warnings_list = []
        if annualized_volatility == 0 and any(pnl > 0 for pnl in ([trade.pnl for trade in trades] if trades else [])):
            warnings_list.append("Zero volatility with positive returns - Sharpe/Sortino ratios are infinite")
        if max_drawdown == 0 and annualized_return > 0:
            warnings_list.append("No drawdown detected despite positive returns")
        if len(equity_series) < 2:
            warnings_list.append("Insufficient data for full metric calculation")
        if "benchmark" in working.columns and benchmark_return is None:
            warnings_list.append("Benchmark data available but could not be aligned with strategy returns")

        result = BacktestResult(
            equity_curve=equity_series,
            trades=trades,
            initial_cash=self.initial_cash,
            final_value=final_value,
            total_return=total_return,
            num_trades=len(trades),
            win_rate=win_rate,
            average_trade_pnl=average_trade_pnl,
            annualized_return=annualized_return,
            annualized_volatility=annualized_volatility,
            max_drawdown=max_drawdown,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            profit_factor=profit_factor,
            benchmark_return=benchmark_return,
            tracking_error=tracking_error,
            information_ratio=information_ratio,
            position_series=as_series(position),
        )
        return result
