# QuantLab User Guide

QuantLab reads a local CSV file, checks what the data supports, runs the
supported analyses, and writes a report, charts, metrics, and evidence
findings. Run commands with `quantlab-app` (after `pip install -e ".[dev]"`)
or with `PYTHONPATH=src python -m app`.

## Check the installation

```powershell
quantlab-app status
quantlab-app quickstart
```

## Analyze a CSV

```powershell
quantlab-app --csv path\to\data.csv --dataset-name mydata
```

This inspects, analyzes, plots, and exports:

- `<dataset>_metrics.csv`
- `<dataset>_report.html`
- `report.css`
- `plots/`
- `<dataset>_findings.json`
- `<dataset>_predictive.json`

The console prints an evidence summary with finding verdict counts and the
verdict rules. Add `--open` to open the HTML report in your browser when the
run finishes.

The findings JSON has each claim, estimate, 95% bootstrap interval, raw
p-value, Benjamini-Hochberg q-value, rule, verdict, and interpretation.
Verdict rules depend on the test: mean and serial-correlation findings need
q < 0.05 and a 95% interval that excludes zero; normality (Jarque-Bera)
findings have no interval and need q < 0.05.

The report also has a Predictive Validation section (walk-forward forecast
errors, benchmarks, rolling accuracy, signal stability), an expanded Risk
Analysis section (expected shortfall, recovery time, rolling drawdown,
stress scenarios, Monte Carlo simulation, correlation and covariance), and a
Research Interpretation section that states the financial meaning and limits
of each finding.

## Upload workflow

```powershell
quantlab-app upload path\to\data.csv --dataset-name mydata
```

The upload workflow validates timestamps, numeric columns, missing values,
duplicate rows, and dataset classification before analysis proceeds. It runs
the same pipeline and exports the same artifacts as `--csv`.

## Full research mode

```powershell
quantlab-app --csv path\to\data.csv --dataset-name mydata --full-mode
```

Full mode adds signals, scoring, recommendations, anomaly detection,
time-series analysis, and a backtest.

## Evidence command

```powershell
quantlab-app evidence path\to\data.csv --column close
```

Options:

- `--column` — one numeric column to analyze (default: all numeric columns)
- `--window` — rolling window size (default: 20)
- `--bootstrap` — bootstrap resamples (default: 400)
- `--alpha` — significance level (default: 0.05)
- `--seed` — random seed (default: 42)
- `--output-dir` — export directory (default: `quantlab_output`)
- `--dataset-name` — export base name (default: `quantlab_evidence`)

It runs the full statistical engine and writes
`<dataset>_evidence.json` with findings, settings, and result metadata.

## Overfitting checks

```powershell
quantlab-app overfit path\to\data.csv --column close --trials 10
quantlab-app overfit path\to\data.csv --variants strat_a strat_b --benchmark close
```

Single-column mode reports Sharpe, probabilistic Sharpe, and deflated Sharpe
ratios. Two or more `--variants` add probability of backtest overfitting,
White's Reality Check, and Hansen's SPA test. The output file is
`<dataset>_overfitting.json`.

## Portfolio optimization

```powershell
quantlab-app optimize path\to\returns.csv --method minimum_variance
```

Use `--method sharpe` or `--method mean_variance`.
Use `--long-only` or `--no-long-only`, and configure weight bounds and investment
amount with `--min-weight`, `--max-weight`, and `--investment`. The output file
is `<dataset>_optimization.json`.

## Simulation

```powershell
quantlab-app simulate path\to\returns.csv --method monte_carlo --weights 0.5 0.5 --seed 42
quantlab-app simulate path\to\returns.csv --method bootstrap --weights 0.5 0.5 --seed 42
quantlab-app simulate path\to\returns.csv --method historical --weights 0.5 0.5
```

Monte Carlo and bootstrap outputs include terminal returns, quantiles, VaR,
CVaR, probability of loss, assumptions, and reproducibility metadata. The
output file is `<dataset>_simulation.json`.

## Stress scenarios

```powershell
quantlab-app stress path\to\returns.csv --weights 0.5 0.5 --scenario crash=A:-0.20,B:-0.30
```

The output file is `<dataset>_stress.json`.

## Repeatable demo

```powershell
quantlab-app demo
quantlab-app demo --output-dir my_demo --open
```

You can also run it from a source checkout:

```powershell
python examples\run_demo.py
```

The demo creates synthetic OHLCV data in `quantlab_output/demo/`, runs the
main pipeline, evidence checks, overfit checks, and a bootstrap simulation,
and prints every artifact path. `--open` opens the HTML report in the
browser.
