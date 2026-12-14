# QuantLab Product Refinement and Implementation Roadmap

**Prepared:** 2026-11-05  
**Status:** Planning only; no implementation is authorized or included here.  
**Scope:** Product definition, reliability gates, and a prioritized roadmap for
the existing QuantLab checkout.

## 1. Executive recommendation

Adopt **local-first research readiness and evidence-aware analysis** as the
working product direction, subject to user validation. QuantLab should help a
Python-capable user understand a financial CSV, see which analyses its data
can support, run a small transparent baseline, and understand the assumptions
and limitations before interpreting results.

Do not position QuantLab as an alpha-finding system, an investment
recommendation engine, or an execution-grade backtester. The strongest
existing foundation is not the number of metrics; it is the pipeline that
inspects, classifies, capability-gates, plans, and reports on user-provided
data. The largest product risk is that some existing outputs can look
authoritative when known quantitative conventions or failure states are not
resolved.

Recommended order:

1. **Trust and correctness:** decide and test accounting, factor-failure, and
   invalid-data behavior. Gate or clearly mark affected outputs until the
   decisions are implemented.
2. **Research-readiness workflow:** make analysis suitability, data issues,
   run assumptions, and calculation status visible and reproducible in the
   existing CLI/report experience.
3. **Specialize only after evidence:** interview target users and observe
   their workflow before selecting a deeper quantitative specialty or
   considering integrations.

The latest recorded validation result is **historical evidence, not a fresh
run in this planning phase**: the
[validation report](./dependency_validation_report.md) records 596 passed,
12 skipped, zero warnings, Ruff/mypy/Pyright pass, and a successful CLI smoke
test. No code or behavior was changed for this plan, so a full test run was
not repeated. The repository has no `.git` metadata, so a Git diff/status check
is unavailable; the roadmap file did not exist before this task.

## 2. Target users and problem definition

### Product problem hypothesis

**Hypothesis:** independent researchers and advanced students who already have
local financial CSV data can spend avoidable time discovering the file’s
structure, finding out which analyses are actually supported, and reconciling
assumptions across one-off notebooks and scripts. QuantLab may reduce this
setup friction by producing a local first-pass assessment and an explicit
record of what was and was not calculated.

This hypothesis is consistent with the project’s existing CSV workflow and
individual practitioner questions about signal timing and multi-asset
rebalancing. It is **not** validated evidence that a sufficiently large
segment wants another tool, that QuantLab is better than a notebook, or that
users would pay for it. Interviews and observed tasks are required before
expanding scope.

### Audience evaluation

“Verified” below means that a source or repository behavior was directly
observed. It does not imply representative user research.

| Potential user | Recurring workflow and likely friction | Current alternatives | Where QuantLab could help / what it cannot claim | Evidence and confidence |
|---|---|---|---|---|
| **Independent quantitative researcher** | Bring together local market data, check schema/time order, calculate returns and risk, and decide whether to test a hypothesis. Likely pain: silent assumptions, one-off cleanup, and over-interpreting exploratory results. | pandas notebooks, spreadsheets, VectorBT, Backtrader, QuantConnect, specialist libraries. | Strong fit for local ingestion, inspection, capability explanations, and a reproducible first report. It does not currently establish point-in-time universes, execution realism, or strategy-selection-bias controls. Adoption priority is **medium-high hypothesis**; willingness to switch from notebooks is unknown. | Existing CLI workflow is verified. Individual VectorBT issue #722 asks about next-bar fill timing and repeated entry signals; this is a concrete example, not a frequency estimate. **Medium evidence for friction; low for segment demand.** |
| **Finance/economics student** | Explore a dataset, calculate descriptive/risk/time-series statistics, explain assumptions, and produce reproducible coursework or a project artifact. Likely pain: knowing which tests apply and explaining missing/invalid inputs. | Notebooks, R/Python packages, course-specific materials, spreadsheets. | A concise data-readiness report could scaffold sound exploratory practice. The current broad toolkit may overwhelm without a focused path, and report outputs still need stronger assumptions/provenance. User importance is **plausible, unverified**. | The README supports local demos and quick exploration; no student interviews or classroom evaluation were conducted. **Low-to-medium.** |
| **Junior quantitative analyst** | Validate vendor/desk extracts, align prices/benchmarks, test data quality, calculate risk, and communicate results. Likely pain: inconsistent schemas, observation alignment, missingness, and reviewable methodology. | Team Python pipelines, pandas, internal data QA, QuantConnect or commercial platforms. | QuantLab can support an initial schema/quality summary, but its heuristic classification and limited semantic validation do not replace controlled production QA. Likely usefulness is **conditional on strict data contracts and provenance**. | Project has inspection/classification and capability checks; no analyst interviews or production-data evaluation. **Low.** |
| **Quant research/development candidate building a portfolio** | Build a compelling demonstration that combines Python engineering, quantitative reasoning, tests, and clear communication. Likely pain: proving work is more than a chart or a backtest with hidden assumptions. | Personal notebooks, public backtest frameworks, open-source contributions, research writeups. | A reproducible case study that catches a known accounting failure can demonstrate engineering judgment better than feature count. Recruiter appeal is secondary and cannot substitute for a user problem. | The requested project context states recruiter appeal is a goal. No current job-level postings were verified in the prior research. **Portfolio value is a design hypothesis, not verified hiring criteria.** |
| **Small investment research team** | Review incoming datasets, compare analyses, maintain consistent assumptions, and hand off results. Likely pain: reproducibility, collaboration, and consistent metadata. | Shared notebooks, internal data platforms, source control, paid research systems. | Local deterministic manifests and standardized reports may help, but multi-user controls, access policy, collaboration, and production-grade ingestion are not implemented and would expand scope. Fit is **low until team interviews establish a specific workflow**. | No direct team/user evidence. **Low.** |

### Important distinction: user value versus recruiter value

