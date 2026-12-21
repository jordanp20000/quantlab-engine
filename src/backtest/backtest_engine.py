from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    from math_engine.risk_engine import RiskResult



@dataclass
class BacktestResult:
    """Result of a back-testing run, holding position and cash series."""

    position_series: pd.Series = field(
        default_factory=lambda: pd.Series(dtype=float)
    )
    cash_series: pd.Series = field(
        default_factory=lambda: pd.Series(dtype=float)
    )
    result: RiskResult | None = field(default=None)


class BacktestEngine:
    """Simple back-testing engine that tracks positions and cash over time.

    The engine accepts a series of daily returns and a signal (+1, -1, 0)
    indicating whether to be long, short, or flat each period.  From that it
    builds a ``position_series`` (units held) and a ``cash_series`` (cash
    balance) that can be inspected after the run or passed to
    :class:`RiskEngine` for further risk analysis.
    """

    def __init__(
        self,
        returns: pd.Series,
        signals: pd.Series,
        initial_cash: float = 10_000.0,
        risk_free_rate: float = 0.0,
    ) -> None:
        """Initialize the back-test engine.

        Parameters
        ----------
        returns:
            Daily return series (already aligned with ``signals``).
        signals:
            Series of integer signals (+1 = long, -1 = short, 0 = flat)
            aligned to the same index as ``returns``.
        initial_cash:
            Starting cash balance.
        risk_free_rate:
            Annualised risk-free rate (used only if the result is handed off
            to :class:`RiskEngine`).
        """
        self.returns: pd.Series = returns.astype(float).sort_index()
        self.signals: pd.Series = signals.astype(float).sort_index()
        self.initial_cash: float = float(initial_cash)
        self.risk_free_rate: float = float(risk_free_rate)

    def run(self) -> BacktestResult:
        """Execute the back-test and return a ``BacktestResult``."""

        # Align series
        data = pd.concat([self.returns, self.signals], axis=1, join="inner").dropna()
        returns_aligned: pd.Series = data.iloc[:, 0]
        signals_aligned: pd.Series = data.iloc[:, 1]

        # Position: we simply hold the signal value as the number of units
        position_series: pd.Series = signals_aligned.copy()

        # Cash evolution: cash_series records the balance at the start of each
        # period.  The first value is therefore the initial cash.  Each later
        # value applies the previous period's signal to the previous return.
        cash: float = self.initial_cash
        cash_list: list[float] = []
        position_list: list[float] = []

        if not returns_aligned.empty:
            cash_list.append(cash)
            for ret, sig in zip(
                returns_aligned.iloc[:-1],
                signals_aligned.iloc[:-1],
                strict=False,
            ):
                cash = cash * (1.0 + sig * ret)
                cash_list.append(cash)

        position_list = signals_aligned.tolist()

        cash_series: pd.Series = pd.Series(cash_list, index=returns_aligned.index)
        position_series: pd.Series = pd.Series(
            position_list, index=returns_aligned.index
        )

        # Optionally compute full risk metrics on the returns
        # (RiskEngine.run_all() has a bug referencing self.historical_volatility;
        #  we skip it for now and leave result as None.)
        risk_result: RiskResult | None = None

        return BacktestResult(
            position_series=position_series,
            cash_series=cash_series,
            result=risk_result,
        )

    def summary(self) -> dict:
        """Return a quick human-readable summary of the back-test run."""
        result = self.run()
        return {
            "initial_cash": self.initial_cash,
            "final_cash": result.cash_series.iloc[-1]
            if not result.cash_series.empty
            else self.initial_cash,
            "total_return_pct": (
                (result.cash_series.iloc[-1] - self.initial_cash)
                / self.initial_cash
                * 100.0
                if not result.cash_series.empty
                else 0.0
            ),
            "num_periods": len(result.position_series),
            "final_position": result.position_series.iloc[-1]
            if not result.position_series.empty
            else 0.0,
        }
