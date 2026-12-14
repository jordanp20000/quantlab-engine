"""Standalone scikit-learn example: Linear Regression of asset returns on benchmark returns.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
- The linear relationship between an asset's returns and a benchmark's returns.
- Regression coefficients (slope = "regression beta", intercept = alpha).
- Coefficient of determination (R-squared).
- Mean absolute error (MAE) and mean squared error (MSE / RMSE).
- Residual analysis.
- Out-of-sample evaluation using a chronological train/test split and
  ``sklearn.model_selection.TimeSeriesSplit``.

Relationship to QuantLab's beta
-------------------------------
QuantLab's ``RiskEngine`` computes beta as::

    beta = Cov(returns, benchmark) / Var(benchmark)

over inner-aligned, overlapping observations, using pandas sample
covariance/variance (ddof=1).  The risk-free rate is NOT used in the beta
calculation (it is used only in the Sortino/Calmar minimum acceptable return).

For a single predictor, an ordinary-least-squares slope is algebraically
``Cov(X, y) / Var(X)`` on the same aligned, complete sample, so the
scikit-learn slope and QuantLab-style beta coincide when both are fit on the
same aligned, non-missing observations.  They can differ when the two series
have different indices, different numbers of observations, missing values that
are dropped differently, or different degrees-of-freedom conventions.  They are
*conceptually related* but are *not assumed identical*; this example computes
both independently and reports whether they agree on this synthetic dataset.

This example does not import or modify QuantLab's ``RiskEngine`` (which is
intentionally left untouched), so no claim is made about the engine's actual
output here.
"""

from __future__ import annotations

import matplotlib

# Non-interactive backend so charts can be saved headlessly (CI/servers).
matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import TimeSeriesSplit

SEED = 42
N_PERIODS = 1000
TEST_SIZE = 200
ALPHA = 0.0002   # intercept (excess return per period)
BETA = 1.25      # slope (regression beta)


def _plots_dir() -> Path:
    """Return the repository-level ``plots/`` directory, creating it if needed."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    out = repo_root / "plots"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _save_fig(fig: plt.Figure, name: str) -> str:
    path = _plots_dir() / name
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def generate_data(
    n_periods: int = N_PERIODS, seed: int = SEED
) -> pd.DataFrame:
    """Generate deterministic synthetic asset/benchmark return series.

    The asset return is built as ``alpha + beta * benchmark + idiosyncratic
    noise``.  Returns are simple period returns (not log returns) and the index
    is a chronological business-day range so that train/test separation respects
    time ordering.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2022-01-03", periods=n_periods)
    benchmark = rng.normal(loc=0.0005, scale=0.015, size=n_periods)
    asset = ALPHA + BETA * benchmark + rng.normal(
        loc=0.0, scale=0.010, size=n_periods
    )
    df = pd.DataFrame(
        {"date": dates, "benchmark": benchmark, "asset": asset}
    )
    # Guard against missing/non-finite values (none are expected here, but the
    # check documents the required handling).
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    return df.set_index("date")


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "MSE": float(mean_squared_error(y_true, y_pred)),
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "R2": float(r2_score(y_true, y_pred)),
    }


def quantlab_style_beta(returns: pd.Series, benchmark: pd.Series) -> float:
    """Mirror QuantLab's convention: Cov(r, b) / Var(b) on inner-aligned data.

    This is a standalone computation; it does not call RiskEngine.
    """
    aligned = pd.concat([returns, benchmark], axis=1, join="inner").dropna()
    if len(aligned) < 2:
        return float("nan")
    cov_rb = float(aligned.iloc[:, 0].cov(aligned.iloc[:, 1]))
    var_b = float(aligned.iloc[:, 1].var(ddof=1))
    if var_b <= 0:
        return float("nan")
    return cov_rb / var_b


