"""Standalone scikit-learn example: K-Means clustering of return observations.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
- Unsupervised clustering with sklearn.cluster.KMeans.
- Cluster assignments for training observations and subsequent held-out
  observations (assigned to already-fitted clusters).
- Cluster visualization and silhouette score.
- Why statistical clusters are not automatically genuine market regimes.

Methodology
-----------
Each observation is represented by a two-dimensional feature vector:
(rolling mean return, rolling volatility) computed over the preceding window.
These features summarize local return behavior.  The scaler and KMeans model
are fit on the chronological training period only; held-out observations are
then assigned to the existing clusters with ``KMeans.predict``.  No future
observations are used to determine the training clusters.

A statistical cluster groups observations that are close in feature space; it
does not establish a persistent economic market regime.  Regime claims would
require additional evidence (temporal persistence, out-of-sample stability,
economic interpretation) and an appropriately designed investment evaluation.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

SEED = 42
N_PERIODS = 1000
TEST_SIZE = 200
WINDOW = 20
K = 3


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
    """Deterministic synthetic returns with shifting volatility regimes."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2022-01-03", periods=n_periods)
    vol_regime = 0.01 + 0.01 * np.sin(np.linspace(0, 3 * np.pi, n_periods))
    returns = rng.normal(loc=0.0005, scale=vol_regime, size=n_periods)
    return pd.Series(returns, index=dates)


def build_features(returns: pd.Series, window: int = WINDOW) -> pd.DataFrame:
    """Feature vector per observation: (rolling mean return, rolling std).

    Rolling statistics use only past and current returns, so no future
    information enters the features.
    """
    feat = pd.DataFrame(index=returns.index)
    feat["rolling_mean"] = returns.rolling(window=window).mean()
    feat["rolling_std"] = returns.rolling(window=window).std()
    feat = feat.replace([np.inf, -np.inf], np.nan).dropna()
    return feat
