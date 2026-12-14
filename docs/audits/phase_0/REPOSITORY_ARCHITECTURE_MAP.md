# QuantLab Phase 0: Repository Architecture Map

## Package Structure

```
src/quantlab/
├── __init__.py          # Main SDK entry point — re-exports public API
├── config.py            # SDKConfig frozen dataclass; global get_config/set_config
├── exceptions.py        # Exception hierarchy: QuantLabError -> QuantLabDataError
│   ├── QuantLabValidationError
│   ├── QuantLabAnalysisError
│   ├── QuantLabLeakageError
│   └── QuantLabConfigurationError
├── data/                # Data loading, validation, and models
│   ├── __init__.py
│   ├── models.py        # PortfolioData dataclass: df, datetime_column, price_column
│   ├── loader.py        # load_csv(), load_portfolio(), load_dataframe()
│   └── validation.py    # validate() -> ValidationResult + ValidationIssue
├── analytics/           # Analytics engines
│   ├── __init__.py
│   ├── performance.py   # PerformanceResult + performance() function
│   ├── risk.py          # RiskMetricsResult + risk() function (uses math_engine)
│   └── statistics.py    # StatisticalMetrics + statistics() function (uses math_engine)
└── results/             # Result base class
    └── base.py          # QuantLabResult with: value, interpretation, assumptions, warnings, metadata, to_dict()
```

## Key Import Chains

| From → To | Purpose |
|---|---|
| `quantlab.__init__` → all submodules | Public API re-export |
| `analytics/risk.py` → `math_engine.risk_engine.RiskEngine` | Risk computation (external dependency) |
| `analytics/statistics.py` → `math_engine.statistical_engine.StatisticalEngine` | Statistical computation (external dependency) |
| `data/loader.py` → `data/models.py` | PortfolioData wrapper for loaded data |
| `data/validation.py` → `data/models.py` | Validation of PortfolioData instances |
| `data/loader.py` → `exceptions.QuantLabDataError` | Error handling on load failures |

## Data Flow

```
CSV / DataFrame
        │
        ▼
load_csv() / load_dataframe()
        │
        ▼
PortfolioData(df, datetime_column, price_column)  [data/models.py]
        │
        ▼
validate(PortfolioData)  →  ValidationResult  [data/validation.py]
        │
        ▼
PerformanceData → performance()  →  PerformanceResult  [analytics/performance.py]
        │
        ▼
RiskSeries      → risk()           →  RiskMetricsResult  [analytics/risk.py]
        │
        ▼
NumericDataFrame → statistics()  →  StatisticalMetrics  [analytics/statistics.py]
        │
        ▼
QuantLabResult  →  to_dict()      [results/base.py]
```

## Configuration Flow

```
SDKConfig(risk_free_rate=0.0, periods_per_year=252, ...)
        │
        ▼
get_config()  →  global SDKConfig instance
        │
        ▼
Passed as argument to: performance(), risk(), statistics()
```

## External Dependencies

| Package | Location | Purpose |
|---|---|---|
| `math_engine` | **NOT IN REPO** | `risk_engine.RiskEngine` and `statistical_engine.StatisticalEngine` |
| `pandas` | Installed | Data manipulation and analysis |
| `numpy` | Installed | Numerical computing |

## Notes

- No `math_engine` source code exists in the repository; it must be installed as an external dependency
- The `src/quantlab` directory is the Python package; installation requires `pip install -e .` or similar from the repo root
- `QuantLabResult.to_dict()` is the primary serialization method for results
- Configuration is immutable (frozen dataclass) with global default via `get_config()`