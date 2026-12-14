# QuantLab Product Strategy Research

**Research date:** 2026-11-05  
**Scope:** Product direction and evidence review only. No application, test,
dependency, configuration, or behavior changes were made for this research.

## Executive recommendation

Position QuantLab as a **local, evidence-first research readiness workbench for
CSV market data**: help a Python-capable independent researcher determine what
their file can support, run a small set of transparent analyses, and see the
limits and assumptions next to the results before treating a statistic as a
research conclusion.

The recommended primary user is a self-directed quantitative researcher or
advanced student who already has OHLCV or related market data in CSV form and
uses Python, but wants a quick, reproducible check of data structure,
calculation coverage, and result limitations before building a more specialized
workflow.

The differentiator should not be “more indicators” or “another backtester.”
It should be **visible evidence boundaries**: which inputs were observed,
which analyses were run or skipped, which assumptions were used, and which
results are not yet trustworthy. This is a strategy recommendation, not a
claim that users have validated willingness to adopt or pay for it.

**Readiness:** QuantLab is a credible prototype for the CSV inspection and
reporting part of this proposition. It is not yet a trustworthy backtesting or
factor-validation product. The validation report records concrete
backtest-accounting, factor-failure, and non-finite-return risks. Resolve or
explicitly gate those before using strategy-performance claims as a public
demonstration.

## 1. Research method and confidence

The repository was inspected directly, including the README, CLI flow,
inspection/classification/capability/planning code, reporting, selected math
and research engines, representative tests, and the current
[validation report](./dependency_validation_report.md). Project capability
claims below distinguish implementation presence from the level of validation
actually recorded.

External research used accessible primary sources: official competitor
documentation and project repositories, plus two public user-authored
VectorBT GitHub issues. These user posts are qualitative examples, not a
representative survey. Official vendor documentation establishes what
alternatives offer and what their authors emphasize; it does not establish
QuantLab market demand.

No Firecrawl connection was available in this session. Direct-page retrieval
and repository pages were used instead. Several employer career sites or
guessed role-specific URLs did not expose a verifiable job description
(including a 404 for the attempted Jane Street role page and a 403 for
Citadel). Therefore, **current recruiter requirements remain unverified**.
Career landing pages are not treated as job postings, and no hiring demand
claim is made from them.

Confidence labels used here:

- **High:** directly observed in repository or primary source documentation.
- **Medium:** supported by an example or official product documentation, but
  not validated through user research.
- **Low:** strategic inference or an open hypothesis requiring interviews and
  usage testing.

## 2. What QuantLab actually does today

The current product promise in the [README](../README.md) is a lightweight,
offline CSV workflow: load and validate a file, inspect and classify it,
choose compatible analyses, then export metrics, plots, and an HTML research
report. The CLI entry point is `run_quantlab.py`; `src/app.py` implements the
documented quick start and the upload-style workflow.

| Capability | Assessment | Evidence and boundary |
|---|---|---|
| Local CSV ingestion and basic validation | **Implemented and tested** | The CLI reads CSV, parses common datetime-named columns, and stably orders recognized timestamp columns. Upload and CLI tests exist. No vendor data acquisition or universal schema contract is implied. |
| Dataset inspection | **Implemented and tested** | `DataInspector` reports column types, missing values, duplicates, frequency, summary statistics, and memory use. Focused tests cover these behaviors. |
| Dataset classification | **Implemented; generalization not established** | Name/dtype heuristics classify OHLCV, order-book, trade, macro, fundamental, cross-sectional, and generic time-series patterns. Tests prove selected fixtures, not robust classification across arbitrary user files. |
| Capability-based planning | **Implemented and tested** | Column requirements gate planned engines and explain unsupported analyses. This is the strongest foundation for a “what can this dataset support?” workflow. |
| Statistical, risk, probability, and time-series calculations | **Broadly implemented; selectively validated** | The project has substantial math modules and tests. The validation report records independent regression checks for drawdown, rolling MAD, and cross-correlation, but explicitly says the audit was not an exhaustive independent proof of all algorithms and parameter combinations. |
| CSV metrics, plots, and HTML report | **Implemented and smoke-tested** | The recorded CLI smoke test generated the metrics CSV, HTML, CSS, and three plots. The report can state unavailable microstructure analysis; scope and correctness of every displayed statistic are not thereby proven. |
| Moving-average backtest | **Implemented; not safe to position as a validated product yet** | The engine supports simple crossover signals, commission, slippage, long/short, and records trades. The two existing tests are basic smoke/assertion tests. The validation report reproduced inconsistent short equity accounting and trade PnL that omits costs. |
| Factor framework | **Implemented; failure semantics are unsafe for conclusions** | Factors can be registered, standardized, weighted, and combined. A factor exception is logged but represented by NaN raw values and zero normalized values; the report records that the failure does not invalidate the composite or add a note. |
| ARCH, Alphalens Reloaded, skfolio | **Installed/documented as optional, not part of product behavior** | The validation report confirms import success, but the current product does not integrate these libraries. Do not imply those capabilities are already available in QuantLab. |
| Research provenance, point-in-time universe handling, realistic order/execution simulation, strategy selection-bias correction | **Not established as implemented** | No tested end-to-end capability was found for persistent run manifests, point-in-time constituent data, a complete event-driven execution model, or a QuantLab workflow that corrects for multiple strategy trials. |

