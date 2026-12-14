"""Standalone scikit-learn example: Principal Component Analysis (PCA) of asset returns.

Educational and research demonstration only. This file is NOT part of the
QuantLab production risk engine, does not import any production module, and
does not modify RiskEngine, RiskResult, run_all(), to_dict(), or summary().

Demonstrates
------------
- Feature standardization with StandardScaler.
- Principal components via sklearn.decomposition.PCA.
- Explained variance and cumulative explained variance.
- Dimensionality reduction (5 assets -> 2 components).
- Reconstruction / information-loss interpretation.
- A preprocessing+model Pipeline, with preprocessing fit on training data only.

Interpretation notes
--------------------
Principal components are directions of maximum variance in the standardized
feature space.  They are purely statistical constructs; they do not
automatically represent economic factors (e.g., "market", "value", "momentum")
and should not be interpreted as such without additional domain analysis.

To avoid look-ahead bias, the scaler and PCA are fit on the training window
only, then applied to held-out observations.  This example uses a chronological
train/test split (no shuffling) because the inputs are time-ordered returns.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42
N_PERIODS = 1000
TEST_SIZE = 200
N_ASSETS = 5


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
    n_periods: int = N_PERIODS, n_assets: int = N_ASSETS, seed: int = SEED
) -> pd.DataFrame:
    """Deterministic synthetic returns for several correlated assets."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start="2022-01-03", periods=n_periods)
    market = rng.normal(loc=0.0005, scale=0.015, size=n_periods)
    betas = rng.uniform(0.6, 1.4, size=n_assets)
    idio_vol = rng.uniform(0.008, 0.014, size=n_assets)
    data = {}
    for i in range(n_assets):
        data[f"asset_{i + 1}"] = (
            0.0001 + betas[i] * market + rng.normal(0.0, idio_vol[i], size=n_periods)
        )
    df = pd.DataFrame(data, index=dates)
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    return df
def reconstruction_error(X: np.ndarray, X_reconstructed: np.ndarray) -> float:
    """Mean squared reconstruction error per feature."""
    return float(np.mean((X - X_reconstructed) ** 2))


