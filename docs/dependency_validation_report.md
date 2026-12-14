# QuantLab Validation and Controlled Remediation Report

Updated: 2026-11-05

## Final status: PASS WITH WARNINGS

The latest Phase 1A backtest-accounting implementation passed the full test
suite (625 passed, 12 skipped), Ruff, mypy, full configured Pyright, and the
documented CLI workflows. The 71 project-wide Pyright diagnostics recorded
during Phase 2 were resolved without changing Pyright configuration or
suppressing rules. Warnings remain because this checkout has no Git metadata,
there is no pre-installation test baseline for this exact checkout, Python
3.10 dependency resolution has not been tested in an actual 3.10 environment,
and the backtest still omits borrow availability, borrow costs, and margin
calls.

## Environment

- OS: Microsoft Windows NT 10.0.26300.0
- Python: 3.11.9
- Project interpreter:
  `C:\Users\jorda\Downloads\Quantlab-main (1)\Quantlab-main\.venv\Scripts\python.exe`
- Project directory exists; `.venv` exists and was used for every project check.
- QuantLab working copy has no `.git` metadata. It was not initialized or
  otherwise modified.

## Installed dependencies

| Distribution | Version | Import name | Purpose |
|---|---:|---|---|
| pandas | 3.1.1 | `pandas` | Tabular data and analytics |
| NumPy | 2.4.6 | `numpy` | Numerical arrays and operations |
| SciPy | 1.17.1 | `scipy` | Scientific algorithms |
| scikit-learn | 1.9.1 | `sklearn` | Machine learning and preprocessing |
| Pandera | 0.35.0 | `pandera` | Data validation |
| Matplotlib | 3.11.2 | `matplotlib` | Plotting |
| statsmodels | 0.15.0 | `statsmodels` | Statistical and time-series models |
| ARCH | 8.0.0 | `arch` | Volatility/GARCH models |
| Alphalens Reloaded | 0.5.1 | `alphalens` | Factor performance analysis |
| skfolio | 1.12.5 | `skfolio` | Portfolio optimization |
| pip | 26.3 | — | Package installer |
| Pyright | 1.1.414 | `pyright` | Static type analysis |
| Ruff | 0.17.3 | `ruff` | Linting |
| mypy | 2.4.1 | `mypy` | Static type analysis |
| pytest | 9.2.0 | `pytest` | Tests |

The `arch`, `alphalens`, and `skfolio` imports succeeded. These packages were
not integrated into application functionality.

## Original findings and corrections

The earlier report documented a Pyright launcher problem and named three
modules as containing errors, but its command invocation was not a valid
project-root run. The code-4 failure is reproducible when explicit paths such
as `src/core/data_inspector.py` are passed while the shell is in the parent
directory: Pyright resolves them outside `Quantlab-main`, reports that the
files do not exist, and exits 4. Exit 4 was therefore a command/path usage
error, not evidence of type errors.

Running from the project directory with `--project .` analyzes the configured
project and produces type diagnostics (exit 1). Without an explicit
`--pythonpath`, Pyright also wrote the Windows “Python was not found” launcher
message to stderr. Supplying the selected `.venv` interpreter with
`--pythonpath` removes that launcher stderr. The final project check used:

```powershell
.\.venv\Scripts\python.exe -m pyright --project . --pythonpath .\.venv\Scripts\python.exe --outputjson
```

At the prior remediation stage, the project-wide check reported 71 remaining
errors after earlier fixes. The Phase 2 fresh run reproduced that exact
baseline: 74 files analyzed, 71 errors, 0 warnings, exit code 1. The errors
were in other source and test modules and are addressed in the Phase 2 section
below; the final project-wide check now reports zero errors.

## Changes made

- Added a shared pandas frequency helper that uses the
  `future.infer_freq_returns_offset=False` option only around `infer_freq` when
  the option exists, and normalizes either string or offset results to the
  existing `str | None` contract.
- Fixed the confirmed DataInspector and backtest-engine typing issues without
  suppressions or type-checker setting changes.
- Narrowed scalar range comparisons in the liquidity-score calculation.
- Preserved missing/invalid order-book depth as unavailable (`NaN`) rather
  than summing all-missing rows to zero; invalid infinite depth inputs are
  treated as missing. Liquidity scores are left unavailable when required
  inputs are missing or non-finite.
