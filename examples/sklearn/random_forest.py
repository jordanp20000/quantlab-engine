"""Standalone scikit-learn example: Random Forest Regression for return prediction.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
- Nonlinear predictive modeling of next-period asset returns.
- Feature construction using only past information (no future leakage).
- Feature importance from an ensemble of decision trees.
- Chronological train/test split and out-of-sample prediction error.
- Comparison against a simple baseline.

How a random forest works
-------------------------
A decision tree recursively splits the feature space to reduce impurity
(e.g., mean squared error in a regression tree).  A single tree tends to
overfit the training data.  A random forest combines many trees, each trained
on a bootstrap sample of the rows and a random subset of the features at each
split, and averages their predictions.  Averaging decorrelated trees reduces
variance without materially increasing bias, which is why forests often
generalize better than individual trees.

Feature importance is computed as the total impurity reduction attributed to
each feature, averaged across all trees.  It measures predictive usefulness,
*not* causation: a highly correlated proxy can receive high importance even
when it has no causal effect, and economically meaningful features can be
underweighted when substitutes are present.  Impurity-based importance is also
known to be biased toward features with many distinct values or continuous
features.

Predictive performance can deteriorate in changing market conditions because
the forest learns the joint distribution of features and target observed in
the training period; if return-generating dynamics shift (regime change), the
learned splits may no longer apply.  This example uses only lagged and rolling
features computed from past returns, so no future information enters the
features, but it does not promise out-of-sample profitability.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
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

    Every feature is a function of returns up to and including period t.  The
    prediction target is the return one period ahead (t + 1), so the model
    never sees the target when forming features.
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
    # Simple baselines: predict the training mean, and predict the most
    # recent observed return (persistence).
    # ------------------------------------------------------------------
    baseline_mean = float(y_train.mean())
    baseline_pred_mean = np.full_like(y_test, baseline_mean, dtype=float)
    baseline_pred_persist = X_test[:, feature_cols.index("lag1")]

    # ------------------------------------------------------------------
    # Random forest: fit on training data only.
    # ------------------------------------------------------------------
    model = RandomForestRegressor(
        n_estimators=300,
        max_depth=6,
        min_samples_leaf=5,
        random_state=SEED,
        n_jobs=1,
    )
    model.fit(X_train, y_train)

    y_train_pred = model.predict(X_train)
    y_test_pred = model.predict(X_test)
    train_metrics = regression_metrics(y_train, y_train_pred)
    test_metrics = regression_metrics(y_test, y_test_pred)
    baseline_mean_metrics = regression_metrics(y_test, baseline_pred_mean)
    baseline_persist_metrics = regression_metrics(y_test, baseline_pred_persist)

    # ------------------------------------------------------------------
    # TimeSeriesSplit out-of-sample evaluation on the training fold.
    # ------------------------------------------------------------------
    tscv = TimeSeriesSplit(n_splits=5)
    fold_r2: list[float] = []
    fold_mae: list[float] = []
    for train_idx, test_idx in tscv.split(X_train):
        fold_model = RandomForestRegressor(
            n_estimators=200, max_depth=6, min_samples_leaf=5,
            random_state=SEED, n_jobs=1,
        )
        fold_model.fit(X_train[train_idx], y_train[train_idx])
        fold_pred = fold_model.predict(X_train[test_idx])
        fold_r2.append(r2_score(y_train[test_idx], fold_pred))
        fold_mae.append(mean_absolute_error(y_train[test_idx], fold_pred))

    importances = model.feature_importances_
    importance_order = np.argsort(importances)[::-1]

    # ------------------------------------------------------------------
    # Print results.
    # ------------------------------------------------------------------
    print("=" * 70)
    print("Random Forest Regression: next-period return prediction")
    print("=" * 70)
    print(f"Observations:        {len(feat)}")
    print(f"Train observations:  {len(y_train)}  | Test observations: {len(y_test)}")
    print(f"Features:            {len(feature_cols)}")
    print(f"Random seed:         {SEED}")
    print()
    print("Out-of-sample holdout (chronological):")
    print(f"  Random Forest MAE:   {test_metrics['MAE']:.6f}")
    print(f"  Random Forest MSE:   {test_metrics['MSE']:.6f}")
    print(f"  Random Forest RMSE:  {test_metrics['RMSE']:.6f}")
    print(f"  Random Forest R2:    {test_metrics['R2']:.6f}")
    print()
    print("Simple baselines (out-of-sample):")
    print(f"  Mean baseline   MAE: {baseline_mean_metrics['MAE']:.6f}  "
          f"R2: {baseline_mean_metrics['R2']:.6f}")
    print(f"  Persistence      MAE: {baseline_persist_metrics['MAE']:.6f}  "
          f"R2: {baseline_persist_metrics['R2']:.6f}")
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
    print("Feature importance (impurity decrease, averaged over trees):")
    for rank, idx in enumerate(importance_order, start=1):
        print(f"  {rank:2d}. {feature_cols[idx]:<14} {importances[idx]:.4f}")
    print()
    print("Interpretation:")
    print("  - Each tree reduces impurity (MSE) by splitting on features; a forest")
    print("    averages many such trees trained on bootstrap samples and feature")
    print("    subsets, reducing variance relative to a single tree.")
    print("  - Feature importance reflects predictive usefulness in this sample, not")
    print("    causation, and impurity-based importance can be biased toward features")
    print("    with many distinct values.")
    print("  - Performance can deteriorate when market regimes change, because the")
    print("    forest learned the training-period feature/target relationship.")
    print("  - R-squared and MAE describe fit quality only; they are not evidence of")
    print("    trading profitability.")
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
    ax.set_title("Random Forest — Actual vs Predicted (out-of-sample)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_random_forest_actual_vs_predicted.png"))

    # 2) Feature importance bar chart.
    sorted_names = [feature_cols[i] for i in importance_order]
    sorted_imp = importances[importance_order]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(range(len(sorted_names)), sorted_imp, color="steelblue", edgecolor="k")
    ax.set_yticks(range(len(sorted_names)))
    ax.set_yticklabels(sorted_names)
    ax.invert_yaxis()
    ax.set_xlabel("Feature importance (impurity decrease)")
    ax.set_title("Random Forest — Feature Importance")
    ax.grid(True, axis="x", alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_random_forest_feature_importance.png"))

    # 3) Model vs baselines (bar chart of out-of-sample MAE/RMSE).
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    models = ["Random Forest", "Mean baseline", "Persistence"]
    mae_vals = [
        test_metrics["MAE"],
        baseline_mean_metrics["MAE"],
        baseline_persist_metrics["MAE"],
    ]
    rmse_vals = [
        test_metrics["RMSE"],
        baseline_mean_metrics["RMSE"],
        baseline_persist_metrics["RMSE"],
    ]
    axes[0].bar(models, mae_vals, color=["steelblue", "gray", "gray"], edgecolor="k")
    axes[0].set_ylabel("MAE")
    axes[0].set_title("Out-of-sample MAE")
    axes[0].grid(True, axis="y", alpha=0.3)
    axes[1].bar(models, rmse_vals, color=["steelblue", "gray", "gray"], edgecolor="k")
    axes[1].set_ylabel("RMSE")
    axes[1].set_title("Out-of-sample RMSE")
    axes[1].grid(True, axis="y", alpha=0.3)
    fig.suptitle("Random Forest vs Simple Baselines (out-of-sample)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    print("Saved:", _save_fig(fig, "sklearn_random_forest_baseline_comparison.png"))

    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()