def main() -> None:
    df = generate_data()
    feature_cols = [c for c in df.columns if c.startswith("asset_")]
    X = df[feature_cols].to_numpy()

    # ------------------------------------------------------------------
    # Chronological train/test split (no shuffling).  PCA is unsupervised, so
    # there is no prediction target; the split is used to demonstrate that
    # preprocessing is fit on training data only and then applied to held-out
    # observations.
    # ------------------------------------------------------------------
    split = len(df) - TEST_SIZE
    X_train = X[:split]
    X_test = X[split:]

    # ------------------------------------------------------------------
    # Pipeline: standardize then run PCA.  The pipeline is fit on training
    # data only; held-out data is transformed with the fitted parameters.
    # ------------------------------------------------------------------
    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("pca", PCA(n_components=N_ASSETS, random_state=SEED)),
        ]
    )
    pipeline.fit(X_train)

    scaler = pipeline.named_steps["scaler"]
    pca = pipeline.named_steps["pca"]

    explained = pca.explained_variance_ratio_
    cumulative = np.cumsum(explained)

    # Transform held-out data using parameters fit on training data only.
    X_test_scaled = scaler.transform(X_test)
    X_test_pca = pca.transform(X_test_scaled)
    X_test_reconstructed = pca.inverse_transform(X_test_pca)
    X_test_reconstructed = scaler.inverse_transform(X_test_reconstructed)
    test_recon_error = reconstruction_error(X_test, X_test_reconstructed)

    # Train-side reconstruction for comparison (fit data).
    X_train_scaled = scaler.transform(X_train)
    X_train_pca = pca.transform(X_train_scaled)
    X_train_reconstructed = pca.inverse_transform(X_train_pca)
    X_train_reconstructed = scaler.inverse_transform(X_train_reconstructed)
    train_recon_error_full = reconstruction_error(X_train, X_train_reconstructed)

    # ------------------------------------------------------------------
    # Print results.
    # ------------------------------------------------------------------
    print("=" * 70)
    print("Principal Component Analysis of asset returns")
    print("=" * 70)
    print(f"Observations:        {len(df)}")
    print(f"Assets (features):   {N_ASSETS}")
    print(f"Train observations:  {len(X_train)}  | Test observations: {len(X_test)}")
    print(f"Random seed:         {SEED}")
    print()
    print("Explained variance ratio by component:")
    for i, ratio in enumerate(explained, start=1):
        print(f"  PC{i}: {ratio:.4f}  (cumulative: {cumulative[i - 1]:.4f})")
    print()
    print(f"Total variance explained by all {N_ASSETS} components: {cumulative[-1]:.4f}")
    print(f"Variance explained by first 2 components: {cumulative[1]:.4f}")
    print()
    print("Reconstruction (information-loss) interpretation:")
    print(f"  Train reconstruction MSE (all {N_ASSETS} PCs):  {train_recon_error_full:.6e}")
    print(f"  Test  reconstruction MSE (all {N_ASSETS} PCs):  {test_recon_error:.6e}")
    print(
        "  With all components the reconstruction is exact (up to floating point); "
        "dropping components discards the variance associated with those "
        "directions, which is the information-loss trade-off of dimensionality "
        "reduction."
    )
    print()
    print("First two principal components (loadings on standardized features):")
    for i in range(2):
        loadings = dict(zip(feature_cols, pca.components_[i], strict=False))
        print(f"  PC{i + 1}: " + ", ".join(f"{k}={v:+.3f}" for k, v in loadings.items()))
    print()
    print("Interpretation:")
    print("  - PC1 typically captures the common market factor because assets move")
    print("    together; later components capture idiosyncratic or orthogonal structure.")
    print("  - Standardization matters: without it, higher-volatility assets would")
    print("    dominate the components regardless of correlation structure.")
    print("  - Principal components are statistical constructs, not automatically")
    print("    economic factors.  Naming them requires domain evidence beyond variance.")
    print("  - Preprocessing (scaler) and PCA were fit on training data only; held-out")
    print("  - observations were transformed, never refit, preventing leakage.")
    print()

    # ------------------------------------------------------------------
    # Visualizations.
    # ------------------------------------------------------------------
    # 1) Scree plot: explained variance per component + cumulative.
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    components = np.arange(1, N_ASSETS + 1)
    axes[0].bar(components, explained, color="steelblue", edgecolor="k")
    axes[0].set_xlabel("Principal component")
    axes[0].set_ylabel("Explained variance ratio")
    axes[0].set_title("Explained Variance per Component (scree plot)")
    axes[0].set_xticks(components)
    axes[0].grid(True, axis="y", alpha=0.3)
    axes[1].plot(components, cumulative, marker="o", color="darkorange", label="Cumulative")
    axes[1].axhline(0.80, color="gray", linestyle="--", label="80% threshold")
    axes[1].set_xlabel("Number of components")
    axes[1].set_ylabel("Cumulative explained variance ratio")
    axes[1].set_title("Cumulative Explained Variance")
    axes[1].set_xticks(components)
    axes[1].set_ylim(0, 1.05)
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.suptitle("PCA — Explained Variance", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    print("Saved:", _save_fig(fig, "sklearn_pca_explained_variance.png"))

    # 2) First two principal components on held-out (test) data.
    fig, ax = plt.subplots(figsize=(8, 6))
    scatter = ax.scatter(X_test_pca[:, 0], X_test_pca[:, 1], c=np.arange(len(X_test_pca)),
                         cmap="viridis", alpha=0.7, edgecolor="k", s=30)
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.set_title("PCA — First Two Components (held-out test data)")
    ax.grid(True, alpha=0.3)
    fig.colorbar(scatter, ax=ax, label="Time index (later = right)")
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_pca_pc1_pc2_scatter.png"))

    # 3) Reconstruction error vs number of components.
    recon_errors = []
    for k in range(1, N_ASSETS + 1):
        pca_k = PCA(n_components=k, random_state=SEED)
        X_train_k_scaled = scaler.transform(X_train)
        X_train_k_pca = pca_k.fit_transform(X_train_k_scaled)
        X_train_k_recon = scaler.inverse_transform(pca_k.inverse_transform(X_train_k_pca))
        recon_errors.append(reconstruction_error(X_train, X_train_k_recon))
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(components, recon_errors, marker="o", color="steelblue")
    ax.set_xlabel("Number of components retained")
    ax.set_ylabel("Train reconstruction MSE")
    ax.set_title("PCA — Reconstruction Error vs Components Retained")
    ax.set_xticks(components)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    print("Saved:", _save_fig(fig, "sklearn_pca_reconstruction_error.png"))

    print()
    print("All plots saved to the repository-level ``plots/`` directory.")


if __name__ == "__main__":
    main()
