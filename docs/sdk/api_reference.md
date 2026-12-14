# Public API Reference — Overview

This reference documents the public-facing symbols exported by the `quantlab` package and its dependencies.

## Contract Distinctions (Important)

Do not confuse these three separate contracts:

1. **`QuantLabResult.to_dict()`** — 5 keys: `value`, `interpretation`, `assumptions`, `warnings`, `metadata`. Applies to `QuantLabResult`.

2. **`RiskResult.to_dict()`** — 13 keys. Applies to `RiskResult`.

3. **`RiskEngine.summary()`** — 11 keys. Applies to `RiskEngine.summary()`.

---

## `QuantLabResult` Contract

- **Module**: `quantlab.results.base`
- **5 documented fields**: `value`, `interpretation`, `assumptions`, `warnings`, `metadata`
- **`to_dict()` returns exactly 5 keys**
- **Stability**: ✓ Fixed contract