Recruiters are not the assumed customer. A portfolio artifact should
demonstrate rigor only insofar as it makes the product more trustworthy and
useful. The previous product-strategy research could not verify current,
role-specific employer postings. Therefore this plan maps engineering
competencies to demonstrable work but **does not claim those competencies are
current employer requirements**.

## 3. Product positioning and boundaries

### Proposed position

> **QuantLab is a local research-readiness workbench for financial CSVs. It
> helps users inspect what their data contains, understand which baseline
> analyses are supported, and see the assumptions and limitations alongside
> the results.**

### Differentiating promise

**Show the evidence before the conclusion.** For each output, distinguish:

- observed input versus derived quantity;
- computed versus skipped, unavailable, or failed analysis;
- missing, invalid, and valid zero-valued data;
- assumptions about ordering, frequency, costs, and alignment;
- exploratory descriptive output versus evidence supporting a predictive
  hypothesis.

This is a product hypothesis anchored in current architecture. The market
distinction is not proven. It must be tested against a user’s existing
notebook workflow and competing tools.

### Non-goals

Keep QuantLab:

- standalone, Python-based, dataset-agnostic, local-first, and
  CLI/report-oriented;
- independent of MoreFuture;
- free of Streamlit, AI, cloud services, runtime APIs/MCPs, and unrelated
  dependencies;
- focused on explaining what the submitted data supports, not generating
  investment advice or promising profitable strategies.

Do not integrate `arch`, Alphalens Reloaded, or skfolio without explicit
approval and a demonstrated user need. Their presence as optional dependencies
does not make their capabilities QuantLab features.

## 4. Current architecture and capability assessment

The documented workflow is CSV ingestion → validation/inspection →
classification → capability assessment and analysis planning → mathematical
and research analysis → metrics, plots, and HTML report. The README documents
the CLI quick start and output files. The current code and tests were sampled
for this plan; the historical full validation results are in the validation
report. “Implemented” does not mean all input regimes or quantitative
conventions have been independently validated.

| Area | Existing functionality | Reliability status | Missing capability / quantitative boundary | Recommended action |
|---|---|---|---|---|
| CSV ingestion and ordering | [app.py](../src/app.py) loads CSV and parses commonly named datetime columns; recognized timestamps can be stably sorted. [upload.py](../src/upload.py) applies structural validation and column aliases. | Implemented and exercised by CLI/upload tests; the recorded smoke test used the sample OHLCV file. | CSV parsing and structural checks do not prove semantic validity (for example OHLC relationships, correct units, source/as-of time, or duplicate-timestamp policy). Arbitrary time columns may not be recognized. | Retain. Add narrowly defined semantic/time checks only with clear contracts and test fixtures. |
| Dataset inspection | [data_inspector.py](../src/core/data_inspector.py) reports numeric/categorical/datetime columns, null counts, duplicate rows, inferred frequency, summary stats, memory, and some possible identifier/timeframe hints. | Implemented; focused unit tests and historical clean test suite. Frequency inference is handled with a compatibility helper. | Inferred frequency is descriptive, not a proof of equally spaced economic observations. Generic outlier, stale-data, duplicate-timestamp, and logical OHLC diagnostics are not established as comprehensive. | Reuse as the first stage of a data-readiness result. Do not turn heuristics into a “valid data” stamp. |
| Classification | [dataset_classifier.py](../src/core/dataset_classifier.py) uses column names/dtypes and weighted indicators to assign a type/confidence. | Implemented and tested for selected patterns; generalization to arbitrary schemas is not established. | Confidence is heuristic. Alias normalization may collapse distinct concepts; a recognized label does not guarantee required values or semantics. | Show matched evidence and keep “classification confidence” separate from analysis validity. Add confusion/ambiguous-schema fixtures only when user samples are available. |
| Capability detection | [capability_detection.py](../src/core/capability_detection.py) gates named analyses based on observed column requirements and numeric/datetime availability. | Implemented and exercised with planner tests; a useful product foundation. | A required column’s presence does not prove its contents are finite, correctly aligned, or semantically suitable. Some requirements are broad (e.g. numeric/datetime), and score thresholds are heuristic. | Retain and improve the result model to distinguish schema presence from value-level readiness. |
| Analysis planning | [analysis_planner.py](../src/core/analysis_planner.py) combines inspection, classification, and capability results to choose engines and preprocessing notices. | Implemented; selected tests cover plan generation and unsupported engines. | The plan is recommendation/selection metadata, not necessarily an executed engine ledger. The runtime can still have individual engine errors. | Make planned, executed, skipped, and failed statuses explicit in reports; test the complete plan-to-output path. |
| Descriptive/statistical analysis | [statistics.py](../src/math_engine/statistics.py) contains reusable rolling and scalar functions; [statistical_engine.py](../src/math_engine/statistical_engine.py) assembles summaries, rolling values, shape metrics, correlations, and covariances. | Broadly implemented; some corrections (MAD and cross-correlation) have hand-checkable regression tests. Not exhaustively audited. | Windows are observation-count based; missingness, non-finite values, small samples, serial dependence, and estimator conventions need per-method explanation. | Preserve tested methods; prioritize finite-input policy, named conventions, and interpretable status/notes over adding more metrics. |
| Risk analysis | [risk_engine.py](../src/math_engine/risk_engine.py) calculates drawdown, Sortino, Calmar, beta, historical volatility, and tracking error. Maximum drawdown was corrected to include starting wealth. | Tested; historical full suite passes. | NaN is dropped but infinity is not explicitly rejected. Benchmark inputs are inner-joined on index labels; mismatched timestamp/count and duplicate-index behavior need explicit reporting. Sortino/Calmar conventions and annualization assumptions matter. | Add input validation and explicit sample/alignment metadata; do not silently drop non-finite returns. Keep formulas and conventions visible. |
| Probability/simulation | [probability_engine.py](../src/math_engine/probability_engine.py) computes empirical VaR/CVaR, KDE, bootstrap means, and mean confidence intervals. | Implemented and unit-tested on synthetic inputs. | Infinite returns can propagate. `Series.sample` uses ambient randomness; no seed/generator is exposed or recorded. The ordinary resampling bootstrap assumes exchangeable observations and is not, by itself, a time-series dependence correction. | Add deterministic RNG configuration and document the IID bootstrap assumption, or label results exploratory. Do not claim serial-dependence robustness without a separately validated method. |
| Time-series analysis | [time_series_engine.py](../src/time_series/time_series_engine.py) discovers trend, stationarity, forecast, and regime modules and applies minimum-length gating. | Implemented and tested for selected outputs and skip conditions. | Routines consume row order and treat rows as equally spaced; duplicates/irregular timestamps can alter meaning. Regime normalization using full-series statistics is retrospective. Some engine/module errors are recorded in an `errors` collection but must be surfaced in the final report. | Gate or label unsupported temporal assumptions. Clearly label full-sample/retrospective outputs; do not imply walk-forward validity. |
| Backtesting | [backtest_engine.py](../src/research/backtest_engine.py) implements a simple moving-average crossover with a supplied-signal option, one-row signal shift, commission, slippage, long/short, trade records, and equity series. | **Unreliable for performance claims.** [test_backtest_engine.py](../tests/test_backtest_engine.py) has two broad smoke-style tests, not accounting invariants. | The Phase 3 audit reproduced negative short equity with unchanged final value; trade PnL excludes transaction costs. Current fill, collateral, and liability semantics are not an execution model. | Treat short results as blocked until conventions and ledger reconcile. Improve tests before extending strategies or optimizing parameters. |
| Factor analysis | [factor_engine.py](../src/research/factor_engine.py) registers callables/classes, z-score normalizes, weights, and combines them. | **Failure semantics unsafe for research conclusions.** [test_factor_engine.py](../tests/test_factor_engine.py) confirms a failure does not crash, but does not assert that the composite is invalid or disclosed. | A thrown factor becomes all-NaN raw values and all-zero normalized values, contributes as if neutral, and currently adds no failure note. Factor index/shape alignment and missing-value handling also need contracts. | Add explicit per-factor status; default to invalidating a composite when a factor fails unless a user explicitly chooses and reports exclusion behavior. |
| Research reporting and exports | [research_report.py](../src/research/research_report.py) renders supplied results to HTML; [app.py](../src/app.py) exports CSV, plots, and HTML/CSS. | Implemented and smoke-tested; sample report disclosed unavailable spread/liquidity. | Report formatting does not independently verify calculations. Engine errors and assumptions may not all be surfaced. Export catches broad exceptions; an HTML failure can be replaced by a minimal fallback while the command still returns an apparently successful artifact list. | Preserve the report path, but represent partial/failure states explicitly; do not count a fallback as a successful research report. |
| Reproducibility/metadata | CLI accepts dataset name, output directory, and full-mode switch; report includes selected dataset metadata. | Basic CLI configuration works. | No persistent run manifest was established for source identity/hash, code/dependency versions, parameters, RNG seed, and engine status. No reproducibility contract across repeated stochastic runs. | Add a small local manifest only after correctness inputs and status model are defined; no service or new dependency is needed. |

