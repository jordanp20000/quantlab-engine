"""Standalone walk-forward time-series validation example.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
1. Synthetic financial time-series generation.
2. Chronological feature construction using only past information.
3. Multiple prediction horizons (1, 5, 10, 20 observations ahead).
4. Expanding-window validation.
5. Rolling-window validation.
6. Gap-aware evaluation.
7. Linear Regression vs Random Forest comparison.
8. Mean and persistence baselines.
9. Fold-by-fold metrics.
10. Performance stability analysis.

The example does not claim profitability and does not implement a backtest.
All results are based on deterministic synthetic data and are not evidence of
real-world predictive performance.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

from validation import (
    make_target,
    validate_model,
)

SEED = 42
N_PERIODS = 600
HORIZONS = [1, 5, 10, 20]
TEST_SIZE = 40
GAP = 0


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


def generate_data(n_periods: int = N_PERIODS, seed: int = SEED) -> pd.Series:
    """Deterministic synthetic returns with a slowly varying mean and vol."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2022-01-03", periods=n_periods)
    # Slowly time-varying mean (regime-like drift).
    drift = 0.0003 * np.sin(np.linspace(0, 3 * np.pi, n_periods))
    vol = 0.01 + 0.006 * np.sin(np.linspace(0, 2 * np.pi, n_periods))
    returns = drift + vol * rng.standard_normal(n_periods)
    return pd.Series(returns, index=dates)


def build_features(returns: pd.Series) -> pd.DataFrame:
    """Leak-proof features using only information available at time t.

    Features: lagged returns and rolling statistics computed with
    ``min_periods`` so that early observations are handled gracefully.  No
    same-period or future information enters the features.
    """
    feat = pd.DataFrame(index=returns.index)
    feat["lag1"] = returns.shift(1)
    feat["lag2"] = returns.shift(2)
    feat["lag5"] = returns.shift(5)
    feat["lag10"] = returns.shift(10)
    feat["roll_mean5"] = returns.rolling(window=5, min_periods=1).mean()
    feat["roll_std5"] = returns.rolling(window=5, min_periods=1).std()
    feat["roll_mean20"] = returns.rolling(window=20, min_periods=1).mean()
    feat["roll_std20"] = returns.rolling(window=20, min_periods=1).std()
    feat = feat.replace([np.inf, -np.inf], np.nan)
    return feat