- Changed summary averages for spread and liquidity to return `None` when no
  finite observations exist. The CLI now prints an explicit reason for
  unavailable values; a valid numerical zero remains `0.0`.
- Added tests for regular/irregular timestamp behavior, the warning-free
  frequency path, OHLCV-only data, available order-book data, missing/invalid
  inputs, valid rows alongside invalid rows, and valid zero values.
- Added the optional `quant` dependency group and documented its installation.
  Core dependencies and the `dev` group were preserved.

## Phase 2 project-wide Pyright remediation

- Fresh Phase 2 baseline: 71 errors, 0 warnings across 74 analyzed files.
- Final configured project check: 0 errors, 0 warnings across 74 analyzed
  files; exit code 0. The `.venv` Python interpreter was explicitly selected.
- Root cause: pandas 3 type stubs represent some DataFrame column selections
  and aggregation results as unions of scalar, Series, and DataFrame types.
  QuantLab's existing runtime operations were valid, but the union types were
  not narrowed at their use sites. Other diagnostics were boolean reductions
  that retained pandas' Series-or-bool union, NumPy shape inference from that
  union, and CLI tests whose capture fixture had been annotated only as
  `object`.
- Source fixes use the existing `as_series` and `scalar_float` helpers,
  explicit scalar/boolean narrowing, and a NumPy boolean mask for plotting.
  Test assertions now narrow selected columns and boolean results; the CLI
  tests use pytest's `CaptureFixture[str]`. No broad `Any`, ignore comment,
  disabled rule, or type-checking-mode change was introduced.
- Phase 2 files modified:
  `src/research/factor_engine.py`, `src/research/research_report.py`,
  `src/time_series/regime_detection.py`, `src/time_series/trend_analysis.py`,
  `src/visualizations.py`, `tests/test_app_cli.py`, `tests/test_metrics.py`,
  and `tests/test_statistics.py`.
- Focused Pyright over all eight changed source/test files: 0 errors,
  0 warnings, 0 information diagnostics (exit 0).
- Focused regression tests for the changed modules: 236 passed, 2 skipped,
  0 failed (46.72 seconds).
- The inventory below is retained as historical context for the original
  71-error baseline; none of those diagnostics remain in the final check.

## Dependency integrity and reproducibility

- `pip check`: PASS — `No broken requirements found.` (exit 0).
- `arch 8.0.0`, `alphalens 0.5.1`, and `skfolio 1.12.5` import successfully.
- `requires-python` remains `>=3.10`; `requirements.txt` and core runtime
  dependencies are unchanged.
- `pyproject.toml` now declares:
  - `arch`
  - `skfolio`
  - `alphalens-reloaded; python_version >= '3.11'`
- The existing `dev` extra is unchanged. No package was installed during
  resolver validation.
- `pip install --dry-run --report ... ".[quant,dev]"` resolved successfully
  under the current Python 3.11 environment (exit 0). The resolver build emitted
  setuptools deprecation warnings for the existing TOML-table license field
  and license classifiers; these are metadata warnings, not dependency
  conflicts, and were not changed in this scope.
- The PEP 508 marker was evaluated with the packaging marker implementation:
  false for Python 3.10 and true for Python 3.11. The cross-version pip dry-run
  also exited 0, but pip evaluated the root project's marker using the running
  Python during that simulation. Therefore it is not evidence of a complete
  resolver run under a real Python 3.10 interpreter. Python 3.10 installation
  remains unverified in an actual 3.10 environment.

## Pandas warning investigation

The original full test run had 206 warnings. All were project-originated
`Pandas4Warning` messages from the two `pd.infer_freq` call sites in
`src/core/data_inspector.py` and `src/upload.py`. The warnings stated that a
future pandas release will return a `BaseOffset` rather than a string. No
third-party warning source was present in that test warning summary.

Both call sites now share the compatibility helper described above. The
frequency string contract is preserved and the option is not set globally.
The final full test run had no warnings.

## Spread and liquidity semantics

The sample CSV header is:

```text
timestamp,open,high,low,close,volume
```

