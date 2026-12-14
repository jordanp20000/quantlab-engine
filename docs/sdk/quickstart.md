# Quickstart

## Minimal working example

This quickstart demonstrates the core QuantLab workflow in just a few lines of code.

### 1. Import QuantLab

```python
import quantlab
from quantlab import get_config, load_portfolio, validate, risk
from math_engine.risk_engine import RiskEngine, RiskResult
```

### 2. Get configuration

```python
cfg = get_config()
print(f"Risk-free rate: {cfg.risk_free_rate}")
print(f"Periods per year: {cfg.periods_per_year}")
```

### 3. Load a portfolio (or supported dataset)

```python
# Load from a CSV file containing price data
portfolio = load_portfolio("prices.csv", datetime_column="date", price_column="close")
```

### 3. Validate input data

```python
import pandas as pd
returns = pd.Series([0.01, -0.02, 0.015, -0.01, 0.02])
try:
    validated = validate(returns)
    print(f"Validated returns: {len(validated)} observations")
except Exception as e:
    print(f"Validation error: {type(e).__name__}: {e}")
```

### 4. Compute risk metrics

```python
returns = pd.Series([0.01, -0.02, 0.015, -0.01, 0.02])
risk_metrics = risk(returns, periods_per_year=252)
print(f"Max Drawdown: {risk_metrics.max_drawdown}")
print(f"Sortino Ratio: {risk_metrics.sortino_ratio}")
print(f"CVaR: {risk_metrics.cvar}")
```

### 5. Create and serialize a result

```python
from quantlab.results.base import QuantLabResult

qr = QuantLabResult(
    value=42.0,
    interpretation="Positive momentum detected",
    assumptions=["trending market", "low volatility"],
    warnings=["volume below threshold"],
    metadata={"source": "daily_returns", "run_id": "001"}
)

# Serialize to dictionary
qr_dict = qr.to_dict()
print(f"Serialized result keys: {list(qr_dict.keys())}")
print(f"Serialized result: {qr_dict}")

# The 5-key contract is deterministic
qr2 = QuantLabResult(value=42, interpretation="test")
assert qr2.to_dict() == {"value": 42, "interpretation": "test", "assumptions": [], "warnings": [], "metadata": {}}
```

### 6. Access RiskEngine results

```python
from math_engine.risk_engine import RiskEngine

returns = pd.Series([0.01, -0.02, 0.015, -0.01, 0.02])
engine = RiskEngine(returns)
engine.run_all()

# Get summary
summary = engine.summary()
print(f"Summary keys: {list(summary.keys())}")
print(f"Max Drawdown: {summary['Max Drawdown']}")

# Get full results
results = engine.results()
print(f"RiskResult type: {type(results)}")
print(f"RiskResult.to_dict() keys: {list(results.to_dict().keys())}")
print(f"Number of keys: {len(results.to_dict())}")
# 13 keys: max_drawdown, sortino_ratio, calmar_ratio, beta, historical_volatility, 
#          tracking_error, drawdown_series, notes, max_drawdown_duration, 
#          current_drawdown_duration, completed_drawdown_durations, cvar_cva_value, ewma_volatility
```

### Congratulations!

You've just completed a minimal QuantLab workflow. You've:

1. ✅ Imported the SDK
2. ✅ Gotten configuration
3. ✅ Validated input data
4. ✅ Computed risk metrics
5. ✅ Created and serialized a `QuantLabResult`
6. ✅ Accessed `RiskEngine` results and `RiskResult.to_dict()`

For more advanced use cases, see the [API Reference](docs/sdk/api_reference.md) and [Integration Guide](docs/sdk/integration_guide.md).