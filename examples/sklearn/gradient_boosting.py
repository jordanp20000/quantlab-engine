"""Standalone scikit-learn example: Gradient Boosting Regression for return prediction.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
- Nonlinear predictive modeling with sklearn.ensemble.GradientBoostingRegressor.
- Chronological train/test split and out-of-sample prediction error.
- Model complexity and overfitting: train vs test error as the number of
  boosting stages grows.
- Comparison against a simple baseline.

Gradient boosting vs random forests
-----------------------------------
A random forest builds many decision trees independently (on bootstrap samples
and random feature subsets) and averages their predictions — "bagging," which
mainly reduces variance.  Gradient boosting builds trees sequentially: each new
tree is fit to the residuals (errors) of the current ensemble, and the
ensemble is updated by adding a shrunken version of the new tree
(controlled by the learning rate).  Boosting can reduce both bias and
variance, but because later trees specifically target past errors, it is more
prone to overfitting the training data when the number of stages is too large
or the learning rate too high.

Improved prediction accuracy on historical data does not establish trading
profitability; transaction costs, slippage, regime shifts, and overfitting are
not modeled here.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import TimeSeriesSplit

SEED = 42
N_PERIODS = 1000
TEST_SIZE = 200


def _plots_dir() -> Path:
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
    """Deterministic synthetic returns with mild nonlinear structure."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2022-01-03", periods=n_periods)
    benchmark = rng.normal(loc=0.0005, scale=0.015, size=n_periods)
    regime = np.sin(np.linspace(0, 4 * np.pi, n_periods))
    noise = rng.normal(loc=0.0, scale=0.01, size=n_periods)
    asset = (
        0.0002
        + 1.0 * benchmark * (1.0 + 0.5 * regime)
        + 0.3 * np.roll(benchmark, 1)
        + noise
    )
    asset[0] = 0.0002 + noise[0]
    df = pd.DataFrame(
        {"date": dates, "benchmark": benchmark, "asset": asset}
    )
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    return df.set_index("date")


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Construct leak-proof features using only information available at time t.

    Target is the next-period return, so the model never sees the target when
    forming features.
    """
    ret = df["asset"]
    bench = df["benchmark"]
    feat = pd.DataFrame(index=df.index)
    feat["lag1"] = ret.shift(1)
    feat["lag2"] = ret.shift(2)
    feat["lag3"] = ret.shift(3)
    feat["lag5"] = ret.shift(5)
    feat["bench_lag1"] = bench.shift(1)
    feat["roll_mean5"] = ret.rolling(window=5).mean()
    feat["roll_std5"] = ret.rolling(window=5).std()
    feat["roll_mean20"] = ret.rolling(window=20).mean()
    feat["mom10"] = ret / ret.shift(10) - 1.0
    feat["target_next"] = ret.shift(-1)
    feat = feat.replace([np.inf, -np.inf], np.nan).dropna()
    return feat


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "MSE": float(mean_squared_error(y_true, y_pred)),
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "R2": float(r2_score(y_true, y_pred)),
    }
def main() -> None:
    df = generate_data()
    feat = build_features(df)

    feature_cols = [c for c in feat.columns if c != "target_next"]
    X = feat[feature_cols].to_numpy()
    y = feat["target_next"].to_numpy()

    # ------------------------------------------------------------------
    # Chronological train/test split (no shuffling).
    # ------------------------------------------------------------------
    split = len(feat) - TEST_SIZE
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]

    # ------------------------------------------------------------------
    # Simple baseline: predict the training mean.
    # ------------------------------------------------------------------
    baseline_mean = float(y_train.mean())
    baseline_pred_mean = np.full_like(y_test, baseline_mean, dtype=float)
    baseline_metrics = regression_metrics(y_test, baseline_pred_mean)

    # ------------------------------------------------------------------
    # Gradient boosting: fit on training data only.
    # ------------------------------------------------------------------
    gb = GradientBoostingRegressor(
        n_estimators=300,
        learning_rate=0.1,
        max_depth=3,
        min_samples_leaf=5,
        random_state=SEED,
    )
    gb.fit(X_train, y_train)

    y_train_pred = gb.predict(X_train)
    y_test_pred = gb.predict(X_test)
    train_metrics = regression_metrics(y_train, y_train_pred)
    test_metrics = regression_metrics(y_test, y_test_pred)

    # ------------------------------------------------------------------
    # Overfitting study: train vs test error vs number of boosting stages.
    # ------------------------------------------------------------------
    stage_values = [10, 50, 100, 200, 300]
    train_errors = []
    test_errors = []
    # Use staged_predict to get cumulative predictions efficiently.
    staged_train_errors = []
    staged_test_errors = []
    for pred in gb.staged_predict(X_train):
        staged_train_errors.append(mean_squared_error(y_train, pred))
    staged_test_preds = list(gb.staged_predict(X_test))
    for pred in staged_test_preds:
        staged_test_errors.append(mean_squared_error(y_test, pred))
    # Map stage_values (1-indexed count) to the staged arrays (0-indexed).
    for n_stages in stage_values:
        idx = n_stages - 1
        train_errors.append(staged_train_errors[idx])
        test_errors.append(staged_test_errors[idx])

    # ------------------------------------------------------------------
    # TimeSeriesSplit out-of-sample evaluation on the training fold.
    # ------------------------------------------------------------------
    tscv = TimeSeriesSplit(n_splits=5)
    fold_r2: list[float] = []
    fold_mae: list[float] = []
    for train_idx, test_idx in tscv.split(X_train):
        fold_model = GradientBoostingRegressor(
            n_estimators=200, learning_rate=0.1, max_depth=3,
            min_samples_leaf=5, random_state=SEED,
        )
        fold_model.fit(X_train[train_idx], y_train[train_idx])
        fold_pred = fold_model.predict(X_train[test_idx])
        fold_r2.append(r2_score(y_train[test_idx], fold_pred))
        fold_mae.append(mean_absolute_error(y_train[test_idx], fold_pred))

    # ------------------------------------------------------------------
    # Comparison with a random forest (bagging) on the same split.
    # ------------------------------------------------------------------
    rf = RandomForestRegressor(
        n_estimators=300, max_depth=6, min_samples_leaf=5,
        random_state=SEED, n_jobs=1,
    )
    rf.fit(X_train, y_train)
    rf_test_pred = rf.predict(X_test)
    rf_test_metrics = regression_metrics(y_test, rf_test_pred)

    # ------------------------------------------------------------------
    # Print results.
    # ------------------------------------------------------------------
    print("=" * 70)
    print("Gradient Boosting Regression: next-period return prediction")
    print("=" * 70)
    print(f"Observations:        {len(feat)}")
    print(f"Train observations:  {len(y_train)}  | Test observations: {len(y_test)}")
    print(f"Features:            {len(feature_cols)}")
    print(f"Random seed:         {SEED}")
    print()
    print("Out-of-sample holdout (chronological):")
    print(f"  Gradient Boosting MAE:   {test_metrics['MAE']:.6f}")
    print(f"  Gradient Boosting MSE:   {test_metrics['MSE']:.6f}")
    print(f"  Gradient Boosting RMSE:  {test_metrics['RMSE']:.6f}")
    print(f"  Gradient Boosting R2:    {test_metrics['R2']:.6f}")
    print()
    print("Comparison (out-of-sample):")
    print(f"  Random Forest   MAE: {rf_test_metrics['MAE']:.6f}  "
          f"R2: {rf_test_metrics['R2']:.6f}")
    print(f"  Mean baseline   MAE: {baseline_metrics['MAE']:.6f}  "
          f"R2: {baseline_metrics['R2']:.6f}")
    print()
    print("In-sample fit:")
    print(f"  R2:                  {train_metrics['R2']:.6f}")
    print(f"  RMSE:                {train_metrics['RMSE']:.6f}")
    print()
    print("TimeSeriesSplit (5 folds, out-of-sample):")
    print(f"  Mean R-squared:      {np.mean(fold_r2):.6f}")
    print(f"  Mean MAE:            {np.mean(fold_mae):.6f}")
    print(f"  Fold R-squared:      {[round(v, 4) for v in fold_r2]}")
    print()
    print("Overfitting study (MSE vs number of boosting stages):")
    for n_stages, tr_err, te_err in zip(stage_values, train_errors, test_errors, strict=False):
        print(f"  stages={n_stages:<4} train MSE={tr_err:.6e}  test MSE={te_err:.6e}")
    print()

    print("Interpretation:")
    print("  - Gradient boosting builds trees sequentially, with each tree fit to the")
    print("    residuals of the current ensemble; random forests build trees")
    print("    independently and average them (bagging).")
    print("  - Boosting can reduce bias and variance, but later trees target past")
    print("    errors, so too many stages or too high a learning rate overfits the")
    print("    training data (train error keeps falling while test error rises).")
    print("  - The gap between in-sample and out-of-sample R-squared indicates the")
    print("    degree of overfitting.")
    print("  - Prediction accuracy is fit quality only; it is not evidence of trading")
    print("    profitability.")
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
    ax.set_xlabel("Actual next-period return")
    ax.set_ylabel("Predicted next-period return")
    ax.set_title("Gradient Boosting — Actual vs Predicted (out-of-sample)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_gradient_boosting_actual_vs_predicted.png"))

    # 2) Overfitting: train vs test MSE vs boosting stages.
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(stage_values, train_errors, marker="o", color="steelblue", label="Train MSE")
    ax.plot(stage_values, test_errors, marker="o", color="darkorange", label="Test MSE")
    ax.set_xlabel("Number of boosting stages (n_estimators)")
    ax.set_ylabel("Mean squared error")
    ax.set_title("Gradient Boosting — Train vs Test Error vs Complexity")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_gradient_boosting_overfitting.png"))

    # 3) Model comparison: out-of-sample MAE/RMSE.
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    models = ["Gradient Boosting", "Random Forest", "Mean baseline"]
    mae_vals = [test_metrics["MAE"], rf_test_metrics["MAE"], baseline_metrics["MAE"]]
    rmse_vals = [test_metrics["RMSE"], rf_test_metrics["RMSE"], baseline_metrics["RMSE"]]
    axes[0].bar(models, mae_vals, color=["steelblue", "darkorange", "gray"], edgecolor="k")
    axes[0].set_ylabel("MAE")
    axes[0].set_title("Out-of-sample MAE")
    axes[0].grid(True, axis="y", alpha=0.3)
    axes[1].bar(models, rmse_vals, color=["steelblue", "darkorange", "gray"], edgecolor="k")
    axes[1].set_ylabel("RMSE")
    axes[1].set_title("Out-of-sample RMSE")
    axes[1].grid(True, axis="y", alpha=0.3)
    fig.suptitle("Gradient Boosting vs Alternatives (out-of-sample)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    print("Saved:", _save_fig(fig, "sklearn_gradient_boosting_comparison.png"))

    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()
