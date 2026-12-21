# Drawdown duration computation placeholder
"""Risk analysis engine for QuantLab.

This module provides the :class:`RiskEngine` class, which computes
risk metrics from a series of returns:

- **Drawdown** — the peak-to-trough decline of cumulative returns.
- **Sortino** — return per unit of downside risk.
- **Calmar** — return per unit of maximum drawdown.
- **Beta** — systematic risk relative to a benchmark.
- **Historical Volatility** — annualized standard deviation of returns.
- **Tracking Error** — annualized standard deviation of active returns.

Typical usage::

    from math_engine.risk_engine import RiskEngine

    engine = RiskEngine(returns, benchmark=benchmark_returns)
    result = engine.run_all()
    print(engine.summary())
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import math
import warnings
from typing import Any

import numpy as np
import pandas as pd
from pandas_utils import scalar_float

from .statistics import covariance, ewma

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class RiskResult:
    """Structured result of a :meth:`RiskEngine.run_all` call.

    Attributes
    ----------
    max_drawdown : float
        The maximum peak-to-trough decline of cumulative returns.
        A negative number (e.g. -0.2 means a 20% drawdown).
    sortino_ratio : float
        The Sortino ratio (return per unit of downside risk).
    calmar_ratio : float
        The Calmar ratio (return per unit of maximum drawdown).
    beta : float
        The beta coefficient (systematic risk relative to benchmark).
        ``NaN`` if no benchmark is provided.
    historical_volatility : float
        The annualized standard deviation of returns.
    tracking_error : float
        The annualized standard deviation of active returns
        (returns - benchmark).  ``NaN`` if no benchmark is provided.
    drawdown_series : pandas.Series\n    drawdown_duration : float\n        The duration (in number of periods) of the maximum drawdown period.\n        `NaN` if the drawdown series is empty or no drawdown occurred.
        The drawdown at each time step.
    notes : list of str
        Human-readable notes about the analysis.
    """

    max_drawdown: float = float("nan")
    annualized_return: float = float("nan")
    annualized_volatility: float = float("nan")
    sharpe_ratio: float = float("nan")
    sortino_ratio: float = float("nan")
    calmar_ratio: float = float("nan")
    beta: float = float("nan")
    historical_volatility: float = float("nan")
    tracking_error: float = float("nan")
    information_ratio: float = float("nan")
    profit_factor: float = float("nan")
    benchmark_return: float = float("nan")
    drawdown_series: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    drawdown_duration: float = float("nan")
    max_drawdown_duration: float = float("nan")
    current_drawdown_duration: float = float("nan")
    completed_drawdown_durations: list = field(default_factory=list)
    cvar_cva_value: float = float("nan")
    expected_shortfall: float = float("nan")
    downside_deviation: float = float("nan")
    max_recovery_time: float = float("nan")
    average_recovery_time: float = float("nan")
    longest_recovery_time: float = float("nan")
    worst_rolling_drawdown: float = float("nan")
    rolling_drawdown_window: int = 20
    rolling_drawdown_series: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    ewma_volatility: float = float("nan")
    notes: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    position_series: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    cash_series: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))


    def to_dict(self) -> dict[str, Any]:
        """Convert the result to a plain dictionary.

        Returns
        -------
        dict
            A dictionary representation of the risk result. All Phase 5
            and Phase 1.7 fields are included.
        """
        return {
            "max_drawdown": self.max_drawdown,
            "annualized_return": self.annualized_return,
            "annualized_volatility": self.annualized_volatility,
            "sharpe_ratio": self.sharpe_ratio,
            "sortino_ratio": self.sortino_ratio,
            "calmar_ratio": self.calmar_ratio,
            "beta": self.beta,
            "historical_volatility": self.historical_volatility,
            "tracking_error": self.tracking_error,
            "information_ratio": self.information_ratio,
            "profit_factor": self.profit_factor,
            "benchmark_return": self.benchmark_return,
            "drawdown_series": self.drawdown_series.to_dict(),
            "drawdown_duration": self.drawdown_duration,
            "max_drawdown_duration": self.max_drawdown_duration,
            "current_drawdown_duration": self.current_drawdown_duration,
            "completed_drawdown_durations": self.completed_drawdown_durations,
            "cvar_cva_value": self.cvar_cva_value,
            "ewma_volatility": self.ewma_volatility,
            "notes": self.notes,
            "assumptions": self.assumptions,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class RiskEngine:
    """Compute risk metrics from a returns series.

    Parameters
    ----------
    returns : pandas.Series
        A series of returns (e.g. daily or minute-level).
    benchmark : pandas.Series, optional
        A series of benchmark returns for Beta and Tracking Error
        calculations.  If ``None``, Beta and Tracking Error will be
        ``NaN``.
    periods_per_year : int, optional
        Number of periods per year for annualization (e.g. 252 for
        daily, 390 for minute-level), by default 252.
    risk_free_rate : float, optional
        The risk-free rate (annualized), by default 0.0.

    Attributes
    ----------
    returns : pandas.Series
        The cleaned (NaN-dropped) returns series.
    benchmark : pandas.Series or None
        The cleaned benchmark returns series, or ``None``.
    periods_per_year : int
        The number of periods per year for annualization.
    risk_free_rate : float
        The annualized risk-free rate.

    Examples
    --------
    >>> from math_engine.risk_engine import RiskEngine
    >>> engine = RiskEngine(returns, benchmark=benchmark_returns)
    >>> result = engine.run_all()
    >>> print(engine.summary())
    """

    def __init__(
        self,
        returns: pd.Series,
        benchmark: pd.Series | None = None,
        periods_per_year: int = 252,
        risk_free_rate: float = 0.0,
    ) -> None:
        self.returns: pd.Series = returns.dropna()
        self.benchmark: pd.Series | None = benchmark.dropna() if benchmark is not None else None
        self.periods_per_year: int = periods_per_year
        self.risk_free_rate: float = risk_free_rate
        self._result: RiskResult | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_all(self) -> RiskResult:
        """Run all risk analyses and return the result.

        Computes drawdown, Sortino ratio, Calmar ratio, Beta,
        historical volatility, and tracking error in a single pass.

        Returns
        -------
        RiskResult
            A structured result containing all computed risk metrics.
        """
        logger.info(
            "Running risk analysis on %d returns (periods_per_year=%d, risk_free_rate=%.4f)",
            len(self.returns),
            self.periods_per_year,
            self.risk_free_rate,
        )

        if len(self.returns) == 0:
            return RiskResult(
                notes=["No returns data available for analysis."],
            )

        # --- Drawdown ---------------------------------------------------
        # Cumulative returns: (1 + r).cumprod()
        cumulative = (1 + self.returns).cumprod()
        running_max = cumulative.cummax().clip(lower=1.0)
        drawdown_series = (cumulative - running_max) / running_max
        max_drawdown = float(drawdown_series.min())

        # --- Sortino Ratio ----------------------------------------------
        # Sortino = (mean_return - risk_free_rate) / downside_deviation
        # Downside deviation uses only returns below the risk-free rate.
        mar = self.risk_free_rate / self.periods_per_year
        excess = self.returns - mar
        downside = excess[excess < 0]
        downside_deviation = float(np.sqrt((downside**2).mean())) if len(downside) > 0 else 0.0

        if downside_deviation > 0:
            sortino_ratio = float((self.returns.mean() - mar) / downside_deviation)
        else:
            sortino_ratio = float("inf")

        # --- Calmar Ratio -----------------------------------------------
        # Calmar = (mean_return - risk_free_rate) / |max_drawdown|
        if max_drawdown != 0:
            calmar_ratio = float((self.returns.mean() - mar) / abs(max_drawdown))
        else:
            warnings.warn(
                "Calmar ratio is undefined when max drawdown is 0 "
                "(no portfolio decline during the period).  Returning NaN.",
                UserWarning,
                stacklevel=2,
            )
            calmar_ratio = float("nan")

        # --- Beta -------------------------------------------------------
        # Beta = Cov(returns, benchmark) / Var(benchmark)
        beta = float("nan")
        if self.benchmark is not None and len(self.benchmark) > 0:
            # Align the two series on common indices
            aligned = pd.concat([self.returns, self.benchmark], axis=1, join="inner")
            if len(aligned) > 1:
                r = aligned.iloc[:, 0]
                b = aligned.iloc[:, 1]
                cov_rb = scalar_float(covariance(r, b))
                var_b = float(b.var())
                if var_b > 0:
                    beta = cov_rb / var_b

        # --- Historical Volatility --------------------------------------
        # Annualized standard deviation of returns
        historical_volatility = float(self.returns.std() * np.sqrt(self.periods_per_year))
        self.historical_volatility = historical_volatility

        # --- Tracking Error ---------------------------------------------
        # Annualized standard deviation of active returns
        tracking_error = float("nan")
        if self.benchmark is not None and len(self.benchmark) > 0:
            aligned = pd.concat([self.returns, self.benchmark], axis=1, join="inner")
            if len(aligned) > 1:
                r = aligned.iloc[:, 0]
                b = aligned.iloc[:, 1]
                active_returns = r - b
                tracking_error = float(active_returns.std() * np.sqrt(self.periods_per_year))
        self.tracking_error = tracking_error

        # --- Drawdown Duration -------------------------------------------------------
        # Compute drawdown durations from the drawdown series.
        # Algorithm O(n): track underwater periods and their durations.
        # - max_drawdown_duration: longest single drawdown period (observations)
        # - current_drawdown_duration: how long current drawdown has persisted
        # - completed_drawdown_durations: list of all completed durations
        #
        # Distinguish between:
        #   1. Maximum drawdown duration (completed longest period)
        #   2. Current drawdown duration (ongoing, may be unrecovered at end)
        #   3. Average drawdown duration (mean of completed periods)
        #   4. Recovery duration (not directly stored but implied by duration tracking)
        #
        # For irregularly sampled data, duration is in observation counts.
        #
        if len(self.returns) == 0:
            max_drawdown_duration = float("nan")
            current_drawdown_duration = float("nan")
            completed_drawdown_durations = []
        else:
            # Compute underwater mask: drawdown < 0 means underwater
            underwater = drawdown_series < 0

            in_drawdown = False
            current_duration = 0
            durations = []
            current_drawdown_duration = 0

            for is_underwater in underwater.values:
                if is_underwater and not in_drawdown:
                    # Transitioning into drawdown
                    in_drawdown = True
                    current_duration = 1
                elif is_underwater and in_drawdown:
                    # Still in drawdown
                    current_duration += 1
                elif not is_underwater and in_drawdown:
                    # Transitioning out of drawdown (recovery)
                    durations.append(current_duration)
                    in_drawdown = False
                    current_duration = 0
                else:
                    # Not in drawdown, duration resets
                    current_duration = 0

            # After loop: handle ongoing drawdown
            if in_drawdown:
                current_drawdown_duration = current_duration
                durations.append(current_duration)

            max_drawdown_duration = max(durations) if durations else 0.0
            completed_drawdown_durations = durations

        # --- Downside deviation (annualized) ---------------------------
        downside_deviation = float(downside_deviation * np.sqrt(self.periods_per_year))

        # --- Recovery times ---------------------------------------------
        # Recovery time is the number of periods from the trough of a
        # drawdown episode to the point where the cumulative value returns
        # to the previous peak.
        cumulative_values = cumulative.to_numpy(dtype=float)
        recovery_times: list[float] = []
        peak_level = 1.0
        in_episode = False
        episode_peak = 1.0
        trough_idx = -1
        trough_value = float("inf")
        for idx, value in enumerate(cumulative_values):
            if not in_episode:
                if value >= peak_level:
                    peak_level = float(value)
                else:
                    in_episode = True
                    episode_peak = peak_level
                    trough_idx = idx
                    trough_value = float(value)
            else:
                if value < trough_value:
                    trough_value = float(value)
                    trough_idx = idx
                if value >= episode_peak:
                    recovery_times.append(float(idx - trough_idx))
                    in_episode = False
                    peak_level = float(value)

        if len(drawdown_series) > 0:
            trough_position = int(np.argmin(drawdown_series.to_numpy(dtype=float)))
            running_max_values = running_max.to_numpy(dtype=float)
            recovery_position = None
            if trough_position < len(cumulative_values) - 1:
                target = running_max_values[trough_position]
                for idx in range(trough_position + 1, len(cumulative_values)):
                    if cumulative_values[idx] >= target:
                        recovery_position = idx
                        break
            if recovery_position is not None:
                max_recovery_time = float(recovery_position - trough_position)
            else:
                max_recovery_time = float("nan")
        else:
            max_recovery_time = float("nan")
        average_recovery_time = (
            float(np.mean(recovery_times)) if recovery_times else float("nan")
        )
        longest_recovery_time = (
            float(max(recovery_times)) if recovery_times else float("nan")
        )

        # --- Rolling drawdown -------------------------------------------
        rolling_drawdown_window = max(2, min(20, len(self.returns))) if len(self.returns) else 20
        if len(self.returns) > 0:
            rolling_drawdown_series = drawdown_series.rolling(
                window=rolling_drawdown_window, min_periods=1
            ).min()
            worst_rolling_drawdown = float(rolling_drawdown_series.min())
        else:
            rolling_drawdown_series = pd.Series(dtype=float)
            worst_rolling_drawdown = float("nan")

        # --- CVaR / Expected Shortfall -----------------------------------------
        # Historical CVaR at 95% confidence level (default)
        confidence_level = 0.95
        if len(self.returns) > 0:
            returns_array = np.asarray(self.returns.values, dtype=float)
            var_threshold = float(np.quantile(returns_array, 1.0 - confidence_level))
            tail = returns_array[returns_array <= var_threshold]
            cvar_value = float(np.mean(tail)) if tail.size else var_threshold
        else:
            cvar_value = float("nan")
        expected_shortfall = cvar_value

        # --- EWMA Volatility -------------------------------------------------
        # Exponentially weighted moving average volatility
        # Uses the statistics.ewma function with default span of 20
        # Annualized using sqrt(periods_per_year)
        try:
            ewma_series = ewma(self.returns, span=20)
            ewma_vol = float(ewma_series.iloc[-1]) * np.sqrt(self.periods_per_year)
        except Exception:
            ewma_vol = float("nan")
        # ---------------------------------------------------------------------

        # --- Compute position series (cumulative portfolio value growth) ---
        # position_series tracks the portfolio value starting from 1.0,
        # compounded by each period's returns.
        position_series = (1 + self.returns).cumprod()

        # --- Compute cash series ---
        # Simple cash model: cash starts at 1.0 and earns the risk-free rate
        # proportional to the risk-free rate and periods per year.
        # For each period, the cash grows at the risk-free rate.
        mar = self.risk_free_rate / self.periods_per_year
        cash_returns = pd.Series(
            [mar] * len(self.returns), index=self.returns.index
        )
        cash_series = (1 + cash_returns).cumprod()

        # --- RiskResult construction -------------------------------------------
        # Compute annualized return
        annualized_return = float(self.returns.mean() * self.periods_per_year)

        # Compute Sharpe ratio: (mean_return - risk_free_rate) / volatility
        # Use historical volatility as the denominator
        if self.historical_volatility > 0:
            sharpe_ratio = float((self.returns.mean() - self.risk_free_rate / self.periods_per_year) / self.historical_volatility * np.sqrt(self.periods_per_year))
        else:
            sharpe_ratio = float("nan")

        # Compute profit factor: gross profits / gross losses
        # Partition returns into positive and negative groups
        positive_returns = self.returns[self.returns > 0]
        negative_returns = self.returns[self.returns < 0]
        gross_profits = float(positive_returns.sum()) if len(positive_returns) > 0 else 0.0
        gross_losses = float(abs(negative_returns.sum())) if len(negative_returns) > 0 else 0.0
        if gross_losses > 0:
            profit_factor = gross_profits / gross_losses
        else:
            profit_factor = float("inf") if gross_profits > 0 else float("nan")

        # Compute benchmark return (annualized)
        benchmark_return_nan = float("nan")
        if self.benchmark is not None and len(self.benchmark) > 0:
            benchmark_return_nan = float(self.benchmark.mean() * self.periods_per_year)

        # Compute information ratio: (portfolio_return - benchmark_return) / tracking_error
        # tracking_error is already computed annualized; use it directly
        information_ratio_nan = float("nan")
        if self.tracking_error > 0:
            information_ratio_nan = float(
                (self.returns.mean() * self.periods_per_year - benchmark_return_nan) / self.tracking_error
            )
        elif (
            self.tracking_error == 0
            and not math.isnan(benchmark_return_nan)
            and self.returns.mean() * self.periods_per_year == benchmark_return_nan
        ):
            information_ratio_nan = 0.0

        # Build assumptions and warnings lists
        assumptions_list = []
        warnings_list = []

        # Assumption: risk-free rate is specified as annualized
        assumptions_list.append("risk_free_rate is annualized and divided by periods_per_year")

        # Warning if no benchmark provided for information ratio
        if self.benchmark is None:
            warnings_list.append("information_ratio is NaN: no benchmark provided")

        # Warning if all returns are positive or negative
        if len(positive_returns) == 0:
            warnings_list.append("no positive returns observed; profit_factor is NaN")
        if len(negative_returns) == 0:
            warnings_list.append("no negative returns observed; profit_factor is NaN")

        # --- RiskResult construction -------------------------------------------
        # Construct notes from assumptions and any specific observations
        notes_list = list(assumptions_list)
        if max_drawdown < 0:
            notes_list.append("maximum drawdown observed during analysis period")
        if len(positive_returns) > 0 and len(negative_returns) > 0:
            notes_list.append("both positive and negative returns observed")
        if self.historical_volatility > 0:
            notes_list.append("volatility computed from returns standard deviation")

        result = RiskResult(
            max_drawdown=max_drawdown,
            annualized_return=annualized_return,
            annualized_volatility=historical_volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            beta=beta,
            historical_volatility=historical_volatility,
            tracking_error=tracking_error,
            information_ratio=information_ratio_nan,
            profit_factor=profit_factor,
            benchmark_return=benchmark_return_nan,
            drawdown_series=drawdown_series,
            drawdown_duration=max_drawdown_duration,
            current_drawdown_duration=current_drawdown_duration,
            completed_drawdown_durations=completed_drawdown_durations,
            cvar_cva_value=cvar_value,
            expected_shortfall=expected_shortfall,
            downside_deviation=downside_deviation,
            max_recovery_time=max_recovery_time,
            average_recovery_time=average_recovery_time,
            longest_recovery_time=longest_recovery_time,
            worst_rolling_drawdown=worst_rolling_drawdown,
            rolling_drawdown_window=rolling_drawdown_window,
            rolling_drawdown_series=rolling_drawdown_series,
            ewma_volatility=ewma_vol,
            notes=notes_list,
            assumptions=assumptions_list,
            warnings=warnings_list,
            metadata={
                "expected_shortfall": expected_shortfall,
                "downside_deviation": downside_deviation,
                "max_recovery_time": max_recovery_time,
                "average_recovery_time": average_recovery_time,
                "longest_recovery_time": longest_recovery_time,
                "recovery_times": recovery_times,
                "worst_rolling_drawdown": worst_rolling_drawdown,
                "rolling_drawdown_window": rolling_drawdown_window,
            },
            position_series=position_series,
            cash_series=cash_series,
        )
        self._result = result
        return result

    def summary(self) -> dict[str, Any]:
        """Return a summary of the risk analysis results.

        If :meth:`run_all` has not been called yet, it will be called
        automatically.

        Returns
        -------
        dict
            A dictionary with max drawdown, Sortino ratio, Calmar
            ratio, beta, historical volatility, tracking error, EWMA
            volatility, and drawdown/CVaR metrics.
        """
        if self._result is None:
            self.run_all()
        if self._result is None:
            raise RuntimeError("Analysis result is unavailable; run_all() may have failed.")
        return {
            "Max Drawdown": self._result.max_drawdown,
            "Annualized Return": self._result.annualized_return,
            "Annualized Volatility": self._result.annualized_volatility,
            "Sharpe Ratio": self._result.sharpe_ratio,
            "Sortino Ratio": self._result.sortino_ratio,
            "Calmar Ratio": self._result.calmar_ratio,
            "Beta": self._result.beta,
            "Historical Volatility": self._result.historical_volatility,
            "Tracking Error": self._result.tracking_error,
            "Information Ratio": self._result.information_ratio,
            "Profit Factor": self._result.profit_factor,
            "Benchmark Return": self._result.benchmark_return,
            "EWMA Volatility": self._result.ewma_volatility,
            "Max Drawdown Duration": self._result.max_drawdown_duration,
            "Current Drawdown Duration": self._result.current_drawdown_duration,
            "Completed Drawdown Durations": self._result.completed_drawdown_durations,
            "CVaR / Expected Shortfall": self._result.cvar_cva_value,
            "Notes": self._result.notes,
            "Assumptions": self._result.assumptions,
            "Warnings": self._result.warnings,
            "Metadata": self._result.metadata,
            "Position Series": self._result.position_series.tolist(),
            "Cash Series": self._result.cash_series.tolist(),
        }
    def explain(self) -> str:
        """Return a human-readable explanation of the risk analysis.

        The string follows the Phase-1.10 principle that reports must never
        make weak evidence look conclusive.  It lists:

        * what data was analysed (number of returns, risk-free rate,
          benchmark presence);
        * which metrics were computed;
        * the key assumptions that were made;
        * any warnings that were generated.
        """
        if self._result is None:
            self.run_all()
        if self._result is None:
            raise RuntimeError("Analysis result is unavailable; run_all() may have failed.")

        r = self._result
        parts = [
            f"Risk analysis on {len(self.returns)} returns (periods_per_year={self.periods_per_year}, risk_free_rate={self.risk_free_rate:.4f})",
        ]
        if self.benchmark is not None:
            parts.append("using benchmark of same length")
        else:
            parts.append("no benchmark provided")

        # core metrics
        metric_lines = []
        metric_lines.append(f"  • Max Drawdown: {r.max_drawdown:.2%}")
        metric_lines.append(f"  • Annualized Return: {r.annualized_return:.4f}")
        metric_lines.append(f"  • Annualized Volatility: {r.annualized_volatility:.4f}")
        metric_lines.append(f"  • Sharpe Ratio: {r.sharpe_ratio:.4f}")
        metric_lines.append(f"  • Sortino Ratio: {r.sortino_ratio:.4f}")
        metric_lines.append(f"  • Calmar Ratio: {r.calmar_ratio:.4f}")
        if r.beta != r.beta:  # NaN check
            metric_lines.append("  • Beta: NaN (no benchmark)")
        else:
            metric_lines.append(f"  • Beta: {r.beta:.4f}")
        metric_lines.append(f"  • CVaR (95%): {r.cvar_cva_value:.4f}")
        if r.information_ratio != r.information_ratio:  # NaN check
            metric_lines.append("  • Information Ratio: NaN (no benchmark)")
        else:
            metric_lines.append(f"  • Information Ratio: {r.information_ratio:.4f}")
        if r.profit_factor == float("inf"):
            metric_lines.append("  • Profit Factor: inf")
        elif r.profit_factor != r.profit_factor:
            metric_lines.append("  • Profit Factor: NaN")
        else:
            metric_lines.append(f"  • Profit Factor: {r.profit_factor:.4f}")
        parts.append("\n".join(metric_lines))

        # assumptions & warnings
        if r.assumptions:
            parts.append("Assumptions: " + "; ".join(r.assumptions))
        if r.warnings:
            parts.append("Warnings: " + "; ".join(r.warnings))

        return "\n".join(parts)

    def results(self) -> RiskResult:
        """Return the full risk analysis results.

        If :meth:`run_all` has not been called yet, it will be called
        automatically.

        Returns
        -------
        RiskResult
            The full structured result.
        """
        if self._result is None:
            self.run_all()
        if self._result is None:
            raise RuntimeError("Analysis result is unavailable; run_all() may have failed.")
        return self._result