## 5. Quantitative correctness gates

The latest documented quantitative audit is in
[dependency_validation_report.md](./dependency_validation_report.md). It
corrected maximum drawdown, rolling MAD, and cross-correlation; it did **not**
establish correctness of every algorithm. The items below are known blockers
for stronger performance claims.

### 5.1 Backtest accounting, shorts, and costs

**Observed behavior:** the Phase 3 report records a constant-price short
example with initial cash \$10,000 and no costs whose equity curve became
negative while final value returned to \$10,000. It also records a long
round-trip with commission where trade PnL is zero despite negative portfolio
return. The current backtest is a simplified signal simulator, not a broker or
market-execution model.

**Quantitative consequence:** equity and final return can disagree with the
path and trade ledger. A strategy ranking, drawdown, or trade statistic
calculated from inconsistent records is not a reliable research result.
Slippage direction also needs to follow order side: buy-to-open/cover and
sell-to-open/close have different adverse-price directions. Entry/exit fees
must be consistently included once, not omitted or double-counted.

**Convention alternatives:**

1. **Long-only, unlevered cash model:** preserve cash and marked long
   positions; reject or disable short positions until a short model is defined.
   This is the smallest defensible scope but narrows the existing
   `allow_short` behavior.
2. **Explicit short ledger:** track free cash, segregated short proceeds or
   collateral, and marked short liability; model cover and adverse fills,
   commissions, and an explicitly stated borrow-fee/availability assumption.
   More complete, but introduces margin/borrow policy decisions.
3. **Keep the current shortcut:** least effort but not defensible for
   performance outputs; not recommended.

**Recommendation:** if shorting is retained, choose alternative 2 with a
clearly bounded unlevered/cash-collateral convention, explicit fill-side
rules, no claim of borrow availability, and documented zero/unspecified borrow
costs. If that model is too large for the first release, gate shorting and use
alternative 1 rather than approximate short accounting. Preserve compatibility
only where it does not imply a valid unsupported result; any API behavior
change needs approval.

**Required tests:** hand-computable flat, rising, and falling price paths;
long entry/exit; short entry/cover; sign reversal; no trade; end-of-sample open
position; entry and exit commissions; adverse slippage by side; signal
availability at bar *t* with execution at the declared next observation;
missing/invalid price rows. Assert at every bar that equity equals the
declared cash/collateral plus marked holdings less liabilities, and that
initial equity + realized/unrealized PnL - costs reconciles to final equity.
Assert that completed-trade PnL and aggregate ledger PnL reconcile.

### 5.2 Factor failures and composite scores

**Observed behavior:** a factor exception is caught; the factor is represented
by NaN raw values and zero normalized values, and the composite still sums
other factor scores. The current failure test asserts that a raw-value key
exists, not that the failure invalidates or is clearly reported.

**Quantitative consequence:** downstream consumers can interpret a failed
factor as a valid neutral factor. If failed factors are omitted or weights are
renormalized, composite comparability also changes and must be disclosed.

