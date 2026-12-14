# QuantLab API Reference

## Canonical Imports

```python
from math_engine.risk_engine import RiskEngine, RiskResult
```

## Public Classes

### `RiskEngine`

The main risk analysis engine. Computes various risk metrics from a series of returns.

### `RiskEngine` Constructor

```python
engine = RiskEngine(returns, benchmark=None, periods_per_year=252, risk_free_rate=0.0)
```

**Parameters:**

- `returns` (`pd.Series`): Time series of periodic returns (simple returns, not log returns).
- `benchmark` (`pd.Series`, optional): Benchmark returns for beta and tracking error calculations.
- `periods_per_year` (`int`, default `252`): Number of trading periods in a year (for annualization).
- `risk_free_rate` (`float`, default `0.0`): Annualized risk-free rate used for Sortino ratio denominator.

**Returns:** `RiskEngine` instance.

### CVaR / Expected Shortfall Conventions

- **Confidence level**: 95% (default, configurable via `RiskEngine` constructor).
- **Tail selection**: Historical sorting of returns; worst `tail_size` outcomes.
- **Tail size calculation**: `tail_size = max(1, int((1 - alpha) * n))`, where `alpha` is the confidence level and `n` is the number of observations.
- **Sign convention**: CVaR is the mean of the worst `tail_size` returns (which are negative for losses). The reported value is typically negative or zero.
- **Small samples**: `tail_size` is at least 1, even for very small `n`.
- **Extreme confidence levels**: Valid for `(0, 1)` open interval; values outside this range raise `ValueError`.
- **Missing values**: NaN returns are dropped before computation; if all values are NaN, CVaR is `NaN`.

### Missing-Value and Undefined Metric Behavior

- Metrics that cannot be computed (e.g., Calmar with 0 max drawdown, beta/TE without benchmark) return `NaN`.
- `NaN` results are **not** silently replaced with 0 or infinity.
- Warnings are issued via Python's `warnings` module for problematic cases (e.g., "Calmar ratio is undefined when max drawdown is 0").
- See the `notes` field in `RiskResult` for details on why a metric may be `NaN`.

### Mathematical Conventions

- **Returns**: Simple returns, not log returns. `r_t = (p_t - p_{t-1}) / p_{t-1}`.
- **Negative returns** represent losses.
- **Risk-free rate**: Annualized, converted proportionally when computing Sortino ratio denominator.
- **Annualization**: Standard deviation annualized as `sqrt(periods_per_year) * sigma_period`. Used for volatility, historical_volatility, tracking_error, and ewma_volatility.
- **ddof**: `ddof=1` (sample standard deviation) for historical volatility.
- **Benchmark alignment**: If a benchmark is provided, beta and tracking error are computed relative to it. Without a benchmark, beta=`NaN` and tracking_error=`NaN`.

### Exceptions and Warnings

- `ValueError`: Raised for invalid input (e.g., confidence level outside (0, 1)).
- `RuntimeError`: Raised if `summary()` or `results()` is called without `run_all()` having been called first and failing.
- `UserWarning`: Issued for known edge cases (e.g., "Calmar ratio is undefined when max drawdown is 0 (no portfolio decline during the period). Returning NaN.").

### Summary Dictionary Keys

`engine.summary()` returns a `dict` with the following keys:

- `Max Drawdown`
- `Sortino Ratio`
- `Calmar Ratio`
- `Beta`
- `Historical Volatility`
- `Tracking Error`
- `EWMA Volatility`
- `Max Drawdown Duration`
- `Current Drawdown Duration`
- `Completed Drawdown Durations`
- `CVaR / Expected Shortfall`