The pipeline calculates an average spread only from a supplied `spread`
column. Liquidity score calculation requires a supplied spread and all 15
`bids_notional_*` and all 15 `asks_notional_*` depth columns. The OHLCV
enrichment path adds returns and rolling volatility only; it does not create
spread, bid/ask quotes, or order-book liquidity from OHLCV prices.

The sample therefore has no valid average spread or liquidity score. The CLI
now prints:

```text
avg_spread: unavailable (no measured 'spread' column was supplied; OHLCV prices are not used as a substitute)
avg_liquidity_score: unavailable (requires measured spread and all 15 bid/ask notional depth levels; missing spread, bid depth, ask depth)
```

The HTML report separately states that market microstructure analysis is
unavailable because the dataset contains no order-book or bid/ask data. Tests
verify that real order-book input yields finite scores, missing/non-finite
inputs remain unavailable, an invalid row does not invalidate a valid row,
and valid zero spread/score values remain zero.

## Static analysis

| Check | Result |
|---|---|
| Ruff `check .` | PASS — all checks passed (exit 0) |
| mypy `src/` | PASS — no issues in 50 source files (exit 0) |
| Focused Pyright on `data_inspector.py`, `metrics.py`, `backtest_engine.py` | PASS — 3 files, 0 errors, 0 warnings (exit 0) |
| Full Pyright `--project .` with explicit `.venv` interpreter | PASS — 74 files analyzed, 0 errors, 0 warnings (exit 0) |

Historical full Pyright diagnostic inventory from the Phase 2 baseline (all
severity `error`); these 71 diagnostics have since been resolved. Messages
are the diagnostic's primary message; repeated diagnostics on a line are
listed separately.