def main() -> None:
    returns = generate_data()
    feat = build_features(returns)

    # ------------------------------------------------------------------
    # Chronological train/test split (no shuffling).  The model is fit on the
    # training period only; held-out observations are assigned to existing
    # clusters.
    # ------------------------------------------------------------------
    split = len(feat) - TEST_SIZE
    train_feat = feat.iloc[:split]
    test_feat = feat.iloc[split:]

    # ------------------------------------------------------------------
    # Standardize on training data only, then transform held-out data.
    # ------------------------------------------------------------------
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(train_feat)
    test_scaled = scaler.transform(test_feat)

    # ------------------------------------------------------------------
    # Fit KMeans on training data only.
    # ------------------------------------------------------------------
    kmeans = KMeans(n_clusters=K, n_init=10, random_state=SEED)
    train_labels = kmeans.fit_predict(train_scaled)
    test_labels = kmeans.predict(test_scaled)

    train_silhouette = silhouette_score(train_scaled, train_labels)

    # ------------------------------------------------------------------
    # Silhouette sweep over k (training data only) to show how k is chosen.
    # ------------------------------------------------------------------
    k_values = range(2, 7)
    silhouette_scores = []
    for k in k_values:
        km = KMeans(n_clusters=k, n_init=10, random_state=SEED)
        labels = km.fit_predict(train_scaled)
        silhouette_scores.append(silhouette_score(train_scaled, labels))
    best_k = int(k_values[int(np.argmax(silhouette_scores))])

    # ------------------------------------------------------------------
    # Cluster centers (mapped back to original feature scale for interpretation).
    # ------------------------------------------------------------------
    centers_scaled = kmeans.cluster_centers_
    centers_original = scaler.inverse_transform(centers_scaled)

    # ------------------------------------------------------------------
    # Print results.
    # ------------------------------------------------------------------
    print("=" * 70)
    print("K-Means clustering of return observations")
    print("=" * 70)
    print(f"Observations:        {len(feat)}")
    print(f"Train observations:  {len(train_feat)}  | Test observations: {len(test_feat)}")
    print(f"Feature window:      {WINDOW} periods")
    print(f"Clusters (k):        {K}  | Best k by silhouette: {best_k}")
    print(f"Random seed:         {SEED}")
    print()
    print(f"Silhouette score (train, k = {K}): {train_silhouette:.4f}")
    print("Silhouette sweep (train):")
    for k, s in zip(k_values, silhouette_scores, strict=False):
        print(f"  k={k}: {s:.4f}")
    print()
    print("Cluster centers (original scale: rolling_mean, rolling_std):")
    for i, (m, s) in enumerate(centers_original):
        print(f"  Cluster {i}: mean_return={m:+.6f}, volatility={s:.6f}")
    print()
    print("Cluster assignment counts:")
    print("  Train:", {int(c): int(v) for c, v in pd.Series(train_labels).value_counts().items()})
    print("  Test :", {int(c): int(v) for c, v in pd.Series(test_labels).value_counts().items()})
    print()
    print("Interpretation:")
    print("  - Each cluster groups observations with similar (rolling mean, rolling")
    print("    volatility), i.e. similar local return behavior.")
    print("  - Held-out (test) observations are assigned to clusters fit on training")
    print("    data only; no future observations influenced the training clusters.")
    print("  - A statistical cluster is not automatically a genuine market regime.")
    print("    Closeness in (mean, volatility) space does not imply a persistent")
    print("    economic regime, and cluster labels can change when the feature")
    print("    definition, window, or sample changes.")
    print("  - Silhouette score measures within-cluster cohesion vs between-cluster")
    print("    separation; it is a statistical diagnostic, not evidence of regime")
    print("    predictability or profitability.")
    print()

    # ------------------------------------------------------------------
    # Visualizations.
    # ------------------------------------------------------------------
    # 1) Silhouette score vs k.
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(list(k_values), silhouette_scores, marker="o", color="steelblue")
    ax.axvline(K, color="darkred", linestyle="--", label=f"Chosen k={K}")
    ax.set_xlabel("Number of clusters (k)")
    ax.set_ylabel("Silhouette score (train data)")
    ax.set_title("K-Means — Silhouette Score vs k")
    ax.set_xticks(list(k_values))
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_kmeans_silhouette_vs_k.png"))

    # 2) Feature space: rolling mean vs rolling std, colored by cluster.
    #    Train points use the fitted labels; test points use predicted labels.
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(
        train_feat["rolling_mean"], train_feat["rolling_std"],
        c=train_labels, cmap="tab10", alpha=0.6, edgecolor="k", s=25,
        label="Train (fitted)",
    )
    ax.scatter(
        test_feat["rolling_mean"], test_feat["rolling_std"],
        c=test_labels, cmap="tab10", alpha=0.9, edgecolor="k", s=40,
        marker="X", label="Test (assigned)",
    )
    centers_plot = scaler.inverse_transform(centers_scaled)
    ax.scatter(
        centers_plot[:, 0], centers_plot[:, 1],
        c=range(K), cmap="tab10", edgecolor="k", linewidth=1.5,
        s=200, marker="P", label="Cluster centers",
    )
    ax.set_xlabel("Rolling mean return (20 periods)")
    ax.set_ylabel("Rolling volatility (20 periods)")
    ax.set_title("K-Means — Clusters in Feature Space")
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_kmeans_feature_space.png"))

    # 3) Cluster assignments over time (train + test).
    fig, ax = plt.subplots(figsize=(12, 4))
    all_dates = feat.index
    all_labels = np.concatenate([train_labels, test_labels])
    ax.scatter(all_dates, all_labels, c=all_labels, cmap="tab10", alpha=0.7,
               edgecolor="k", s=15)
    ax.axvline(train_feat.index[-1], color="gray", linestyle="--",
               label="Train/test boundary")
    ax.set_xlabel("Date")
    ax.set_ylabel("Cluster label")
    ax.set_title("K-Means — Cluster Assignments Over Time")
    ax.set_yticks(range(K))
    ax.legend()
    ax.grid(True, alpha=0.3)
    fig.autofmt_xdate()
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_kmeans_assignments_over_time.png"))

    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()