def run_horizon_analysis(returns: pd.Series, horizon: int) -> dict:
    """Run expanding + rolling validation for LR and RF at one horizon."""
    feat = build_features(returns)
    feature_cols = list(feat.columns)
    X_all = feat[feature_cols].to_numpy()
    y_all = make_target(returns.to_numpy(), horizon)

    # Align X and y: drop rows where target is NaN (trailing horizon entries).
    valid = np.isfinite(y_all)
    X = X_all[valid]
    y = y_all[valid]

    # Drop any rows with non-finite features (e.g. early rolling-window NaNs),
    # keeping X and y aligned so no future information leaks in.
    finite_rows = np.all(np.isfinite(X), axis=1)
    X = X[finite_rows]
    y = y[finite_rows]

    models = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(
            n_estimators=200, max_depth=5, min_samples_leaf=5,
            random_state=SEED, n_jobs=1,
        ),
    }

    results = {}
    for name, model in models.items():
        # Expanding-window validation.
        exp = validate_model(
            model, X, y, method="expanding", horizon=horizon,
            gap=horizon, test_size=TEST_SIZE,
        )
        # Rolling-window validation.
        roll = validate_model(
            model, X, y, method="rolling", horizon=horizon,
            train_size=max(100, len(X) // 4), test_size=TEST_SIZE, gap=horizon,
        )
        results[name] = {"expanding": exp, "rolling": roll}
    return {
        "horizon": horizon,
        "n_obs": len(X),
        "results": results,
        "X": X,
        "y": y,
    }


def print_fold_summary(analysis: dict) -> None:
    """Print fold-by-fold metrics for one horizon."""
    horizon = analysis["horizon"]
    print(f"\n{'='*70}")
    print(f"Horizon: {horizon} observation(s) ahead  |  observations: {analysis['n_obs']}")
    print(f"{'='*70}")
    for model_name, methods in analysis["results"].items():
        print(f"\n--- {model_name} ---")
        for method_name in ("expanding", "rolling"):
            res = methods[method_name]
            print(f"  {method_name.capitalize()} window ({res.n_folds} folds):")
            print(f"    Mean R2:     {res.mean_metrics['R2']:.4f}  "
                  f"(std {res.std_metrics['R2']:.4f})")
            print(f"    Mean RMSE:   {res.mean_metrics['RMSE']:.6f}  "
                  f"(std {res.std_metrics['RMSE']:.6f})")
            print(f"    Mean MAE:    {res.mean_metrics['MAE']:.6f}")
            print(f"    Directional acc: {res.mean_metrics['directional_accuracy']:.4f}")
            # Baselines.
            bm = res.baseline_mean_metrics
            print(f"    Baseline MAE (mean/persist): "
                  f"{bm.get('mean_MAE', float('nan')):.6f} / "
                  f"{bm.get('persistence_MAE', float('nan')):.6f}")
            for w in res.warnings:
                print(f"    [!] {w}")

def plot_method_comparison(all_analyses: list[dict]) -> None:
    """Rolling vs expanding validation performance across horizons."""
    horizons = [a["horizon"] for a in all_analyses]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for model_name in ("Linear Regression", "Random Forest"):
        exp_r2 = []
        roll_r2 = []
        for a in all_analyses:
            exp_r2.append(a["results"][model_name]["expanding"].mean_metrics["R2"])
            roll_r2.append(a["results"][model_name]["rolling"].mean_metrics["R2"])
        axes[0].plot(horizons, exp_r2, marker="o", label=f"{model_name} (expanding)")
        axes[1].plot(horizons, roll_r2, marker="s", label=f"{model_name} (rolling)")
    axes[0].axhline(0, color="gray", linestyle="--", linewidth=1)
    axes[0].set_xlabel("Forecast horizon (observations ahead)")
    axes[0].set_ylabel("Mean out-of-sample R-squared")
    axes[0].set_title("Expanding-Window R-squared vs Horizon")
    axes[0].set_xticks(horizons)
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)
    axes[1].axhline(0, color="gray", linestyle="--", linewidth=1)
    axes[1].set_xlabel("Forecast horizon (observations ahead)")
    axes[1].set_ylabel("Mean out-of-sample R-squared")
    axes[1].set_title("Rolling-Window R-squared vs Horizon")
    axes[1].set_xticks(horizons)
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.suptitle("Walk-Forward: Expanding vs Rolling Validation", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    print("Saved:", _save_fig(fig, "sklearn_walk_forward_method_comparison.png"))


def plot_fold_performance(all_analyses: list[dict]) -> None:
    """Out-of-sample R-squared per fold for each model/method/horizon."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    axes = axes.ravel()
    for ax, horizon in zip(axes, [a["horizon"] for a in all_analyses], strict=False):
        analysis = next(a for a in all_analyses if a["horizon"] == horizon)
        x = []
        y_vals = []
        labels = []
        for model_name in ("Linear Regression", "Random Forest"):
            for method_name in ("expanding", "rolling"):
                res = analysis["results"][model_name][method_name]
                for fold in res.folds:
                    x.append(f"{model_name[:3]}/{method_name[:1]}/f{fold.fold}")
                    y_vals.append(fold.metrics["R2"])
                    labels.append(f"{model_name} {method_name}")
        ax.bar(range(len(x)), y_vals, color="steelblue", edgecolor="k")
        ax.axhline(0, color="darkred", linestyle="--", linewidth=1)
        ax.set_xticks(range(len(x)))
        ax.set_xticklabels(x, rotation=45, ha="right", fontsize=7)
        ax.set_ylabel("Out-of-sample R-squared")
        ax.set_title(f"Horizon = {horizon} — Fold-by-Fold R-squared")
        ax.grid(True, axis="y", alpha=0.3)
    fig.suptitle("Walk-Forward: Fold-Level Performance by Horizon", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    print("Saved:", _save_fig(fig, "sklearn_walk_forward_fold_performance.png"))


def plot_actual_vs_predicted(all_analyses: list[dict]) -> None:
    """Actual vs predicted for the final fold of each horizon/model."""
    horizons = [a["horizon"] for a in all_analyses]
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    axes = axes.ravel()
    for ax, horizon in zip(axes, horizons, strict=False):
        analysis = next(a for a in all_analyses if a["horizon"] == horizon)
        # Use the last expanding fold of Linear Regression.
        res = analysis["results"]["Linear Regression"]["expanding"]
        if not res.folds:
            continue
        last = res.folds[-1]
        y_true = last.y_test[np.isfinite(last.y_test)]
        y_pred = last.y_pred[np.isfinite(last.y_test)]
        ax.scatter(y_true, y_pred, color="steelblue", alpha=0.6, edgecolor="k")
        lo = min(float(y_true.min()), float(y_pred.min()))
        hi = max(float(y_true.max()), float(y_pred.max()))
        ax.plot([lo, hi], [lo, hi], color="darkred", linestyle="--", label="y = x")
        ax.set_xlabel("Actual return")
        ax.set_ylabel("Predicted return")
        ax.set_title(f"Horizon {horizon} — Actual vs Predicted (last expanding fold)")
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)
    fig.suptitle("Walk-Forward: Actual vs Predicted (Linear Regression)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    print("Saved:", _save_fig(fig, "sklearn_walk_forward_actual_vs_predicted.png"))


def plot_horizon_stability(all_analyses: list[dict]) -> None:
    """Mean and std of out-of-sample RMSE across horizons (stability)."""
    horizons = [a["horizon"] for a in all_analyses]
    fig, ax = plt.subplots(figsize=(10, 5))
    for model_name in ("Linear Regression", "Random Forest"):
        means = []
        stds = []
        for a in all_analyses:
            res = a["results"][model_name]["expanding"]
            means.append(res.mean_metrics["RMSE"])
            stds.append(res.std_metrics["RMSE"])
        ax.errorbar(horizons, means, yerr=stds, marker="o",
                    label=model_name, capsize=4)
    ax.set_xlabel("Forecast horizon (observations ahead)")
    ax.set_ylabel("Out-of-sample RMSE (mean ± std across folds)")
    ax.set_title("Walk-Forward: RMSE Stability Across Horizons")
    ax.set_xticks(horizons)
    ax.legend()
    ax.grid(True, alpha=0.3)
    # rect: Tuple[float, float, float, float] = (0, 0, 1, 1)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_walk_forward_horizon_stability.png"))

def main() -> None:
    returns = generate_data()
    all_analyses = [run_horizon_analysis(returns, h) for h in HORIZONS]

    print("=" * 70)
    print("Walk-Forward Time-Series Validation")
    print("=" * 70)
    print(f"Observations:        {len(returns)}")
    print(f"Horizons:            {HORIZONS}")
    print(f"Test window size:    {TEST_SIZE}")
    print(f"Gap:                 {GAP} observations")
    print(f"Random seed:         {SEED}")
    print()
    print("Interpretation notes:")
    print("  - Features use only information available at time t (lagged returns,")
    print("    rolling statistics).  No future information enters the features.")
    print("  - Target at time t is the return horizon steps ahead (t + horizon).")
    print("  - Expanding window: training prefix grows; rolling window: fixed-length")
    print("    training window advances.  Both preserve chronological ordering.")
    print("  - A gap of 0 means the test window starts immediately after training.")
    print("  - R-squared and other metrics describe fit quality only; they are not")
    print("    evidence of trading profitability.")
    print()

    for analysis in all_analyses:
        print_fold_summary(analysis)

    print()
    print("Stability summary (expanding window, mean R-squared by horizon):")
    for analysis in all_analyses:
        h = analysis["horizon"]
        for model_name in ("Linear Regression", "Random Forest"):
            res = analysis["results"][model_name]["expanding"]
            print(f"  Horizon {h:3d} | {model_name:<18} "
                  f"R2 = {res.mean_metrics['R2']:7.4f}  "
                  f"(std {res.std_metrics['R2']:.4f}, "
                  f"{res.n_folds} folds)")

    print()
    print("Interpretation:")
    print("  - Performance generally deteriorates as the forecast horizon grows,")
    print("    reflecting the increasing difficulty of predicting further ahead.")
    print("  - Comparing expanding vs rolling windows shows whether model performance")
    print("    depends on the amount of history available (expanding) or is stable")
    print("    across different historical periods (rolling).")
    print("  - Large fold-to-fold standard deviation indicates an unstable model.")
    print("  - Models performing worse than the mean/persistence baseline have no")
    print("    predictive value over a naive forecast.")
    print("  - These results are based on synthetic data and are not evidence of")
    print("    real-world predictive performance or trading profitability.")
    print()

    # Visualizations.
    plot_method_comparison(all_analyses)
    plot_fold_performance(all_analyses)
    plot_actual_vs_predicted(all_analyses)
    plot_horizon_stability(all_analyses)
    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()

