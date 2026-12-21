# Statistical Evidence Engine Design

## Intent

Turn `StatisticalEngine` from a table calculator into an evidence layer. Each
result should say what the data supports, how uncertain it is, and whether it
survives correction for multiple checks.

## Scope

- Keep `StatisticalEngine.run()` and `run_from_plan()` compatible.
- Add structured `Finding` objects with estimate, interval, test, p-value,
  adjusted q-value, sample size, verdict, and plain-language meaning.
- Use block bootstrap intervals for dependent series.
- Use returns for price-like columns in evidence findings.
- Add an overfitting module: Probabilistic Sharpe Ratio, Deflated Sharpe
  Ratio, Probability of Backtest Overfitting, White's Reality Check, and
  Hansen's Superior Predictive Ability test.
- Show evidence findings in the research report.
- Expose findings through the SDK statistics result.

## Non-goals

- No new dependencies. The project already uses NumPy, pandas, and SciPy.
- No GUI, database, or cloud service.
- No full stationarity or forecasting engine in this pass.

## Approaches considered

1. Extend every raw result in place with extra dict keys. This breaks the
   existing exact-key serialization contract.
2. Add a separate evidence module and attach findings to
   `StatisticalResult`. This keeps the old serialized shape and gives the
   report one clear object to render. Chosen.
3. Add the overfitting tests directly to the engine. This mixes one-series
   summary work with multi-strategy validation. A separate module is clearer.

## Key decisions

- `StatisticalResult.to_dict()` keeps its existing keys. `findings` is
  available as an attribute and through `findings_to_dict()`.
- Findings run under the `Statistics` plan engine as the `evidence` analysis.
- The default bootstrap count is 400 with seed 42 so results are repeatable.
- Price-like columns use simple returns for evidence findings. The basis is
  recorded on each finding.
- FDR correction uses Benjamini-Hochberg within each test family.
- Verdict rules depend on the test. Mean and serial-correlation findings use
  `two_condition`: `supported` when q < 0.05 and the 95% interval excludes
  zero, `weak` when one condition holds, and `not_supported` otherwise.
  Normality (Jarque-Bera) findings have no interval and use `q_only`:
  `supported` when q < 0.05, `not_supported` otherwise.