def main() -> None:
    df = generate_data()
    benchmark = df["benchmark"]
    asset = df["asset"]

    # ------------------------------------------------------------------
    # Chronological train/test split (no shuffling).
    # ------------------------------------------------------------------
    split = len(df) - TEST_SIZE
    X_train = benchmark.iloc[:split].to_numpy().reshape(-1, 1)
    X_test = benchmark.iloc[split:].to_numpy().reshape(-1, 1)
    y_train = asset.iloc[:split].to_numpy()
    y_test = asset.iloc[split:].to_numpy()

    # ------------------------------------------------------------------
    # Fit on training data only.
    # ------------------------------------------------------------------
    model = LinearRegression(fit_intercept=True)
    model.fit(X_train, y_train)

    slope = float(model.coef_[0])
    intercept = float(model.intercept_)

    # In-sample and out-of-sample fit.
    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)
    train_metrics = regression_metrics(y_train, y_train_pred)
    test_metrics = regression_metrics(y_test, y_test_pred)

    # QuantLab-style beta on the full aligned sample (standalone computation).
    beta_ql_style = quantlab_style_beta(asset, benchmark)

    # ------------------------------------------------------------------
    # TimeSeriesSplit out-of-sample evaluation (chronological, no shuffling).
    # Each fold trains on an expanding prefix and validates on the following
    # contiguous block.  Validation folds need not be equal-duration when the
    # underlying observations are irregularly spaced; here they are regular
    # business days, so they are approximately equal in count.
    # ------------------------------------------------------------------
    tscv = TimeSeriesSplit(n_splits=5)
    fold_r2: list[float] = []
    fold_mae: list[float] = []
    for _fold, (train_idx, test_idx) in enumerate(tscv.split(X_train), start=1):
        fold_model = LinearRegression(fit_intercept=True)
        fold_model.fit(X_train[train_idx], y_train[train_idx])
        fold_pred = fold_model.predict(X_train[test_idx])
        fold_r2.append(r2_score(y_train[test_idx], fold_pred))
        fold_mae.append(mean_absolute_error(y_train[test_idx], fold_pred))

    # ------------------------------------------------------------------
    # Print results.
    # ------------------------------------------------------------------
    print("=" * 70)
    print("Linear Regression: asset returns vs benchmark returns")
    print("=" * 70)
    print(f"Observations:        {len(df)}")
    print(f"Train observations:  {len(y_train)}  | Test observations: {len(y_test)}")
    print(f"Random seed:         {SEED}")
    print()
    print("Out-of-sample holdout (chronological):")
    print(f"  Intercept (alpha):   {intercept:.6f}")
    print(f"  Slope (regression beta): {slope:.6f}")
    print(f"  MAE:                 {test_metrics['MAE']:.6f}")
    print(f"  MSE:                 {test_metrics['MSE']:.6f}")
    print(f"  RMSE:                {test_metrics['RMSE']:.6f}")
    print(f"  R-squared:           {test_metrics['R2']:.6f}")
    print()
    print("In-sample fit:")
    print(f"  R-squared:           {train_metrics['R2']:.6f}")
    print(f"  RMSE:                {train_metrics['RMSE']:.6f}")
    print()
    print("TimeSeriesSplit (5 folds, out-of-sample):")
    print(f"  Mean R-squared:      {np.mean(fold_r2):.6f}")
    print(f"  Mean MAE:            {np.mean(fold_mae):.6f}")
    print(f"  Fold R-squared:      {[round(v, 4) for v in fold_r2]}")
    print()
    print("Beta comparison (standalone, does not call RiskEngine):")
    print(f"  sklearn LinearRegression slope:     {slope:.6f}")
    print(f"  QuantLab-style Cov/Var beta:        {beta_ql_style:.6f}")
    print(f"  Absolute difference:                {abs(slope - beta_ql_style):.6e}")
    print(
        "  Note: on a single aligned, complete sample the OLS slope equals "
        "Cov/Var; differences arise only from alignment, missing-value handling, "
        "or degrees-of-freedom conventions.  QuantLab's RiskEngine beta is NOT "
        "called or modified by this example."
    )
    print()
    print("Residuals (out-of-sample):")
    residuals = y_test - y_test_pred
    print(f"  Mean residual:       {float(residuals.mean()):.6e}")
    print(f"  Std residual:        {float(residuals.std()):.6f}")
    print()
    print("Interpretation:")
    print("  - The slope measures the asset's average sensitivity to the benchmark.")
    print("  - The intercept is the average excess return not explained by the benchmark.")
    print("  - R-squared is the fraction of out-of-sample variance explained; it is")
    print("    not, by itself, evidence of trading profitability.")
    print()

    # ------------------------------------------------------------------
    # Visualizations.
    # ------------------------------------------------------------------
    # 1) Actual vs predicted (out-of-sample).
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(y_test, y_test_pred, color="steelblue", alpha=0.6, edgecolor="k")
    lo = min(float(y_test.min()), float(y_test_pred.min()))
    hi = max(float(y_test.max()), float(y_test_pred.max()))
    ax.plot([lo, hi], [lo, hi], color="darkred", linestyle="--", label="Ideal (y = x)")
    ax.set_xlabel("Actual asset return")
    ax.set_ylabel("Predicted asset return")
    ax.set_title("Linear Regression — Actual vs Predicted (out-of-sample)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_linear_regression_actual_vs_predicted.png"))

    # 2) Regression relationship on training data with fitted line.
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(X_train, y_train, color="steelblue", alpha=0.5, label="Training observations")
    x_line = np.linspace(X_train.min(), X_train.max(), 200).reshape(-1, 1)
    ax.plot(x_line, model.predict(x_line), color="darkorange", linewidth=2, label="Fitted line")
    ax.set_xlabel("Benchmark return")
    ax.set_ylabel("Asset return")
    ax.set_title("Linear Regression — Asset vs Benchmark (training data)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_linear_regression_fit_line.png"))

    # 3) Residual analysis: residuals vs predicted and residual histogram.
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].scatter(y_test_pred, residuals, color="steelblue", alpha=0.6, edgecolor="k")
    axes[0].axhline(0, color="darkred", linestyle="--")
    axes[0].set_xlabel("Predicted return")
    axes[0].set_ylabel("Residual (actual - predicted)")
    axes[0].set_title("Residuals vs Predicted")
    axes[0].grid(True, alpha=0.3)
    axes[1].hist(residuals, bins=30, color="steelblue", edgecolor="k", alpha=0.8)
    axes[1].axvline(residuals.mean(), color="darkred", linestyle="--", label="Mean")
    axes[1].set_xlabel("Residual")
    axes[1].set_ylabel("Frequency")
    axes[1].set_title("Residual Distribution")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.suptitle("Linear Regression — Residual Analysis (out-of-sample)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    print("Saved:", _save_fig(fig, "sklearn_linear_regression_residuals.png"))

    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()