**Convention alternatives:**

1. **Fail the composite if any selected factor fails.**
2. Exclude failed factors, renormalize successful weights, and report the
   failed factor, changed weights, and status.
3. Keep zero-fill behavior, which is not recommended.

**Recommendation:** default to alternative 1 for the composite, while
retaining individual successful factor outputs and a precise failure record.
Only add alternative 2 later as an explicit user-selected policy with
prominent status and weight disclosure. This avoids silently making a
different composite when the selected research design did not change.

**Required tests:** a failing factor alongside a working factor, all factors
failing, a valid constant factor (must not be confused with exception),
empty input, NaN-only output, duplicate names, wrong-length output,
misaligned index, non-finite factor output, and exact successful-weight
normalization. A failure must never be shown as a numeric neutral score.

### 5.3 Invalid prices, non-finite returns, and observation alignment

**Observed behavior:** the Phase 3 audit demonstrated that prices
`[10, 0, 5, NaN, 10]` can yield non-finite simple/log returns. Risk and
probability engines drop NaN values but do not explicitly reject infinity.
Time-series calculations operate in row order and do not normalize duplicate
or irregular timestamps. Benchmark calculations align on index labels, but
the amount and nature of matched observations are not fully surfaced.

**Quantitative consequence:** infinite observations can dominate or poison
tail/risk estimates; a zero denominator makes percentage return undefined;
log returns require positive prices. A negative commodity/futures price may
be a legitimate observed price even though percentage returns across zero
may be economically uninterpretable. Blindly rejecting all negative prices
would therefore also be wrong for a dataset-agnostic tool. Positional
benchmark matching can compare different dates; silently dropping
non-finite/duplicate observations can bias results.

**Policy alternatives and recommendation:**

- **At ingestion:** preserve source data and report data-quality findings;
  do not silently coerce invalid values to zero or delete rows.
- **For each calculation:** declare its domain. For ratio returns, a zero
  denominator invalidates that return; for log returns, non-positive input
  prices are outside the mathematical domain. Do not infer a universal
  instrument rule from the filename/schema. Mark affected observations and
  calculations invalid/unavailable with counts and affected range, or fail
  that calculation with a clear error; do not pass infinity into risk or
  probability metrics.
- **Time axis:** sort only when a recognized time key can be parsed. Detect
  duplicate timestamps and irregular gaps. Do not claim equal-spacing
  methods are valid across irregular intervals; gate the relevant analyses or
  label their observation-count convention. Do not silently drop duplicate
  timestamps.
- **Alignment:** join return and benchmark series by a declared timestamp or
  index key; report matched, unmatched, duplicate, and excluded counts.

This is a recommended policy framework, not a finalized handling choice for
every metric. The first implementation should establish calculation-specific
contracts and reject or mark affected outputs, not silently choose a market
data convention.

**Required tests:** zero and negative prices (simple and log returns handled
according to the metric domain), NaN and ±infinity, duplicate and unsorted
timestamps, irregular gaps, mixed frequency, timezone-aware values, missing
timestamps, benchmark data with shifted/missing dates, duplicate indexes,
constant returns, and valid zero-return observations. Verify valid zero is
preserved while missing/invalid is not encoded as zero.

### 5.4 Probability bootstrap reproducibility

**Observed behavior:** `ProbabilityEngine` draws bootstrap means through
`Series.sample(replace=True)` and has no explicit random generator/seed
parameter or recorded seed. It performs IID resampling even when the input
may be serially dependent.

**Consequence:** repeated CI values may differ, and a single observation-level
bootstrap does not preserve time-series dependence.

**Recommendation:** expose a deterministic random-state/generator contract
and record it in run metadata. Describe current intervals as an IID bootstrap
of the mean. Do not claim serial-dependence-adjusted inference without a
separately justified and validated method. Acceptance tests should show same
seed → identical result, different seed → potentially different resamples,
and report metadata records the setting.

## 6. Strongest end-to-end workflow

| Workflow step | Existing state | Improvement needed |
|---|---|---|
| Import local CSV | CLI and upload paths exist; sample quick start works in the recorded smoke test. | Preserve local-only behavior; display input identity and parsing findings. |
| Inspect data | Column types, missing counts, duplicate rows, datetime/frequency hints and basic summary exist. | Add time uniqueness/gap checks and targeted financial semantic checks; avoid overclaiming based on basic structural validation. |
| Assess research suitability | Classification, capability detection, and planning exist. | Distinguish “columns present” from “values valid”; show evidence and reasons for not-ready/limited status. |
| Select analysis | Planner and full-mode CLI paths exist. | Make selection explicit and scope appropriate; avoid presenting planned engines as executed analyses. |
| Validate assumptions | Some engine notes and CLI unavailable-metric explanations exist. | Record metric conventions, time/order assumptions, costs, random seed, alignment, invalid-value status, and engine errors in the output. |
| Run analysis | Statistical, risk, probability, math, time-series, and research modules exist. | Correctness gates first; classify each engine as succeeded, skipped, failed, or partial. |
| Evaluate limitations | Some skip messages/notes and validation messages exist. | Create consistent, user-readable statuses; do not let an exception become a plausible zero or a success-shaped fallback. |
| Generate reproducible report | CSV/plots/HTML/CSS export and smoke test exist. | Add a local run manifest and make export/report failures explicit; keep deterministic outputs when seeded. |

### Candidate improvements ranked by value, feasibility, and risk

Ratings are planning judgments, not user-survey scores: **H/M/L** respectively
mean high/medium/low.

