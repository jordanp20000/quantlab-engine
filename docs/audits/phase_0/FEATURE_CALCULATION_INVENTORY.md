# QuantLab Phase 0: Feature and Calculation Inventory — Summary

## Status Legend
| Status | Meaning |
|---|---|
| VERIFIED | Implementation and correctness evidence both exist |
| IMPLEMENTED | Functionality exists, correctness not fully established |
| PARTIAL | Some functionality exists, important behavior missing |
| STUB | Placeholder / nonfunctional |
| BROKEN | Fails claimed conditions |
| DUPLICATED | Overlapping implementations |
| DEPRECATED | Should not be treated as supported |

## Inventory Overview

| Category | Status | Key Files |
|---|---|---|
| Data Loading | IMPLEMENTED | `data/loader.py`, `data/models.py` |
| Data Validation | IMPLEMENTED | `data/validation.py` |
| Performance Analytics | IMPLEMENTED | `analytics/performance.py` |
| Risk Analytics | IMPLEMENTED (via math_engine) | `analytics/risk.py` |
| Statistical Analytics | IMPLEMENTED (via math_engine) | `analytics/statistics.py` |
| Portfolio Accounting | STUB | None |
| Optimization | STUB | None |
| Backtesting | STUB | None |
| Advanced Risk | STUB | None |
| Factor Modeling | STUB | None |
| Currency/Frequency | STUB | None |
| Walk-Forward / Leakage | STUB | `config.py` (policy defined, not enforced) |

## Detailed Features

### Performance: Simple/Log Returns, Cumulative Return, Volatility, Max Drawdown, Sharpe/Sortino/Calmar — IMPLEMENTED
- `performance()` computes all from price data via `PortfolioData`
- Annualization: `std * sqrt(periods_per_year)`
- Known: conventions need verification vs. industry standards

### Risk: CVaR (95%), Beta, Tracking Error, Historical Volatility, EWMA Volatility — IMPLEMENTED (partial)
- `risk()` wraps `math_engine.RiskEngine`
- CVaR from sorted drawdown tail at fixed 95% confidence
- Benchmark-enabled beta/tracking error
- math_engine external dependency required

### Statistics: Summary, Skewness, Kurtosis, Autocorrelation, Correlation, Covariance — IMPLEMENTED (partial)
- `statistics()` wraps `math_engine.StatisticalEngine`
- Standard descriptive statistics
- math_engine external dependency required

### Portfolio Data Model: `PortfolioData(df, datetime_column, price_column)` — IMPLEMENTED
- Wraps DataFrame with metadata
- Returns property for simple/log returns
- No position/cash/transaction tracking

### Validation: `validate(PortfolioData)` → `ValidationResult` — IMPLEMENTED
- Checks: missing numeric cols, missing values, duplicate rows, datetime validity, all-NaN columns
- Structural only; no financial integrity checks

### Config: `SDKConfig` frozen dataclass — IMPLEMENTED
- `risk_free_rate=0.0`, `periods_per_year=252`, `leakage_gap_policy`, `warnings_threshold`
- Immutable after init; global `get_config()` / `set_config()`

### Data Loading: `load_csv()`, `load_portfolio()`, `load_dataframe()` — IMPLEMENTED
- Auto-detect datetime/price columns
- CSV reading with error handling
- Returns `pd.DataFrame` or `PortfolioData`

## Status Summary

| Status | Feature Count |
|---|---|
| IMPLEMENTED | ~12 |
| PARTIAL | ~5 |
| STUB | ~50+ |
| VERIFIED | 0 |
| BROKEN | 0 |

## Key Gaps

1. **No portfolio accounting** — no positions, cash, P&L, NAV, transaction tracking
2. **No optimization** — no mean-variance, risk parity, Black-Litterman, etc.
3. **No backtesting** — no strategy simulation, rebalancing, transaction costs, slippage
4. **No advanced risk** — no historical/parametric VaR, Monte Carlo, stress testing, risk decomposition
5. **No factor modeling** — no factor exposures, factor covariance
6. **No currency/frequency handling** — no forex, frequency normalization
7. **Leakage policy defined but not enforced** — `leakage_gap_policy` in config but not used by analytics
8. **math_engine external dependency** — risk and statistics require external package not in repo