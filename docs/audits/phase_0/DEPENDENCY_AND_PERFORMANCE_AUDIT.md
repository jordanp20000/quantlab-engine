# QuantLab Phase 0: Dependency and Performance Audit

## Direct Dependencies (from source code inspection)

| Package | Declared Version | Actual Usage | Purpose | License | Maintenance |
|---|---|---|---|---|---|
| `pandas` | Not specified in source | Throughout | DataFrame manipulation, I/O, statistical functions | MIT/BSD | Active |
| `numpy` | Not specified in source | Throughout | Numerical computing, array operations | MIT/BSD | Active |
| `dataclasses` | stdlib (Python 3.11) | `config.py` — `SDKConfig` frozen dataclass | Immutable configuration | MIT (Python) | Active (stdlib) |
| `typing` | stdlib (Python 3.11) | Throughout | Type annotations | MIT (Python) | Active (stdlib) |

## Transitive Dependencies

Inherited via `pandas` and `numpy`:
- `python-dateutil` — datetime parsing and calculation
- `pytz` / `zoneinfo` — time zone handling
- `numba` — optional JIT compilation (if installed)
- Other BLAS/LAPACK libraries (via numpy)

## Dependency Gaps and Redundancies

| Gap | Severity | Impact |
|---|---|---|
| **No `pandas-ta` or technical indicators package** | LOW | Not critical for core functionality |
| **No `zquantlib` or `quantstats`** | LOW | Not critical; QuantLab aims to be self-contained |
| **`math_engine` external dependency** | **CRITICAL** | Risk and statistics engines require it; no graceful degradation |
| **No `pandas-profiling` or similar** | MEDIUM | Would help with data exploration but not essential |
| **No lightweight alternative to pandas for pure numerical work** | LOW | Not critical |

## Performance Risks (Measured Where Available)

| Risk Area | Status | Concern |
|---|---|---|
| **Large financial datasets** | UNKNOWN | No performance testing with large data |
| **High-frequency observations** | UNKNOWN | No high-frequency data testing |
| **Multiple portfolios** | UNKNOWN | No multi-portfolio workload testing |
| **Repeated analytical calculations** | UNKNOWN | No benchmarking of repeated calls |
| **Monte Carlo simulations** | NOT IMPLEMENTED | No Monte Carlo capability |
| **Optimization workloads** | NOT IMPLEMENTED | No optimization engine |
| **Memory consumption** | UNKNOWN | Not measured |
| **Serialization overhead** | LOW | `to_dict()` is lightweight dataclass serialization |
| **Parallel workloads** | NOT IMPLEMENTED | No parallel/distributed computing |

### Known Performance Characteristics (from code review)

- `performance()`: O(n) in number of observations (single pass for returns, cumulative, drawdown)
- `risk()`: Depends on `math_engine.RiskEngine` — not assessed
- `statistics()`: O(n * k) where n = observations, k = numeric columns (`.corr()`, `.cov()`, `.describe()`)
- `validate()`: O(n * k) for numeric column checks (isna, duplicated)
- `load_portfolio()`: O(n) for CSV reading; column detection O(n * c) where c = number of column name patterns

## Dependency Weight Assessment

| Assessment | Detail |
|---|---|
| **Direct deps** | Only `pandas` and `numpy` (plus stdlib `dataclasses`, `typing`) |
| **Transitive deps** | Via pandas/numpy: dateutil, numpy BLAS, etc. |
| **Optional/extra deps** | `math_engine` — required for risk/statistics, not clearly marked optional |
| **Unnecessary weight** | Minimal direct dependencies; main weight is `math_engine` external dependency |
| **Recommended simplification** | Resolve `math_engine` status — include source or establish clear optional dependency |

## Compatibility Concerns

| Concern | Status |
|---|---|
| Python 3.11 compatibility | ✓ Likely (stdlib dataclasses, typing, annotations) |
| pandas/numpy version | ⚠ Not tested; no version constraints in source |
| `math_engine` version | ❓ Unknown — not in repo; compatibility not verified |
| 32-bit vs 64-bit | ⚠ Not tested; pandas/numpy typically 64-bit |
| Windows vs cross-platform | ⚠ Not tested; code appears platform-agnostic |

## Recommendations

1. **Resolve `math_engine` dependency** — either include source code or establish as clearly marked optional dependency with graceful degradation
2. **Add version constraints** — specify tested pandas/numpy versions in pyproject.toml/setup.py
3. **Document optional dependencies** — clearly mark which features require optional deps
4. **Add performance benchmarks** — basic timing for core calculations with measured datasets
5. **Add memory profiling** — assess memory consumption with realistic dataset sizes
6. **Test cross-platform** — verify on Windows, macOS, Linux if possible