| Rank | Improvement | User value | Feasibility | Correctness risk | Recommendation |
|---:|---|---|---|---|---|
| 1 | Backtest ledger invariants and explicit short/cost convention | High | Medium | High if done casually | Blocking; do before any backtest-based product claim. |
| 2 | Invalid/duplicate/misaligned observation contract | High | Medium | High | Blocking for trust in risk/time-series outputs; calculate-specific, preserve raw file. |
| 3 | Factor execution status and composite failure policy | Medium-high | Low-medium | High | Blocking before factor scores/recommendations are used. |
| 4 | Run/result status and failure explanation in the report | High | Medium | Medium | Critical bridge from correctness to user trust; reuse existing notes/errors structures. |
| 5 | Reproducible configuration/seed manifest | Medium-high | Medium | Medium | Build after conventions and output statuses are stable. |
| 6 | More outlier, leakage, or robustness diagnostics | Unknown | Medium-high | High | Defer until a data contract and specific user question are validated. Generic “automatic leakage detection” is not currently supportable from arbitrary CSV columns. |
| 7 | Additional models, indicators, or external library integrations | Unknown | High | High | Defer; no demand evidence and no approval to integrate optional libraries. |

## 7. Prioritized three-stage implementation roadmap

Every item below is proposed work only. Complexity refers to this repository:
**Low** is a bounded change with localized tests, **Medium** touches several
components or a behavioral contract, and **High** requires a new model or
substantial validation. No implementation is authorized by this document.

### Stage 1 — Trust and correctness

**Exit condition:** every existing research output is either covered by an
explicit input/calculation contract and regression tests, or marked
unavailable/not validated; no silent success-shaped fallback or zero-fill
represents a failed quantitative calculation.

| Rank / task | User problem and expected benefit | Existing code to reuse | New work / tests | Complexity | Quantitative risk and dependencies | Acceptance criteria |
|---|---|---|---|---|---|---|
| **1.1 Backtest accounting model** | Prevent invalid equity curves and misleading trade PnL; required before a reviewer trusts any backtest. | [BacktestEngine](../src/research/backtest_engine.py), [Trade/BacktestResult](../src/research/backtest_engine.py), current [backtest tests](../tests/test_backtest_engine.py). | Define order-side fills, capital use, short liability/collateral or a long-only gate, costs, open-position liquidation, and equity valuation. Add hand-calculated ledger tests and reconciliation invariants. | **High** | Highest quantitative risk. Requires user decision on short/cash/margin convention and borrow-cost scope. No new dependency. | Every bar’s equity reconciles to ledger state; completed trades include costs exactly once; aggregate trade PnL reconciles to realized ledger PnL; final value matches declared liquidation/marking convention; timing test proves signal at *t* cannot fill before declared execution time. |
| **1.2 Market-data validity and alignment contract** | Avoid infinities, unaligned benchmarks, or duplicate timestamps silently entering risk and time-series calculations. | [load_csv/ensure_time_ordered](../src/app.py), [DataInspector](../src/core/data_inspector.py), [RiskEngine](../src/math_engine/risk_engine.py), [ProbabilityEngine](../src/math_engine/probability_engine.py), [metrics.py](../src/metrics.py). | Define metric-specific validity rules and a shared validation result (or a narrow existing helper); add zero/negative/NaN/inf, duplicate/irregular timestamp and benchmark alignment fixtures. | **Medium-high** | High. Instrument-specific negative-price semantics must not be guessed; raw dataset should remain intact. No new dependency. | Affected values are rejected/marked unavailable with exact reason and count; no infinity reaches VaR/CVaR/volatility/beta; valid zero returns stay zero; benchmark sample counts and unmatched dates are explicit; no silent positional alignment. |
| **1.3 Factor failure policy** | Prevent a failed factor from masquerading as a neutral score. | [FactorFramework/FactorResult](../src/research/factor_engine.py) and [factor tests](../tests/test_factor_engine.py). | Add per-factor status/failure note, choose default composite invalidation, validate returned length/index, and test exceptions, non-finite outputs, missing values, constant factors, and all-failed cases. | **Medium** | High. Weight exclusion/renormalization changes score meaning and needs a separate explicit opt-in decision. No new dependency. | A failed factor cannot contribute a numeric zero silently; default composite is unavailable/invalid if selected factor fails; the report identifies factor, error category, and affected result. |
| **1.4 Deterministic probability output and temporal assumptions** | Let a user reproduce bootstrap intervals and understand what an IID resample does not establish. | [ProbabilityEngine](../src/math_engine/probability_engine.py), [probability tests](../tests/test_probability_engine.py), time-series result notes. | Add RNG/seed configuration and metadata; document IID bootstrap assumptions; label full-sample regime results as retrospective; define how irregular spacing affects time-based analysis. | **Medium** | Medium-high. Dependence-aware inference is not included in this task; no new dependency. | Same seed/input/config yields same bootstrap output; seed appears in report/manifest; report explains IID assumption and does not call full-sample regime results walk-forward. |
| **1.5 Failure/status propagation** | Help a user distinguish success, partial output, skip, and failure rather than relying on logs or placeholder artifacts. | Existing `errors`, `notes`, skipped-analysis lists in [MathEngine](../src/math_engine/math_engine.py), [TimeSeriesEngine](../src/time_series/time_series_engine.py), and export path in [app.py](../src/app.py). | Define a small consistent run-status representation and connect it to CLI/report. Replace success-shaped report fallback behavior with explicit logged failure and nonzero/partial status according to the agreed CLI contract. Test injected plot, engine, and HTML failures. | **Medium** | Medium. Must preserve CLI interfaces and artifact naming; no dependency. | Every engine is reported as succeeded/skipped/failed/partial with reason; export failure cannot be mistaken for a full report success; warnings are retained in the report and terminal. |

**Stage 1 convention decision gate:** before code is changed, confirm the
short-accounting recommendation, factor failure policy, and invalid-data
policy in Section 5. If any remain undecided, implement only the safe
unavailable/rejection boundary; do not create a heuristic fallback.

### Stage 2 — Research-readiness product

**Exit condition:** a new user can run one documented workflow and receive a
reviewable local report that separates observations, computed results,
assumptions, and limitations; the same declared inputs/configuration can be
reconstructed.