Important known limits from the validation report:

1. A constant-price short backtest with $10,000 initial cash and no costs
   produced a negative equity-curve value while reporting a $10,000 final
   value. The short cash/liability model is inconsistent.
2. Trade-level PnL does not include commissions deducted from cash.
3. Factor exceptions can contribute a neutral-looking zero to a composite.
4. Zero, negative, or non-finite prices can yield infinite or otherwise
   unusable simple/log returns; input policy is unresolved.
5. Some time-series routines assume row order and equally spaced observations;
   regime labels using full-series normalization are retrospective.

These are not cosmetic shortcomings. They set the boundary for responsible
product claims and for the order of the roadmap.

## 3. User needs and external evidence

### Direct user-authored examples

- In [VectorBT issue #722](https://github.com/polakowo/vectorbt/issues/722),
  a user asks whether a signal calculated at one bar’s close must be shifted to
  enter at the next bar’s open, and how to avoid repeated entries. This is
  direct evidence of confusion around decision timing and execution semantics
  in an existing backtesting workflow. It is one question, not a prevalence
  estimate.
- In [VectorBT issue #409](https://github.com/polakowo/vectorbt/issues/409),
  a user describes ranking a changing universe of roughly 500 stocks, selecting
  a smaller portfolio, rebalancing, and optimizing rebalance/selection
  parameters. This illustrates multi-asset universe and portfolio questions
  that exceed a single-symbol CSV analysis. It is an older, individual
  discussion and does not establish current demand.

Together these cases suggest an important design constraint: results need to
make timing, available inputs, and scope legible. They do **not** show that
QuantLab should implement a universal portfolio backtester.

### Methodology and competitor evidence

- QuantConnect’s [Research Guide](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/research-guide)
  recommends hypothesis-driven strategy research and explicitly discusses
  data dredging, parameter tuning, and stale test data as overfitting risks.
  This supports making the research process and its limitations visible, not
  merely printing a winning metric.
- QuantConnect documents configurable [fill models](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/key-concepts)
  and [slippage models](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/slippage/key-concepts).
  Its docs explain that fills, spread, quantity, slippage, and market dynamics
  affect simulated performance. A serious execution simulator is a large,
  mature product surface.
- [Backtrader’s commission documentation](https://www.backtrader.com/docu/commission-schemes/commission-schemes/)
  distinguishes stock-like percentage commissions from futures-like
  per-contract commission, margin, and multiplier conventions;
  [its slippage documentation](https://www.backtrader.com/docu/slippage/slippage/)
  exposes matching and price-cap options. This complexity weighs against
  positioning QuantLab’s simple moving-average engine as an execution-grade
  alternative.
- [VectorBT’s portfolio documentation](https://vectorbt.dev/api/portfolio/base/)
  describes portfolio simulation, order/fill processing, costs, and broad
  performance analysis, including array broadcasting across assets and
  parameterized inputs. This makes a generic “fast backtesting” position
  difficult to differentiate without substantial engineering.
- [Alphalens Reloaded](https://github.com/stefan-jansen/alphalens-reloaded)
  provides factor returns, information coefficient, turnover, and grouped
  analysis. Its maintainers say the package is maintained for fixes and
  compatibility, while new development focuses on ML4T Diagnostic.
- [skfolio](https://skfolio.org/) offers portfolio optimization, factor
  models, risk management, and model-selection/validation workflows. This is
  broad competition for a portfolio-optimization proposition.
- The current [ML4T Diagnostic documentation](https://www.ml4trading.io/docs/diagnostic/)
  explicitly covers leakage, overfitting, multiple testing, signal analysis,
  and portfolio diagnostics. The [ML4T Backtest documentation](https://www.ml4trading.io/docs/backtest/)
  positions execution semantics and retained cross-framework validation as
  explicit product concerns.
- [Empyrical](https://github.com/quantopian/empyrical) demonstrates that
  common and rolling financial risk metrics are already available as a
  focused library. Reimplementing metric breadth alone is weak differentiation.

**Implication:** the defensible near-term opening is not a claim that these
problems are unsolved generally. It is a narrower workflow for a local CSV
user: show the dataset’s evidence, gate analyses to available inputs, explain
what cannot be inferred, and avoid dressing unsupported numbers as findings.
Whether users value that enough to choose QuantLab over their own notebook
remains an interview/usage hypothesis.

## 4. Product hypotheses compared

Scoring is a strategic estimate, not measured market data. Each dimension is
1–5, where **5 is favorable**. “Execution safety” scores 5 when the proposed
direction can be delivered with relatively low risk given today’s code.
Weighted score: current-code fit 30%, evidence of user problem 25%,
differentiation 20%, portfolio demonstration value 15%, execution safety 10%.

| Product hypothesis | Code fit (30%) | Problem evidence (25%) | Differentiation (20%) | Demo value (15%) | Execution safety (10%) | Weighted score |
|---|---:|---:|---:|---:|---:|---:|
| **A. Evidence-first local CSV research readiness and diagnostics** | 5 | 4 | 4 | 5 | 4 | **4.45/5** |
| B. General-purpose strategy backtesting and parameter optimization | 2 | 4 | 1 | 4 | 1 | 2.50/5 |
| C. Cross-sectional factor research and portfolio construction lab | 2 | 3 | 2 | 4 | 2 | 2.55/5 |
| D. Broad “all-in-one” quantitative statistics dashboard/CLI | 4 | 2 | 1 | 3 | 3 | 2.65/5 |

### A. Recommended: research readiness and result-trust workflow

The existing inspector, classifier, capability detector, analysis planner, and
reporting flow give this direction a concrete starting point. The product
would answer: “What is in this file, which analyses are supported, what did
they calculate, and what important limitations prevent me from overclaiming?”
The promise is intentionally narrower than “find alpha” or “validate a
strategy.”

### B. General backtesting tool

The user questions show real friction around fills, timing, rebalance logic,
and parameter search. But VectorBT, Backtrader, QuantConnect, and ML4T already
cover substantial parts of this surface. More importantly, QuantLab’s current
backtest accounting has a confirmed correctness defect. A backtesting-first
position creates the highest trust and implementation risk.

### C. Factor/portfolio lab

Alphalens Reloaded and skfolio are highly specialized and already offer this
surface. QuantLab’s factor failure semantics are not yet safe for conclusions,
and the repository does not establish robust point-in-time cross-sectional
data handling. This is a plausible later integration/use case, not a
near-term product identity.

### D. Broad statistics toolkit

The project already contains many math functions, but breadth competes with
established libraries and is hard to communicate as a distinctive user
outcome. More metrics would amplify the validation burden without sharpening
the product promise.

## 5. Primary user, workflow, and differentiator

### Primary user

**Hypothesis:** an independent Python researcher or advanced student with a
local CSV export, basic pandas familiarity, and an early-stage research
question. They need a rapid, offline first pass before writing a bespoke
notebook or moving into a specialized backtesting/factor framework.

This user is selected because it matches the documented current workflow, not
because the research established segment size or willingness to pay. Validate
the hypothesis with interviews and observed first-run sessions before
committing to a broader audience.

### Core workflow

1. Load a user-provided CSV locally.
2. Inspect columns, time fields, missingness, duplicates, and basic shape.
3. Classify cautiously and state the evidence behind the classification.
4. Show which analyses are supported, skipped, or unavailable and why.
5. Run the supported baseline analyses without silently manufacturing inputs.
6. Export a reproducible report that separates observations, assumptions,
   warnings, and unavailable results.
7. Let the user decide what to investigate next; do not present a score as
   investment advice or imply that an in-sample result predicts future returns.

### Differentiator

**“Show your evidence before your conclusion.”** Preserve the offline CSV-first
experience, but make data assumptions, input sufficiency, skipped analyses,
calculation status, and known validation limits first-class report content.
This builds on existing product architecture and directly addresses observed
confusion around signal timing and execution without competing on backtest
speed or indicator count.

## 6. Research demonstration

Use the existing documented
[`sample_ohlcv.csv` quick-start command](../README.md), with output directed
to a temporary location so no checked-in or existing report is overwritten.
The demonstration should be fixed in advance and must not optimize parameters
or select the best-looking period.

```powershell
.\.venv\Scripts\python.exe run_quantlab.py --csv data/raw/sample_ohlcv.csv `
  --dataset-name sample --output-dir "$env:TEMP\quantlab-product-demo"
```

### Demonstration script

1. Run the normal CLI on the included OHLCV sample. Present the detected
   schema, row count/date coverage, missingness, chosen analyses, and generated
   report artifacts.
2. Explicitly show that the OHLCV sample does not contain measured bid/ask
   spread or order-book depth. The product should say that spread and
   liquidity-quality conclusions are **unavailable**, not zero and not
   estimated from OHLCV.
3. Include an adversarial result-trust check from the existing backtest audit:
   a constant-price, constant-short-signal run at $10,000 initial cash with
   zero costs produced negative intermediate equity while final value returned
   to $10,000. Label it a **failed accounting invariant**, not a strategy
   result. Do not use the current short backtester to claim performance.
4. If showing a factor example, make a factor deliberately fail and show that
   the composite must be considered invalid/unavailable rather than a neutral
   zero. The current implementation’s behavior is a known limitation; do not
   present its output as a valid recommendation.

The memorable point of the demo is a misleading conclusion caught by
diagnostics: **“the run finished and has a final value” does not mean the
backtest’s equity path or trade-level PnL is internally consistent.** The
included sample is a reproducible workflow fixture, not evidence that a
strategy is profitable. Any later return comparison must predeclare the
period split, costs, and benchmark and must keep the original sample/results
available for review.

## 7. Three-phase roadmap

Complexity is relative to this repository: **S** small, **M** medium, **L**
large. These are roadmap proposals only; no work in this table has been
authorized or started by this research phase.

| Phase / scope | Essential work and acceptance criteria | Optional / deferred | Dependencies and complexity | User and portfolio/recruiter demonstration value |
|---|---|---|---|---|
| **1. Make existing conclusions trustworthy** | Define and test backtest accounting invariants; equity curve and final value must reconcile for long and short positions, and reported trade PnL must include costs. Make factor failures invalidate or explicitly exclude the failed factor from a composite with a visible status/note; never silently treat failure as neutral. Define and test a clear invalid/non-finite price and return policy. Test timestamp order, duplicates, and irregular intervals or report them as assumptions. Require full pytest, Ruff, mypy, and project-wide Pyright to remain clean. | No new strategy types, broad normalization pipeline, live data feeds, or optional-library integration. | Requires explicit product decisions on margin/cash accounting, failed-factor handling, and invalid-data behavior. **M–L**, led by financial correctness rather than UI work. | Establishes that a reviewer can challenge assumptions and reproduce edge cases. Best proof of sound engineering judgment; until complete, keep performance claims gated. |
| **2. Deliver a focused research-readiness workflow** | Make the report distinguish observed values, computed values, unavailable metrics, warnings, and assumptions. For every planned analysis, record supported/skipped status and a human-readable reason. Persist a minimal run manifest (input identity/hash, time range, selected options, QuantLab version, and output references) locally. Acceptance: same fixed input/options produce the same analysis choices and report facts; a missing-input fixture proves “unavailable” is distinct from numeric zero; no online service is required. | Add a small number of explicit, tested input profiles/templates only after interviews identify them. Do not broaden to dashboard/UI, API/MCP, or AI. | Builds on existing CLI, capability gating, and report generator. Requires Phase 1 policies where outputs depend on them. **M**. | A concise end-to-end demonstration of data understanding, Python structure, error/edge-case handling, tests, and reproducibility. |
| **3. Validate one research question with users; then choose specialization** | Conduct structured interviews and observed tasks with target users; test whether classification, unavailable-metric explanations, and reproducible reports reduce setup/debug time. Use a pre-registered or otherwise fixed demonstration dataset and a chronological holdout; report all tested variants, not only the winner. Acceptance: documented user evidence supports one next specialty and reveals no critical misunderstanding of the report. If strategy metrics are shown, include declared costs and limitations and do not call a holdout result “validated alpha.” | Only then consider one modular path: factor diagnostics or portfolio/backtesting specialization. Assess optional `arch`, `alphalens-reloaded`, or `skfolio` based on a validated need, not availability in the environment. | Depends on Phase 2 and a real user sample; optional research libraries remain optional and non-integrated until approved. **M** for research validation; **L** for a specialized engine. | Converts an attractive repository demo into a user-informed product choice. The demonstration can show quantitative skepticism and explicit test design rather than a cherry-picked Sharpe ratio. |

### Decisions to make before a future implementation phase

These are product/financial conventions, not safe implementation details to
guess:

- What is the cash, leverage, margin, and short-sale accounting model for the
  simple backtest? When should a position be marked or liquidated?
- Should a factor exception fail the entire composite, or exclude that factor
  with renormalized weights? In either case, what report status is required?
- Should invalid/non-finite prices fail the run, invalidate affected metrics,
  or be dropped with explicit row-level disclosure?
- Are irregular time intervals rejected, resampled, or treated as equally
  spaced? Any retrospective/full-sample regime label must be identified as
  retrospective.

Recommended default posture until those decisions are made: mark affected
outputs **not validated/unavailable**, and do not silently coerce them into a
plausible score.

## 8. Recruiter and portfolio signal

No current, role-specific employer job descriptions were verified in this
research pass. Accessible Two Sigma and Hudson River Trading career pages
describe broad research environments, but those pages do not substantiate
specific hiring requirements for a QuantLab portfolio artifact. Accordingly,
the document does not claim that a particular tool, test, or feature is
“required by recruiters.”

The recommended demonstration is nevertheless a stronger engineering sample
than a metric-heavy dashboard if it visibly includes:

- a defined data contract and explicit missing/invalid input behavior;
- a financial invariant test exposing an incorrect result;
- transparent time, fill, cost, and sampling assumptions;
- a reproducible command and report;
- a clear distinction between descriptive statistics and evidence of a
  predictive edge.

Treat these as **portfolio demonstration choices**, not employer-verified
criteria. A later recruiter-focused pass should inspect dated, live job
postings for the target geography and role (quantitative researcher versus
quant developer), record the exact skills and responsibilities, and revise
this section only when the postings are verifiable.

## 9. Risks, non-goals, and validation gaps

- **Demand is not validated.** Two GitHub issues illustrate questions, not
  segment size, recurrence, or willingness to adopt/pay.
- **Recruiter evidence is incomplete.** No job-level hiring criteria were
  verified; current career-page access was insufficient.
- **The validation report is not a product-market-fit study.** Passing tests
  and static checks validate selected repository behavior, not user value or
  financial performance.
- **Backtesting/factor trust is a blocker for claims, not necessarily for
  future development.** Known correctness and failure-reporting problems must
  be addressed before using those modules to promote strategy conclusions.
- **Optional libraries are not product features.** Their installed status
  does not justify integration or user promises.
- **Keep the intended boundary.** QuantLab remains a local, offline,
  dataset-agnostic research tool. Do not merge it with MoreFuture or add a
  cloud service, web UI, API/MCP, AI workflow, or unrelated dependencies as
  part of this strategy.

## 10. Decision summary

Proceed with the **research-readiness and result-trust** hypothesis as the
working direction, subject to user validation. Preserve the existing
CSV-to-inspection-to-analysis-to-report workflow; prioritize correctness and
honest reporting before feature breadth. Avoid marketing QuantLab as an
investment decision tool, a validated alpha engine, or a general-purpose
execution-grade backtester.

The next product decision should follow, not precede, Phase 1 trust gates and
interviews with the proposed primary user. This report does not authorize or
perform implementation.

## Sources

External sources accessed 2026-11-05; live pages may change.

### Practitioner examples

- [VectorBT GitHub issue #722: Questions about backtesting](https://github.com/polakowo/vectorbt/issues/722) (user-authored question about close-based signal timing, next-open execution, and repeated entries; created 2024-06-23).
- [VectorBT GitHub issue #409: Portfolio simulation with a changing 500-stock universe](https://github.com/polakowo/vectorbt/issues/409) (user-authored portfolio and rebalance requirements; created 2022-03-08).

### Research methods and competing tools

- [QuantConnect Research Guide](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/research-guide)
- [QuantConnect fill-model concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/key-concepts)
- [QuantConnect slippage-model concepts](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/slippage/key-concepts)
- [VectorBT portfolio API](https://vectorbt.dev/api/portfolio/base/)
- [Backtrader commission schemes](https://www.backtrader.com/docu/commission-schemes/commission-schemes/)
- [Backtrader slippage](https://www.backtrader.com/docu/slippage/slippage/)
- [Alphalens Reloaded repository](https://github.com/stefan-jansen/alphalens-reloaded)
- [skfolio documentation](https://skfolio.org/)
- [ML4T Diagnostic documentation](https://www.ml4trading.io/docs/diagnostic/)
- [ML4T Backtest documentation](https://www.ml4trading.io/docs/backtest/)
- [Empyrical repository](https://github.com/quantopian/empyrical)

### Employer career pages consulted; no role-specific requirement inferred

- [Two Sigma Careers](https://www.twosigma.com/careers/)
- [Hudson River Trading Careers](https://www.hudsonrivertrading.com/careers/)
