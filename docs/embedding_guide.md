# QuantLab Embedding Guide

## Installation

QuantLab can be installed as a third-party package:

```bash
pip install quantlab
```

## Canonical Import Paths

```python
from quantlab.math_engine.risk_engine import RiskEngine, RiskResult
```

## Basic Usage

```python
import pandas as pd
from quantlab.math_engine.risk_engine import RiskEngine

returns = pd.Series([0.01, -0.02, 0.015, 0.005, -0.015])
engine = RiskEngine(returns)
result = engine.run_all()

print(f"Max Drawdown: {result.max_drawdown:.4f}")
print(f"CVaR: {result.cvar_cva_value:.4f}")
```

## Supplying Benchmark Data

```python
benchmark = pd.Series([0.005, -0.01, 0.02, 0.008, -0.02])
engine = RiskEngine(returns, benchmark=benchmark)
result = engine.run_all()

print(f"Beta: {result.beta:.4f}")
print(f"Tracking Error: {result.tracking_error:.4f}")
```

## Phase 5 Metrics

```python
print(f"Max Drawdown Duration: {result.max_drawdown_duration:.1f} periods")
print(f"Current Drawdown Duration: {result.current_drawdown_duration:.1f} periods")
print(f"Completed Drawdown Durations: {result.completed_drawdown_durations}")
print(f"CVaR / Expected Shortfall: {result.cvar_cva_value:.4f}")
```

## Serialization

```python
d = result.to_dict()
# Use json.dumps(d, default=str) for NaN-safe serialization
```

## Version Management

```python
import quantlab
print(quantlab.__version__)
```