| Rank / task | User problem and expected benefit | Existing code to reuse | New work / tests | Complexity | Quantitative risk and dependencies | Acceptance criteria |
|---|---|---|---|---|---|---|
| **2.1 Research readiness report** | A user sees not just a dataset label but why a particular analysis is or is not supported. | [InspectionResult](../src/core/data_inspector.py), [ClassificationResult](../src/core/dataset_classifier.py), [CapabilityResult](../src/core/capability_detection.py), [ExecutionPlan](../src/core/analysis_planner.py), [ResearchReportGenerator](../src/research/research_report.py). | Add clear schema evidence, value-level validity status, matched columns, expected/observed time characteristics, supported/skipped reasons, and unresolved assumptions. Add end-to-end HTML assertions for missing versus zero data. | **Medium** | Medium. Risk of overstating heuristic confidence; require evidence and explicit “not assessed” states. No dependency. | For each supported/unsupported analysis, report the exact input basis and any unverified assumptions; sample OHLCV reports spread/liquidity unavailable, never zero or synthetic. |
| **2.2 Explicit analysis execution ledger** | Users know what was planned, actually ran, skipped, or failed and can act on the reason. | Existing planner, engine `errors`/`notes`, and app summary. | Connect planned engine list to runtime outcomes; include per-engine status and human-readable reason; add tests where one engine fails but others succeed. | **Medium** | Medium. Avoid turning a partial run into “analysis complete.” No dependency. | Report contains a one-to-one execution status for every planned engine and clearly indicates partial completion without hiding valid completed results. |
| **2.3 Local reproducibility manifest** | A user or reviewer can repeat the run and understand which file/options/code/dependencies produced it. | CLI args and report metadata in [app.py](../src/app.py); existing `pyproject.toml` project version. | Write a local JSON manifest using stdlib: input basename and SHA-256, row/column and time range summary, sanitized command options, QuantLab version, dependency/tool versions relevant to calculation, RNG seed, engine statuses, and relative artifact paths. Avoid copying input data into outputs. | **Medium** | Medium. Hash/path privacy and environment portability need documented choices; no service/new dependency. | Manifest is generated with reports, contains no raw source rows or credentials, can be parsed in tests, and is sufficient to reconstruct declared analysis options. Repeated deterministic runs have identical analytical config fields. |
| **2.4 One cohesive fixed research case study** | The user sees the tool’s limits and value in an understandable real workflow, not an arbitrary tour of modules. | Existing sample OHLCV, README command, CSV inspection, CLI report, and hand-checkable regression fixtures. | Write one tutorial/report fixture around a predeclared research question. Include baseline returns/risk only after Stage 1 gates; show unavailable microstructure data and one deliberately detected invalid inference/assumption. | **Medium** | Medium-high. Must not select the best-looking period/parameter after results; no synthetic claims of market edge. | A clean local run yields report and manifest; inputs/options are fixed before analysis; narrative distinguishes sample demonstration from empirical investment conclusion; no unapproved library integration. |

### Stage 3 — Advanced quantitative research, evidence-gated

**Exit condition:** user interviews and observed tasks support one specialty, and
that specialty has a declared data contract and acceptance tests. Do not
implement all possible diagnostics.

| Candidate, priority after validation | User problem and expected benefit | Existing code to reuse | New work / tests | Complexity | Quantitative risk and dependencies | Acceptance criteria |
|---|---|---|---|---|---|---|
| **3.1 Point-in-time/leakage checks (conditional)** | Help users catch a future-information or timestamp-alignment error in a declared signal/target workflow. | CSV/time validation, analysis/report status, trend/factor inputs. | First require explicit feature time, decision time, target horizon, and asset/date keys. Build narrow checks for declared data lineage and a synthetic known-leakage fixture. | **High** | Very high: generic leakage detection from column names is not credible; false negatives can mislead. No external service. | A synthetic future-shift leak is detected; a valid properly lagged signal passes; report names exact violated timing rule. Clearly state checks are limited to declared contract. |
| **3.2 Statistical robustness / selection-bias diagnostics (conditional)** | Help users avoid treating the best of many exploratory trials as an unbiased result. | Probability engine, factor/statistics result containers, manifest/run ledger. | Specify the strategy-trial table, hypotheses, trial count, dependence assumptions, and test protocol before adding a method. Evaluate approved, validated library integration separately if it demonstrably reduces risk. | **High** | Very high: multiple-testing corrections require assumptions and complete trial history; partial trial logs invalidate interpretation. Integration requires explicit approval. | Reproducible method, known synthetic null and signal tests, declared trial count, assumptions, and complete report metadata; no “significant alpha” claim without protocol review. |
| **3.3 Factor/signal diagnostics or portfolio research (choose one)** | Address a demonstrated factor research or allocation workflow, not an assumed desire for more methods. | Existing [FactorFramework](../src/research/factor_engine.py), capabilities/planner, metrics/risk output. | After a user-backed choice, define panel schema, asset/time alignment, missing/universe policy, and out-of-sample protocol. Integrate `alphalens-reloaded`, `skfolio`, or `arch` only after a separate explicit approval and compatibility review. | **High** | High. Look-ahead, survivorship, data alignment, optimization overfit, and API/version changes. Optional packages remain optional; no install in this plan. | Chosen workflow has independent reference calculations, temporal holdout, complete failure states, and a documented use case from interviews. |
| **3.4 Performance work (conditional on measured bottleneck)** | Reduce runtime/memory only where dataset sizes make the current local workflow too slow. | Current pandas/vectorized implementations and CLI smoke fixture. | Define representative fixed datasets, data-generation provenance, runtime/memory measurements, and acceptable numerical tolerances before optimizing. | **Medium-high** | Optimization can change floating-point results; no performance claim without a reproducible baseline. No dependency unless profiling identifies a need. | Report baseline and post-change runtime/memory on the same hardware/environment and verify numerical equivalence within predeclared tolerances. |

## 8. Recruiter-oriented engineering skill map

This map describes what a well-executed project could demonstrate. It is not
a claim about current hiring filters; no current job-level recruiter evidence
was verified in the referenced market research.

