# QuantLab Step-by-Step Plan: Evidence Rules, Predictive Validation, Risk, Interpretation

## Status

- Priority 1: done
- Priority 2: done
- Priority 3: done
- Priority 4: done
- Final check: 190 focused tests pass; Ruff clean on new and report modules;
  demo regenerated with `demo_predictive.json` and the new report sections.

## Goal

Close the four gaps found in the demo report without breaking existing contracts.
Each priority has one job, tests, and a check. Complete them in order.

## Priority 1: Test-specific evidence rules

- Add a `rule` field to `Finding` with two machine values:
  - `two_condition` (mean, serial correlation): supported when q < 0.05 and
    the 95% interval excludes zero; weak when one holds; not supported otherwise.
  - `q_only` (normality / Jarque-Bera): supported when q < 0.05; not supported
    otherwise; unclear when too few observations.
- Update the CLI verdict legend, report table (Rule column), legend, executive
  summary, and method section.
- Acceptance: evidence tests, CLI evidence test, and report render test pass.

## Priority 2: Predictive validation

- Add `src/research/predictive_validation.py`:
  - Walk-forward rolling-mean return forecast with a fixed training window.
  - Every scored point is out of sample.
  - Forecast error: MAE, RMSE, bias.
  - Benchmarks: random walk (zero forecast) and expanding mean.
  - Rolling directional accuracy and rolling information coefficient.
  - Signal stability: sign persistence, first-half vs second-half breakdown.
  - Gross long/flat rule on the forecast sign vs buy and hold over the same
    out-of-sample period, with a costs-not-included warning.
- Wire into `run_research_pipeline`, report section "Predictive Validation",
  console output, `export_outputs` (`<dataset>_predictive.json`), and demo.
- Acceptance: new predictive validation tests, CLI export test, report tests.

## Priority 3: Risk analytics

- Extend `RiskEngine` / `RiskResult` with downside deviation, expected
  shortfall alias, maximum/average/longest recovery time, and rolling drawdown.
  Keep existing `summary()` and `to_dict()` key sets unchanged; also store new
  values in `metadata`.
- Add `src/research/risk_analytics.py`:
  - Historical stress scenarios: worst observed period, worst 5- and 20-period
    window, 2-sigma and 3-sigma down periods.
  - Monte Carlo portfolio simulation (20-period horizon, seeded).
  - Return correlation and covariance matrices when two or more return series
    exist.
- Wire into the Risk Analysis report section with explicit notes on units and
  limits.
- Acceptance: risk engine tests, risk analytics tests, report tests.

## Priority 4: Research Interpretation

- Add a "Research Interpretation" report section that turns each finding into:
  financial meaning, strength of evidence, persistence in the walk-forward
  sub-periods, out-of-sample survival, potential trading significance, and the
  extra evidence needed.
- Keep the caveat that significance does not prove profitability.
- Acceptance: report tests check the section, wording, and caveat.

## Final check

- Run focused tests for all touched modules and Ruff on changed files.
- Regenerate the demo and confirm the new sections and JSON export exist.
