# QuantLab Phase 0: SDK Distribution Assessment

## Current State: State 1 — Works from repo checkout (with math_engine dependency)

### Install & Import
- `import quantlab` works from repo `src/quantlab` with math_engine installed
- `pip install -e .` from repo root: NOT VERIFIED
- `pip install quantlab` from PyPI: NOT AVAILABLE

### Public API
Exported from `quantlab.__init__`:
- `SDKConfig`, `get_config()`, `set_config()`
- `QuantLabError`, `QuantLabDataError`, `QuantLabValidationError`, `QuantLabAnalysisError`, `QuantLabLeakageError`, `QuantLabConfigurationError`
- `PortfolioData`
- `load_portfolio()`, `load_dataframe()`
- `validate()`
- `performance()`, `risk()`, `statistics()`
- `QuantLabResult`

### Import-Chain Reliability
- ✓ Core imports work from repo source
- ✗ `analytics/risk.py` → `math_engine.risk_engine.RiskEngine` — fails without math_engine
- ✗ `analytics/statistics.py` → `math_engine.statistical_engine.StatisticalEngine` — fails without math_engine
- ✗ Global `set_config()` — modifies global state, not thread-safe

### Package Boundaries
- `src/quantlab` package: ✓ (has `__init__.py`)
- Subpackages: `data`, `analytics`, `results` — all have `__init__.py`
- `math_engine`: ✗ NOT IN REPO — external dependency required

### Build Distribution
- Wheel generation: NOT VERIFIED
- Source distribution: NOT VERIFIED
- Package not published to PyPI

### Dependency Declarations
- Direct: `pandas`, `numpy` (via source code)
- Required external: `math_engine` — for risk and statistics engines
- Optional: not well documented

### Type Annotations
- Present throughout (`from __future__ import annotations`)
- MyPy cache exists — type checking infrastructure present

### Structured Exceptions
- Good hierarchy: `QuantLabError` → `QuantLabDataError` → `QuantLabValidationError` → `QuantLabAnalysisError`
- Plus `QuantLabLeakageError` and `QuantLabConfigurationError`
- All accept `message: str`

### Result Serialization
- `QuantLabResult.to_dict()` — serializes to plain dict
- `PerformanceResult`, `RiskMetricsResult`, `StatisticalMetrics`, `ValidationResult` — all dataclasses with plain Python fields
- Fields: floats, str, `pd.Series`, `list`, `dict`

### Configuration Isolation
- `SDKConfig` frozen dataclass — immutable after init
- Global `_config` variable — `get_config()` / `set_config()` 
- ❌ No per-engine isolation — global config affects all calls
- ❌ Cannot create independent instances with different configs

### Documentation (existing docs in `docs/`)
- `sdk/installation.md`, `sdk/api_reference.md`, `sdk/quickstart.md`, `sdk/integration_guide.md`
- `embedding_guide.md`, `api_reference.md` (top-level)
- NOT ALL verified against actual code

### External Consumer Compatibility
- ❌ NOT VERIFIED — no evidence QuantLab used as dependency in external app
- Primary blocker: `math_engine` dependency
- Secondary: no portfolio accounting, no backtesting, no optimization

## Three States Summary

| State | Achievable | Blockers |
|---|---|---|
| Works from repo checkout | ✓ YES | math_engine dependency |
| Installs as Python dist | ✗ NOT VERIFIED | pip install process, math_engine |
| Embedded in another app | ✗ NOT VERIFIED | math_engine, no portfolio accounting, global config |

**Highest achievable: State 1 — repo checkout with math_engine installed**