| Skill area | Concrete QuantLab demonstration | Evidence artifact / acceptance signal |
|---|---|---|
| Python software engineering | Small cohesive result/status models, explicit contracts, errors that propagate, modular CLI/report pipeline. | Type-safe public interfaces, focused tests, no broad `Any`/ignore shortcuts, clean Ruff/mypy/project Pyright. |
| Statistics and probability | Hand-verifiable risk/tail/bootstrap examples, estimator assumptions and sample counts in reports. | Deterministic tests against known values; explicit IID and annualization conventions; no unsupported inferential claim. |
| Financial mathematics | Reconcile cash, positions, short liabilities, fees, fills, and portfolio value. | Ledger invariants and independently hand-calculated round-trip tests, including adverse fills and open positions. |
| Time-series analysis | Demonstrate order, interval, lag, and retrospective-versus-walk-forward distinctions. | Irregular/duplicate timestamp tests; no future leakage in the declared toy case; clear time-axis metadata. |
| Data engineering/validation | Inspect schemas and values without altering original evidence or manufacturing unavailable data. | Data-quality fixture matrix and a report that distinguishes missing, invalid, and valid-zero values. |
| Numerical correctness | Check non-finite values, boundary conditions, precision-sensitive calculations, and method conventions. | Regression tests for known edge cases and explicit validity states; no success-shaped non-finite outputs. |
| Research methodology | One fixed hypothesis and predeclared data split/assumptions; show when evidence is insufficient. | Reproducible case study that reports all selected tests/variants and does not cherry-pick the best result. |
| Backtesting discipline | Demonstrate signal availability, fill timing, transaction costs, and accounting limitations. | A signal-at-close/next-fill test, full cost reconciliation, and no use of unrepaired short backtest outputs. |
| Testing and reproducibility | Rerun a fixed command with a manifest and deterministic stochastic settings. | Full suite and type/lint evidence at implementation time; manifest fields and same-seed tests; exact sample/input hash. |
| Performance and efficiency | Measure only a known bottleneck using a fixed data workload. | Reproducible benchmark with environment, size, memory, runtime, and numerical checks—not an invented speed-up claim. |
| Technical communication | Explain input, method, result, uncertainty, and limitations in a concise HTML artifact. | Report sections include data scope, formulas/conventions, executed/skipped/failed analyses, and reproducibility metadata. |

## 9. Testing and acceptance strategy

Do not treat suite size alone as correctness evidence. At each implementation
stage:

1. Add deterministic tests that fail against the observed defect or ambiguity
   before modifying its producer.
2. Prefer hand-calculated small inputs and invariants to loose “finite / did
   not crash” assertions.
3. Test missing, invalid, and valid zero as separate cases.
4. Test failure states through the CLI/report, not only in engine internals.
5. Keep tests independent of network access, live markets, and optional
   quantitative libraries.
6. Preserve existing behavior unless a convention is deliberately approved;
   tests should make intentional behavior changes explicit.
7. Re-run the focused tests first, then full pytest, Ruff, mypy, and full
   configured Pyright after code changes. Run a CLI smoke test and inspect
   artifacts whenever the workflow/report is affected.
8. Record environment, command, exit code, duration, warning count, and output
   artifacts in the existing validation report only when the future
   implementation phase authorizes that documentation update.

**Minimum cross-cutting acceptance gate before public performance claims:**

- no equity/ledger reconciliation failures in long or enabled-short tests;
- no failed factor represented as neutral numeric contribution;
- no infinity or undefined return silently entering risk/probability outputs;
- time/benchmark alignment and effective sample count are explicit;
- seeded bootstrap repeatability and its statistical assumptions are visible;
- all partial/failed output states are user-visible and do not masquerade as
  successful full reports;
- deterministic sample workflow and exact generated artifacts verified;
- complete project tests/static checks pass without weakened settings.

## 10. Dependencies and architecture implications

- **Current architecture should be extended, not replaced.** Reuse the
  existing inspection, classification, capability detection, planning,
  engine, and reporting flow.
- **No dependency is needed for Stages 1 or 2.** Use current Python/pandas
  facilities and the standard library for manifests. Avoid introducing a new
  validation framework until a concrete gap is shown.
- **Optional quant libraries remain optional and non-integrated.** The current
  `quant` dependency extra is declared in [pyproject.toml](../pyproject.toml);
  it does not imply runtime use. Any future integration requires explicit
  approval, current API verification, compatibility/resolver checks, license
  review, and isolated tests.
- **Keep `requires-python >=3.10`.** Do not raise the minimum to simplify an
  optional integration. Python 3.10 full resolver validation was not performed
  in an actual 3.10 environment according to the existing report; this is an
  environment validation gap, not a reason to alter product support.
- **Avoid new persistent architecture unless needed.** A compact per-run
  manifest and execution-status record are likely enough for the product
  hypothesis; do not add a database, web app, plugin marketplace, service, or
  cloud layer.
- **Avoid breaking interfaces unintentionally.** Backtest/factor policy
  changes can alter results; preserve named public entry points where possible
  and document any necessary rejection/deprecation behavior before release.

## 11. Risks, assumptions, and unresolved decisions

### Unresolved decisions requiring approval before implementation

1. **Short positions:** implement a bounded collateral/liability ledger, or
   gate shorts and deliver a long-only model first? Are borrow fees and
   availability out of scope, and how must that be disclosed?
2. **Trade PnL:** should reported trade PnL be net of commissions and adverse
   slippage, and how should unclosed positions contribute to results?
3. **Factor failures:** invalidate the full composite (recommended default),
   or permit explicit failed-factor exclusion and weight renormalization?
4. **Invalid input policy:** should a calculation raise, return an
   unavailable status, or drop invalid observations with counts? How should
   negative prices be treated by asset type?
5. **Duplicate/irregular timestamps:** reject affected time-series analyses,
   require user correction, or support explicit aggregation/resampling?
6. **Bootstrap inference:** retain IID resampling as descriptive output with a
   clear caveat, or later add a dependence-aware method after selecting a
   specific research use case?
