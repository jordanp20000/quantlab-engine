# Integration Guide

## Independent Consumer Integration

This guide demonstrates how an independent Python application can consume QuantLab
without repository-specific configuration.

### 1. Create a fresh virtual environment

```bash
python -m venv consumer-env
source consumer-env/bin/activate  # on Windows: consumer-env\Scripts\activate
```

### 2. Install the built wheel

```bash
pip install /path/to/dist/quantlab-0.1.0-py3-none-any.whl
```

### 3. Create a separate consumer directory

```bash
mkdir my-consumer
cd my-consumer
```

### 4. Import only documented public SDK interfaces

```python
# Import only what's documented in the public API
from quantlab import get_config, QuantLabResult
from quantlab.analytics.risk import risk
from math_engine.risk_engine import RiskEngine, RiskResult
import pandas as pd

# No imports from the repository's src/ directory
# No editable installations
```

### 5. Load representative data

```python
# Generate representative returns data
returns = pd.Series([0.01, -0.02, 0.015, -0.01, 0.025, -0.015, 0.03])

# Or load from a CSV file
# returns = pd.read_csv("my_returns.csv", parse_dates=["date"], index_col="date")["returns"]
```

### 6. Execute a supported workflow

```python
# 1. Get configuration
cfg = get_config()
print(f"Config: risk_free_rate={cfg.risk_free_rate}, periods_per_year={cfg.periods_per_year}")

# 2. Compute risk metrics
risk_result = risk(returns, periods_per_year=252)
print(f"Risk metrics: max_drawdown={risk_result.max_drawdown}, sortino={risk_result.sortino_ratio}")

# 3. Create a QuantLabResult
from quantlab.results.base import QuantLabResult
result = QuantLabResult(
    value=42.0,
    interpretation="Positive alpha detected",
    assumptions=["trending market"],
    warnings=[],
    metadata={"source": "consumer-test", "date": "2026-01-01"}
)
result_dict = result.to_dict()
print(f"Serialized result: {result_dict}")
assert set(result_dict.keys()) == {"value", "interpretation", "assumptions", "warnings", "metadata"}

# 4. Run RiskEngine analysis
engine = RiskEngine(returns)
engine.run_all()
summary = engine.summary()
print(f"Summary keys: {list(summary.keys())}")
assert set(summary.keys()) == {
    "Max Drawdown", "Sortino Ratio", "Calmar Ratio", "Beta",
    "Historical Volatility", "Tracking Error", "EWMA Volatility",
    "Max Drawdown Duration", "Current Drawdown Duration",
    "Completed Drawdown Durations", "CVaR / Expected Shortfall"
}

result_engine = engine.results()
rd = result_engine.to_dict()
assert set(rd.keys()) == {
    "max_drawdown", "sortino_ratio", "calmar_ratio", "beta",
    "historical_volatility", "tracking_error", "drawdown_series",
    "notes", "max_drawdown_duration", "current_drawdown_duration",
    "completed_drawdown_durations", "cvar_cva_value", "ewma_volatility"
}
```

### 6. Serialize the output

```python
# QuantLabResult serialization
print(f"QuantLabResult.to_dict() keys: {list(result.to_dict().keys())}")
assert len(result.to_dict()) == 5

# RiskResult serialization
print(f"RiskResult.to_dict() keys: {list(rd.keys())}")
assert len(rd) == 13

# RiskEngine summary serialization
print(f"RiskEngine.summary() keys: {list(summary.keys())}")
assert len(summary) == 11
```

### 7. Verify documented contracts

```python
# All three contracts are verified and deterministic
import json

# 1. QuantLabResult.to_dict() — 5 keys
qr = QuantLabResult(value=1, interpretation="x", assumptions=[1], warnings=[2], metadata={3: 4})
d = qr.to_dict()
assert set(d.keys()) == {"value", "interpretation", "assumptions", "warnings", "metadata"}
json.dumps(d)  # should be serializable

# 2. RiskResult.to_dict() — 13 keys
engine = RiskEngine(returns)
r = engine.run_all()
d = r.to_dict()
assert len(d) == 13
json.dumps(d)

# 3. RiskEngine.summary() — 11 keys
s = engine.summary()
assert len(s) == 11
json.dumps(s)
```

### 7. Confirm imports resolve to installed distributions

```python
import quantlab
print(f"quantlab.__file__: {quantlab.__file__}")
# Should print site-packages path, not src/ directory path

from math_engine.risk_engine import RiskEngine, RiskResult
# Should import from installed math_engine, not from repository src/
```

## Integration Notes

- **No editable installations**: Use `pip install <wheel>` not `pip install -e .`
- **No source-tree imports**: All imports must resolve to the installed distribution
- **Only documented interfaces**: Use only the symbols listed in the Public API Reference
- **Deterministic serialization**: `QuantLabResult.to_dict()` always returns 5 keys;
  `RiskResult.to_dict()` always returns 13 keys; `RiskEngine.summary()` always returns 11 keys
- **Compatible input data**: `pandas.Series` of returns is the standard input format
- **Error handling**: `quantlab.QuantLabValidationError` raised for invalid input;
  `RuntimeError` if `run_all()` has not been called

## Troubleshooting

| Issue | Resolution |
|---|---|
| `No module named quantlab` | Re-run `pip install quantlab` or verify wheel path |
| `ImportError: math_engine not found` | Ensure wheel includes math_engine (it does for v0.1.0) |
| `ImportError from src/` | Uninstall and reinstall; ensure no `sys.path` manipulation |
| `QuantLabResult.to_dict() returns wrong key count` | Check that you're using `QuantLabResult`, not `RiskResult` |
| `RiskEngine.summary() returns wrong key count` | Test was updated; actual impl returns 11 keys |