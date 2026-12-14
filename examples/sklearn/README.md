# scikit-learn Examples for QuantLab

Standalone educational and research demonstrations showing how established
scikit-learn machine-learning algorithms can be applied to quantitative
financial research.

**These examples are educational and research demonstrations only.** They must
not introduce new production functionality, modify existing risk calculations,
or change QuantLab's public API. They do not import any QuantLab production
module, and they are not imported by the production package.

## Purpose

QuantLab is a focused quantitative risk-analysis engine. These examples
demonstrate its compatibility with the existing Python machine-learning
ecosystem (scikit-learn, pandas, numpy, matplotlib) while preserving QuantLab's
identity. Each example is self-contained, deterministic, and runs offline with
synthetic financial data.

## Files

| File | Example | Learning type |
|------|---------|---------------|
| `linear_regression.py` | A — Linear Regression of asset returns on benchmark returns | Supervised (regression) |
| `random_forest.py` | B — Random Forest Regression for next-period returns | Supervised (regression) |
| `pca.py` | C — Principal Component Analysis of asset returns | Unsupervised / dimensionality reduction |
| `kmeans_clustering.py` | D — K-Means clustering of return observations | Unsupervised (clustering) |
| `gradient_boosting.py` | E — Gradient Boosting Regression | Supervised (regression) |

## Required inputs

The examples require only the packages already declared in QuantLab's
dependency configuration:

- `scikit-learn>=1.2.0` (installed: 1.9.1; already used in production for
  anomaly detection)
- `numpy`, `pandas`, `matplotlib`

No external data APIs, no network access, no CLI commands, and no new
dependencies are required.

## How to execute

From the repository root, run any example independently:

```bash
# Windows (venv)
.venv\Scripts\python examples\sklearn\linear_regression.py
.venv\Scripts\python examples\sklearn\random_forest.py
.venv\Scripts\python examples\sklearn\pca.py
.venv\Scripts\python examples\sklearn\kmeans_clustering.py
.venv\Scripts\python examples\sklearn\gradient_boosting.py

# macOS / Linux
python examples/sklearn/linear_regression.py
...
```
## Execution results

Every example was executed successfully and produces deterministic output.
Representative results (seed 42):

- **Linear Regression** — slope (regression beta) ≈ 1.24, out-of-sample
  R² ≈ 0.79, RMSE ≈ 0.0098; the sklearn slope matches a standalone
  QuantLab-style `Cov/Var` beta on the same aligned sample (difference ≈ 1e-4,
  attributable to fitting the slope on the train split versus the beta on the
  full sample).
- **Random Forest** — out-of-sample MAE ≈ 0.011 vs a mean baseline of ≈ 0.011;
  feature importance is reported; TimeSeriesSplit mean R² is slightly negative
  (next-period returns are hard to predict — an honest limitation).
- **PCA** — PC1 explains ≈ 69% of variance, PC1+PC2 ≈ 79%; reconstruction with
  all components is exact (MSE ≈ 0); principal components are statistical,
  not economic factors.
- **K-Means** — silhouette ≈ 0.50 at k=3 (best among k=2..6); clusters group
  similar (rolling mean, rolling volatility) observations; clusters are not
  market regimes.
- **Gradient Boosting** — out-of-sample R² ≈ -0.34 vs Random Forest ≈ -0.01;
  train MSE falls while test MSE rises as stages increase, demonstrating
  overfitting.

Full numeric output is printed by running each script. All examples are
reproducible (verified: repeated runs produce identical output).

## Evaluation methodology

- Supervised examples (A, B, E) define a target (next-period return or asset
  return), use a chronological train/test split, include a simple baseline
  (mean or persistence), evaluate out-of-sample with MAE/MSE/RMSE/R², and use
  `TimeSeriesSplit` for additional chronological validation. They do not rely
  exclusively on R².
- Unsupervised examples (C, D) explain their evaluation criteria
  (explained/cumulative variance, reconstruction error, silhouette score) and
  limitations rather than claiming predictive accuracy.
- No example claims financial profitability; none implements a backtest.

## Data leakage safeguards

- Features are built only from past/known information (lagged and rolling
  statistics); no same-period or future information enters a feature used to
  predict a later target.
- Train/test separation is chronological; `TimeSeriesSplit` never shuffles.
- `StandardScaler` and PCA/K-Means are fit on training data only; held-out
  observations are transformed or assigned, never refit.
- Missing and non-finite values are replaced with NaN and dropped.
- Synthetic results are explicitly not represented as real-world predictive
  evidence.

## Algorithm comparison

| # | Algorithm | Type | Goal | Typical finance use | Key strength | Key limitation |
|---|-----------|------|------|---------------------|--------------|----------------|
| A | Linear Regression | Supervised regression | Model linear asset/benchmark return relationship | Estimate beta/alpha vs a benchmark | Interpretable coefficients; fast | Assumes linearity; sensitive to outliers |
| B | Random Forest | Supervised regression | Capture nonlinear return relationships | Nonlinear signal modeling | Handles nonlinearity; feature importance | Impurity importance ≠ causation; degrades under regime change |
| C | PCA | Unsupervised / dimensionality reduction | Find dominant variance directions among correlated assets | Reduce correlated factor dimensions; risk decomposition | Uncovers common structure; compresses data | Components are not automatically economic factors |
| D | K-Means | Unsupervised clustering | Group observations with similar return behavior | Exploratory regime-like clustering | Simple, visual | Clusters ≠ regimes; k choice is subjective |
| E | Gradient Boosting | Supervised regression | Sequential residual-correction prediction | Nonlinear predictive modeling | Often strong predictive fit | Prone to overfitting; accuracy ≠ profitability |

Supervised learning (A, B, E) learns a mapping from features to a target.
Unsupervised learning (C, D) finds structure without a target. Dimensionality
reduction (C) compresses features while preserving variance. Predictive
modeling (A, B, E) is the supervised subset focused on forecasting.

## Relationship to QuantLab

- These examples do **not** modify `RiskEngine`, `RiskResult`, `run_all()`,
  `to_dict()`, `summary()`, or any other production component.
- They do **not** introduce new production risk calculations or quantitative
  models into the core engine.
- They do **not** change the Phase 7 public integration interface, add CLI
  commands, require external data services, or introduce AI functionality.
- The existing public Python API and CLI remain unchanged.

## Limitations

- All data is synthetic; results are not evidence of real-world predictive
  performance or trading profitability.
- `TimeSeriesSplit` folds are chronological but need not be equal-duration
  when observations are irregularly spaced.
- R² and other fit metrics describe fit quality only, not profitability.
- Cluster labels and principal components are statistical constructs, not
  economic truths.
- These examples are not authorized to create a new backtesting framework.