| File | Line | Severity | Rule | Message |
|---|---:|---|---|---|
| `src/research/factor_engine.py` | 231 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | NDArray[Incomplete] | Literal[True]` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `float` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `Number` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `int` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `Index` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `NAType` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `NaTType` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `Timestamp` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `Timedelta` |
| `src/research/research_report.py` | 722 | error | `reportAttributeAccessIssue` | Cannot access attribute `mean` for class `ExtensionArray` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `float` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `Number` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `int` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `Index` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `NAType` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `NaTType` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `Timestamp` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `Timedelta` |
| `src/research/research_report.py` | 723 | error | `reportAttributeAccessIssue` | Cannot access attribute `std` for class `ExtensionArray` |
| `src/research/research_report.py` | 724 | error | `reportCallIssue` | Object of type `Timedelta` is not callable |
| `src/research/research_report.py` | 724 | error | `reportCallIssue` | Object of type `Timestamp` is not callable |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `float` |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `Number` |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `int` |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `NAType` |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `NaTType` |
| `src/research/research_report.py` | 724 | error | `reportAttributeAccessIssue` | Cannot access attribute `min` for class `ExtensionArray` |
| `src/research/research_report.py` | 725 | error | `reportCallIssue` | Object of type `Timedelta` is not callable |
| `src/research/research_report.py` | 725 | error | `reportCallIssue` | Object of type `Timestamp` is not callable |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `float` |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `Number` |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `int` |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `NAType` |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `NaTType` |
| `src/research/research_report.py` | 725 | error | `reportAttributeAccessIssue` | Cannot access attribute `max` for class `ExtensionArray` |
| `src/time_series/regime_detection.py` | 389 | error | `reportArgumentType` | Argument of type `Series | Any` cannot be assigned to parameter `x` of type `ConvertibleToFloat` |
| `src/time_series/regime_detection.py` | 389 | error | `reportArgumentType` | Argument of type `Series | Any` cannot be assigned to parameter `x` of type `ConvertibleToFloat` |
| `src/time_series/trend_analysis.py` | 762 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `src/visualizations.py` | 459 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `src/visualizations.py` | 462 | error | `reportCallIssue` | No overloads for `__call__` match the provided arguments |
| `src/visualizations.py` | 462 | error | `reportArgumentType` | Argument of type `Unknown | Any | Series` cannot be assigned to parameter `shape` of type `_ShapeLike` |
| `tests/test_app_cli.py` | 123 | error | `reportAttributeAccessIssue` | Cannot access attribute `readouterr` for class `object` |
| `tests/test_app_cli.py` | 135 | error | `reportAttributeAccessIssue` | Cannot access attribute `readouterr` for class `object` |
| `tests/test_metrics.py` | 79 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 119 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 158 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 211 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 267 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 315 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 361 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 370 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 405 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | Unknown | Any` |
| `tests/test_metrics.py` | 406 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | Unknown | Any` |
| `tests/test_metrics.py` | 442 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 514 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 524 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 536 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 591 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 630 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool | Unknown` |
| `tests/test_metrics.py` | 792 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 792 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_metrics.py` | 798 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 798 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_metrics.py` | 804 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 804 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_metrics.py` | 817 | error | `reportArgumentType` | Argument of type `Series | Unknown | Self@DataFrame` cannot be assigned to parameter `left` of type `Series` |
| `tests/test_metrics.py` | 817 | error | `reportArgumentType` | Argument of type `Any | DataFrame | Series | Unknown` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_statistics.py` | 150 | error | `reportArgumentType` | Argument of type `DataFrame | Series` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_statistics.py` | 156 | error | `reportGeneralTypeIssues` | Invalid conditional operand of type `Series | bool` |
| `tests/test_statistics.py` | 443 | error | `reportArgumentType` | Argument of type `DataFrame | Series | Series* | NDFrame | Unknown | Any` cannot be assigned to parameter `right` of type `Series` |
| `tests/test_statistics.py` | 449 | error | `reportArgumentType` | Argument of type `DataFrame | Series | Series* | NDFrame | Unknown | Any` cannot be assigned to parameter `right` of type `Series` |

## Tests

Before controlled remediation: 586 passed, 12 skipped, 0 failed, with 206
project-originated pandas warnings; pytest reported 47.18 seconds.

Final command:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

Final result after Phase 2 changes: **591 passed, 12 skipped, 0 failed,
0 warnings** in 38.74 seconds.

## CLI smoke test

The existing `reports/sample_metrics.csv`, `reports/sample_report.html`, and
other report outputs were present before the test and were not overwritten.
The documented quick-start command was run with its supported `--output-dir`
option pointed at a fresh temporary directory:

```powershell
.\.venv\Scripts\python.exe run_quantlab.py --csv data/raw/sample_ohlcv.csv --dataset-name sample-phase2 --output-dir <temporary-directory>
```

- Exit code: 0.
- CSV load, validation, analysis, and report generation completed.
- Generated `sample-phase2_metrics.csv`, `sample-phase2_report.html`,
  `report.css`, and
  `plots/close_price.png`, `plots/rolling_volatility.png`, and
  `plots/volume.png`.
- Console output explicitly labels spread and liquidity as unavailable and
  gives their missing-input reasons.
- The HTML report states that market microstructure analysis is unavailable
  because the dataset has no order-book or bid/ask data.
- The metrics CSV has 300 rows, no infinite numeric values, one expected
  missing first return, and 19 expected rolling-volatility warm-up values for
  the 20-row window. It contains no spread or liquidity columns; the report
  communicates those unavailable metrics separately rather than presenting
  fabricated values.
- SHA-256 of `data/raw/sample_ohlcv.csv` was unchanged by the run.

## External repositories

These directories were present and their Git metadata still reports the
previously recorded commits and `main` branches. No external repository was
modified.

| Repository | Official URL | Commit | Branch | License |
|---|---|---|---|---|
| `arch` | https://github.com/bashtage/arch | `fd491b4fe374391af8b1b345766376dd00aa1701` | `main` | NCSA (`LICENSE.md`) |
| `alphalens-reloaded` | https://github.com/stefan-jansen/alphalens-reloaded | `60755d1cc7d9d36a4c70c8344cbdb168fe99df24` | `main` | Apache-2.0 (`LICENSE`) |
| `skfolio` | https://github.com/skfolio/skfolio | `0db206ed812622088cbd33af2e34a0f4762fa71e` | `main` | BSD-3-Clause (`LICENSE`) |

## Modified files

- `README.md`
- `pyproject.toml`
- `src/app.py`
- `src/core/data_inspector.py`
- `src/metrics.py`
- `src/pandas_utils.py`
- `src/research/backtest_engine.py`
- `src/upload.py`
- `tests/test_data_inspector.py`
- `tests/test_enrich_metrics.py`
- `src/research/factor_engine.py`
- `src/research/research_report.py`
- `src/time_series/regime_detection.py`
- `src/time_series/trend_analysis.py`
- `src/visualizations.py`
- `tests/test_app_cli.py`
- `tests/test_metrics.py`
- `tests/test_statistics.py`
- `docs/dependency_validation_report.md`

## Remaining limitations and decision

- No project-wide Pyright diagnostics remain. The original 71-error inventory
  above is historical only.
- Python 3.10 was not used for a real environment installation/resolution; the
  Alphalens marker evaluates correctly for Python 3.10, but the cross-target
  pip simulation is not an authoritative marker test.
- The checkout has no `.git` metadata. This known limitation was not repaired.
- No pre-installation test baseline exists for this exact checkout.
- The original 206-warning baseline was reconstructed from the current
  environment; this checkout did not have a pre-install dependency snapshot.

**Decision:** PASS WITH WARNINGS. The full configured Pyright check is clean,
and dependency integrity, tests, Ruff, mypy, focused checks, and the documented
CLI smoke test pass. QuantLab is ready for the next validation phase, subject
to the listed environment and historical-baseline limitations. Quantitative
library integration remains out of scope and was not started.

## Phase 3 — Quantitative correctness and edge-case audit

### Phase 3 status: PASS WITH WARNINGS

Three confirmed calculation defects were corrected with deterministic
regression tests. Validation passes, but this is not a blanket endorsement of
all quantitative results: backtest short accounting, factor failure handling,
and invalid-price behavior remain unresolved limitations described below.
No quantitative library was integrated and no dependency was installed.

### Audit scope and verified conventions

The requested `src/statistics.py` does not exist; the implementation is
`src/math_engine/statistics.py`.

| Area | Implementation/convention observed |
|---|---|
| Returns | `metrics.calculate_returns` computes simple return `P[t] / P[t-1] - 1`; `calculate_log_returns` computes `ln(P[t] / P[t-1])`. Both preserve row alignment and leave the first return unavailable. Log returns require positive prices. |
| Risk | `RiskEngine` compounds simple returns. Historical volatility uses sample standard deviation (`ddof=1`) times `sqrt(periods_per_year)`. Sortino uses the arithmetic mean excess return divided by RMS of only observations below the per-period minimum acceptable return. Calmar uses arithmetic mean excess return per observation divided by absolute maximum drawdown. |
| Historical tail risk | `ProbabilityEngine` uses the empirical lower `(1 - confidence_level)` return quantile for VaR, and averages returns at or below that quantile for CVaR. Thus losses are represented as negative returns. |
| Statistics | Rolling z-score and variance use trailing observation-count windows; EWMA uses pandas' `ewm` convention (default `adjust=False`); covariance/correlation use pandas methods. Entropy is histogram-based with equal-width bins. Scalar MAD is centered on the full-series mean. |
| Backtest | Moving-average signals or supplied signals are shifted one row and applied at the next row's close. At the Phase 3 audit, sizing used 99% of cash for notional; Phase 1A supersedes this with an entry-notional-plus-commission budget capped at 99% of equity. |
| Factors | Raw factors are normalized with z-scores using pandas sample standard deviation, then combined with normalized weights. |
| Regime/trend | These routines consume values in row order. Rolling windows are observation-count based; trend slopes use row positions. Volatility-regime ratios use the full-series standard deviation. |
| Reporting | `ResearchReportGenerator` formats supplied analysis/backtest results; it does not independently recompute those calculations. |

These are descriptions of current implementation conventions, not claims that
every convention is the only accepted financial definition. In particular,
annualized versus per-period Calmar returns and alternative Sortino downside
deviation denominators are convention choices and were not changed.

### Confirmed defects and corrections

1. **Maximum drawdown omitted initial capital as a peak.** The drawdown series
   used only cumulative wealth observed after the first return. A hand-checkable
   `[-10%, 0%]` sequence therefore returned `[0, 0]` and max drawdown `0`,
   instead of a 10% drawdown from starting wealth. The running peak now includes
   initial wealth of 1.0. A regression test verifies both the series and the
   maximum.
2. **Rolling MAD did not calculate each window's MAD.** The prior implementation
   subtracted each observation's own trailing mean and then applied a second
   rolling average, causing extra warm-up and incorrect centering. It now
   computes the mean absolute deviation from the mean within each rolling
   window. `[1, 2, 3, 4]` with window 3 now yields `[NaN, NaN, 2/3, 2/3]`.
3. **Cross-correlation mispaired lagged observations and used inconsistent
   normalization.** Pandas aligned shifted slices by their original index
   labels, and the numerator's population mean was divided by sample standard
   deviations. Correlating `[1, 2, 3, 4, 5]` with itself previously produced
   lag values `[0.25, 0.8, 0.25]`, rather than 1 at each lag. It now pairs
   overlapping values positionally and computes Pearson correlation with
   scaled centered vectors to avoid overflow/underflow from squaring very
   large/small magnitudes. Constant or insufficient pairs produce unavailable
   (NaN) correlations and an explanatory warning rather than fabricated zero
   correlation.

Regression tests were first run against the unfixed implementations and all
three failed with the reproduced incorrect values. The corrected versions,
constant-series behavior, and extreme scales are covered by tests.

### Findings left unresolved

- The following list records Phase 3 status. The backtest item was addressed
  later in Phase 1A below; the remaining items are still unresolved.
- **Backtest short accounting and costs (resolved in Phase 1A):** with constant price 10, initial cash
  10,000, a constant short signal, and no transaction costs, the backtest
  produced equity `-9,800` while final value returned to `10,000`. A separate
  flat-price long test with 1% commission recorded trade PnL `0` while the
  final return was negative from costs. Trade PnL currently excludes costs
  deducted from cash, and the short cash/liability model is not financially
  consistent. The chosen Phase 3 scope leaves this unchanged; a precise
  accounting convention is required before correction.
- **Factor calculation failures:** a factor that raises is logged, represented
  as all-NaN raw values and all-zero normalized values, and contributes zero to
  the composite; `FactorResult.notes` remains empty. This can look like a valid
  neutral score. It was not changed because whether failures should propagate,
  be excluded with a note, or invalidate the composite is a behavioral policy
  decision.
- **Invalid prices and non-finite returns:** a synthetic price path
  `[10, 0, 5, NaN, 10]` produced simple returns `[NaN, -1, inf, NaN, NaN]`
  and log returns `[NaN, -inf, inf, NaN, NaN]`. The risk/probability engines
  drop NaN values but do not explicitly remove or reject infinities. The valid
  input contract (raise versus mark unavailable) needs to be defined before
  changing this behavior.
- **Time-series assumptions:** duplicate/unsorted timestamps and irregular
  intervals are not normalized by these routines; row order is treated as
  chronological and rows as equally spaced. Regime normalization uses
  full-series statistics, so historical labels are retrospective and can
  depend on later observations. No additional change was made to these
  conventions.
- The statistical and regime/trend audit was source- and test-based, not an
  exhaustive independent proof of every algorithm or every parameter
  combination. Cross-correlation and rolling MAD received independent
  synthetic checks; other items in the table above remain convention- or
  input-dependent.

### Phase 3 validation

| Check | Result |
|---|---|
| Focused regression/neighbors (`test_risk_engine.py`, `test_statistics.py`, `test_time_series.py`) | PASS — 139 passed |
| Full pytest suite | PASS — 596 passed, 12 skipped, 0 failed, 0 warnings (56.91 seconds) |
| Ruff | PASS — all checks passed |
| mypy | PASS — no issues in 50 source files |
| Focused Pyright | PASS — 6 changed implementation/test files, 0 errors, 0 warnings |
| Full configured Pyright | PASS — 74 files analyzed, 0 errors, 0 warnings; `.venv` interpreter explicitly selected |
| CLI smoke test | PASS — exit 0; generated metrics CSV, HTML, CSS, and three plots under a temporary output directory |

The CLI metrics CSV contained 300 rows, one expected first-return NaN, 19
expected rolling-volatility warm-up NaNs, and no infinite numeric values. The
HTML report explicitly described unavailable market microstructure analysis.
No existing report or sample dataset was overwritten.

### Files modified in Phase 3

- `src/math_engine/risk_engine.py`
- `src/math_engine/statistics.py`
- `src/time_series/trend_analysis.py`
- `tests/test_risk_engine.py`
- `tests/test_statistics.py`
- `tests/test_time_series.py`
- `docs/dependency_validation_report.md`

**Phase 3 decision:** PASS WITH WARNINGS for the three corrected calculations
and the validation performed. QuantLab should not be treated as fully
quantitatively validated for short backtests, factor sets that can fail, or
datasets containing zero/negative/non-finite prices until those conventions
are explicitly decided and addressed. No further work beyond this phase was
started. This was the status at Phase 3; Phase 1A below resolves the backtest
accounting item only.

## Phase 1A — Backtest accounting correctness

### Policy approved and implemented

The approved model is a bounded long/short cash-and-collateral ledger:

- Long entries debit purchase notional and entry commission from cash.
- Short-sale proceeds are held as restricted collateral. Equity includes
  those proceeds and subtracts the marked short liability.
- New position notional plus its entry commission is capped at 99% of current
  equity, leaving a cash buffer.
- Commission is charged on each executed fill's notional. Trade `pnl` is net
  of entry and exit commissions; `gross_pnl` and both fee amounts are also
  recorded. Slippage is reflected in side-specific adverse fill prices.
- A remaining position is liquidated on the final bar, and the last equity
  value includes those closing execution costs.
- Borrow availability, borrow fees, margin calls, and financing are not
  modeled. Supplied signal values must be finite and one of -1, 0, or 1.
  Non-positive and non-finite prices are rejected; missing price rows retain
  the existing drop-before-analysis behavior.

Accounting definitions used by the engine:

- Long equity is available cash plus long units marked at the observed close.
- Short equity is available cash plus restricted short proceeds minus the
  short liability (`absolute units × observed close`).
- Gross trade PnL is signed quantity times exit-fill minus entry-fill; fill
  prices already include adverse slippage.
- Realized `Trade.pnl` is gross trade PnL less entry and exit commissions.
  While a trade is open, equity includes its mark-to-market change and the
  already-paid entry commission; exit commission is charged on closure.
- Final portfolio return is `(final liquidated equity - initial cash) /
  initial cash`.

### Reproduced defects and corrected results

Before the change, with \$10,000 starting cash, 990 units (99% notional at
\$10), and no costs:

| Case | Defensible ledger result | Previous implementation |
|---|---:|---:|
| Flat short, \$10 entry and cover | Cash/collateral \$19,900 less \$9,900 short liability; equity and final value \$10,000; 0% return | Marked equity fell to -\$9,800 while final value returned to \$10,000 |
| Short, \$10 to \$12 | \$8,020 final equity; -\$1,980 trade PnL; -19.8% return | Marked equity fell to -\$11,780, but final value incorrectly became \$11,980 (+19.8%) |
| Short, \$10 to \$8 | \$11,980 final equity; +\$1,980 trade PnL; +19.8% return | Final value incorrectly became \$8,020 (-19.8%) |

For a flat long with a 1% commission and a 990-unit position, charging 1% on
each \$9,900 fill would produce \$99 entry and exit commissions, -\$198 net
trade PnL, \$9,802 final equity, and -1.98% return. The previous code charged
only \$0.10 on entry (using signal magnitude instead of executed notional),
charged \$99 on exit, recorded \$0 trade PnL, and ended at \$9,900.90.

Under the approved fee-inclusive 99% entry budget, a flat 1%-commission trade
is instead sized at approximately 980.198 units: both commissions are
approximately \$98.02, net trade PnL is approximately -\$196.04, and final
equity is approximately \$9,803.96. This differs from the fixed-990-unit
comparison above because the approved policy reserves the entry commission
inside the 99% budget.

Detailed expected cash and equity movements under the approved convention
(no slippage unless stated; initial capital \$10,000):

| Case | Entry and position | Entry cash/collateral and mark | Exit movement | Net PnL and portfolio return |
|---|---|---|---|---|
| Flat short | Sell short 990 units at \$10; proceeds \$9,900 restricted | Available cash \$10,000, restricted proceeds \$9,900, liability \$9,900; equity \$10,000 | Cover for \$9,900; release restricted proceeds; final cash \$10,000 | \$0; 0% |
| Losing short | Sell short 990 at \$10; cover at \$12 | Cash plus restricted proceeds \$19,900; marked liability \$11,880; equity \$8,020 | Pay \$11,880 to cover; final equity \$8,020 | -\$1,980; -19.8% |
| Profitable short | Sell short 990 at \$10; cover at \$8 | Cash plus restricted proceeds \$19,900; marked liability \$7,920; equity \$11,980 | Pay \$7,920 to cover; final equity \$11,980 | +\$1,980; +19.8% |
| Flat long with 1% fee | Buy 980.198 at \$10 under the fee-inclusive budget | Notional \$9,801.98 plus \$98.02 entry fee; cash \$100; equity \$9,901.98 | Sell for \$9,801.98, pay \$98.02 exit fee; final equity \$9,803.96 | -\$196.04; -1.9604% |

### Changes made

- Replaced the inconsistent short cash flow with restricted short-sale
  proceeds and an explicitly marked short liability.
- Centralized closing accounting for signal exits, reversals, and final-bar
  liquidation. Side-specific slippage now worsens each fill.
- Added finite/positive price and accounting checks, constructor validation,
  and explicit validation that supplied signals are -1, 0, or 1.
- Made the final equity-curve value reconcile with final cash after final-bar
  commissions and slippage.
- Added gross PnL and entry/exit commission fields to `Trade`; its existing
  `pnl` field now means net trade PnL. The HTML report displays gross PnL,
  both commissions, net PnL, total commission, and the short-model
  limitations.

### Phase 1A validation

| Check | Result |
|---|---|
| Focused accounting/report tests — `.\.venv\Scripts\python.exe -m pytest tests\test_backtest_engine.py tests\test_research_report.py -q` | PASS — 48 passed (7.11 seconds), exit 0 |
| Full pytest — `.\.venv\Scripts\python.exe -m pytest tests\ -q` | PASS — 625 passed, 12 skipped, 0 failed (45.86 seconds), exit 0 |
| Ruff — `.\.venv\Scripts\python.exe -m ruff check .` | PASS — all checks passed, exit 0 |
| mypy — `.\.venv\Scripts\python.exe -m mypy src/` | PASS — no issues in 50 source files, exit 0 |
| Full configured Pyright — `.\.venv\Scripts\python.exe -m pyright --project . --pythonpath .\.venv\Scripts\python.exe` | PASS — 0 errors, 0 warnings, 0 informations; explicit `.venv` interpreter, exit 0 |
| README quick-start CLI — `.\.venv\Scripts\python.exe run_quantlab.py --csv data/raw/sample_ohlcv.csv --dataset-name phase1a --output-dir <temporary-directory>` | PASS — exit 0; metrics CSV, HTML, CSS, and three plots generated. Quick-start mode intentionally omits the optional backtest. |
| Documented full-mode CLI — same sample command with `--full-mode` and a temporary output directory | PASS — exit 0; backtest report contains accounting assumptions and fee breakdown, with no NaN/Inf tokens in the backtest section. |

The original two backtest tests passed before remediation but did not check
independently calculated cash, liability, fees, or return values. Phase 1A
added regression coverage for long/short gains and losses, flat trades with
fees, adverse slippage by fill side, reversals, signal and final-bar closure,
zero signals, invalid prices/signals, invalid accounting parameters, and
trade-to-equity reconciliation. No dependencies were added or changed.

Phase 1A files modified:

- `src/research/backtest_engine.py`
- `src/research/research_report.py`
- `tests/test_backtest_engine.py`
- `tests/test_research_report.py`
- `docs/dependency_validation_report.md`

### Remaining limitations

The selected model is a deterministic research ledger, not a broker or
execution simulator. Short inventory availability, borrow fees, financing,
margin requirements, and forced liquidation are absent. An account can
therefore show a negative equity deficit after sufficiently large short
losses; no margin-call behavior is implied. Missing price rows continue to be
dropped as before. Broader invalid-price behavior in return, risk, and other
analysis engines was not changed in Phase 1A.