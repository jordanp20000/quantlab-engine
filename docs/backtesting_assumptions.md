# Backtesting Assumptions & Limitations

## Assumptions
- Returns are **daily** (or per‑period) simple returns, already adjusted for dividends/corporate actions.
- Signals (+1 long, -1 short, 0 flat) are **exactly aligned** with the return series on a 1‑to‑1 basis.
- The initial cash balance is the **total capital** risked; cash evolves only through the formula `cash_t = cash_{t-1} * (1 + r_t) - signal_t * r_t * cash_{t-1}`.
- No external costs (fees, slippage, borrowing costs) are modelled unless explicitly added to the return series.
- Positions are **unit‑less** (e.g., number of contracts) and are directly equal to the signal value.
- Risk metrics computed by `RiskEngine.run_all()` assume a **risk‑free rate** that is annualised and divided by the number of periods per year.

## Limitations
- **No transaction costs** or bid/ask spreads are modelled; equity curves will appear smoother than reality.
- **Leverage** is not explicit; a signal of +1 means “hold one unit of exposure”, which may be too large or too small depending on the user's instrument.
- **Signal look‑ahead**: the engine uses the return of period *t* together with the signal of period *t*. If signals are generated using future information, results will be optimistic.
- **Empty series**: `position_series` and `cash_series` are empty (`pd.Series(dtype=float)`) when the engine is constructed without signals or when the input series are mis‑aligned. Callers should check `.empty` before plotting.
- **Single‑period risk metrics**: `RiskEngine` computes metrics on the *entire* returns series; it does not provide per‑period risk numbers unless the user slices the series themselves.
- **No margin or short‑sale constraints**: a signal of -1 simply shorts the full position; real accounts may have borrowing limits or requirement thresholds.
- **Determinism**: the cash‑evolution formula is deterministic given the same inputs, but any stochastic signal generation will introduce variance not captured here.

## Known Issues (to be resolved)
- `RiskEngine.run_all()` currently has a minor bug where `self.historical_volatility` and `self.tracking_error` are not stored as instance attributes (fixed in this release).
- The `max_drawdown_duration` field in `RiskResult` is initialised to `NaN`; it is populated only when drawdown logic runs (see the algorithm in `run_all()`).
- Independent verification of the backtest cash‑evolution against a third‑party backtest engine is recommended before using results for production decisions.

---

*This document is intended to be kept up‑to‑date as the engine evolves. Please open an issue if you encounter behaviours that contradict these assumptions.*