7. **Output failures:** should the CLI exit nonzero when the HTML report/plots
   fail, or return a defined partial-success code/status? Current fallback
   behavior needs a visible and testable contract.
8. **Target segment:** which one of independent researchers, students, junior
   analysts, candidates, or small teams should be the first observed user
   group?

### Strategic and technical risks

- **Market demand remains unvalidated.** Two public VectorBT issues in the
  prior strategy research illustrate timing and multi-asset workflow questions
  but cannot establish recurrence, segment size, adoption, or willingness to
  pay.
- **Recruiter requirements remain unverified.** Do not market the roadmap as
  matched to current job descriptions until dated, role-specific postings are
  collected and reviewed.
- **Quantitative scope can expand indefinitely.** Prefer a small validated
  contract over generic outlier/leakage/robustness claims.
- **Heuristic classification can be over-trusted.** Show matched columns and
  distinguish schema similarity from semantic readiness.
- **The report can create false confidence.** Distinguish descriptive
  statistics, exploratory tests, and out-of-sample evidence; do not label a
  metric “validated” just because it has a value.
- **Current test results are historical.** This planning-only task did not run
  tests; the recorded baseline is not represented as a fresh validation.
- **No Git metadata exists in this checkout.** Changes cannot be audited with
  Git status/diff here. Do not initialize Git as part of this phase.

## 12. Concrete first implementation phase (proposal only)

The first implementation should be a bounded **Stage 1 trust-gate** focused
on the three known blockers. Do not build new research features in parallel.

### Phase 1A — Decision record

Before editing code, obtain approval for:

- short ledger versus temporarily unsupported shorts;
- net-of-cost trade PnL and open-position marking/liquidation;
- default factor-failure behavior;
- calculation-specific invalid-price and non-finite-return behavior;
- duplicate/irregular timestamp behavior.

No behavior-changing edits should start until these are decided.

### Phase 1B — Regression tests and narrow fixes

1. Add hand-computable tests for equity/cash/position/trade reconciliation,
   including fee/slippage treatment, signal timing, and any enabled short
   model.
2. Add factor failure/status and output-shape/alignment tests. Ensure the
   composite cannot silently use failed factors.
3. Add return/risk/probability tests for zero, negative, NaN, and infinite
   values, plus timestamp/benchmark alignment cases.
4. Add a seed-reproducibility test and label the IID bootstrap assumption.
5. Correct only producers of verified wrong behavior; do not rework unrelated
   statistics or add optional libraries.

### Phase 1C — Validate and document

Run focused tests, then full pytest, Ruff, mypy, and full configured Pyright
with the `.venv` interpreter. Run the fixed sample CLI into a temporary
directory, inspect every report/CSV artifact, and ensure the result status
communicates unavailable or partial outputs. Update the existing validation
report only if the implementation phase separately authorizes that change.

### Stage 1 completion gate

Stage 1 is complete only when:

- all enabled backtest paths satisfy the approved accounting equations;
- all transaction costs appear consistently in portfolio and trade outputs;
- all factor failures are visible and cannot become neutral scores;
- risk/probability methods do not consume unreported non-finite observations;
- time and benchmark alignment behavior is explicit and tested;
- stochastic outputs are reproducible from declared settings;
- CLI/report failures cannot masquerade as full success;
- all previously passing project checks still pass, with no weakened
  configuration.

This phase is deliberately not permission to integrate ARCH, Alphalens
Reloaded, or skfolio, nor to add a UI/API/AI feature.

## Sources and evidence references

### Project evidence

- [Product strategy research](./quantlab_product_strategy_research.md) —
  product hypothesis, competitor evidence, qualitative practitioner examples,
  and explicit market/recruiter evidence gaps.
- [Dependency and validation report](./dependency_validation_report.md) —
  historical test/static/CLI results, corrected calculations, and unresolved
  backtest/factor/invalid-price limitations.
- [README](../README.md) — current product promise, supported patterns, CLI
  quick start, and report outputs.
- [Project metadata](../pyproject.toml) — Python minimum, core dependencies,
  dev extra, and optional quant extra.
- [CLI and workflow](../src/app.py), [pipeline](../src/core/pipeline.py),
  [analysis planner](../src/core/analysis_planner.py), and
  [capability detector](../src/core/capability_detection.py).
- [Backtest implementation](../src/research/backtest_engine.py) and
  [backtest tests](../tests/test_backtest_engine.py).
- [Factor implementation](../src/research/factor_engine.py) and
  [factor tests](../tests/test_factor_engine.py).
- [Risk engine](../src/math_engine/risk_engine.py),
  [probability engine](../src/math_engine/probability_engine.py), and
  [time-series engine](../src/time_series/time_series_engine.py).

### External methodology and competitor references

- [QuantConnect Research Guide](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/research-guide) — hypothesis-driven research and overfitting concerns.
- [QuantConnect fill-model concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/key-concepts) and [slippage concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/slippage/key-concepts) — configurable execution assumptions.
- [Backtrader commission schemes](https://www.backtrader.com/docu/commission-schemes/commission-schemes/) and [slippage documentation](https://www.backtrader.com/docu/slippage/slippage/) — instrument and fill convention complexity.
- [VectorBT portfolio API](https://vectorbt.dev/api/portfolio/base/) — vectorized portfolio simulation and analysis capability.
- [Alphalens Reloaded](https://github.com/stefan-jansen/alphalens-reloaded), [skfolio](https://skfolio.org/), [ML4T Diagnostic](https://www.ml4trading.io/docs/diagnostic/), and [ML4T Backtest](https://www.ml4trading.io/docs/backtest/) — existing factor, portfolio, research-diagnostic, and execution-tool surfaces.
- [VectorBT issue #722](https://github.com/polakowo/vectorbt/issues/722) and [issue #409](https://github.com/polakowo/vectorbt/issues/409) — individual user-authored examples about signal timing and multi-asset rebalancing; not representative demand data.
