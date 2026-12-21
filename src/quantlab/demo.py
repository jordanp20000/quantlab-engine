"""Deterministic local demo for QuantLab.

Creates a synthetic OHLCV CSV and runs the main analysis, evidence checks,
overfit checks, and a bootstrap simulation into one output directory.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def build_sample_ohlcv() -> pd.DataFrame:
    """Return deterministic synthetic OHLCV data for the demo."""
    rng = np.random.default_rng(42)
    n = 260
    returns = rng.normal(0.0004, 0.01, n)
    close = 100.0 * np.cumprod(1.0 + returns)
    open_ = np.concatenate(([100.0], close[:-1]))
    high = np.maximum(open_, close) * (1.0 + rng.uniform(0.0, 0.004, n))
    low = np.minimum(open_, close) * (1.0 - rng.uniform(0.0, 0.004, n))
    volume = rng.integers(1_000, 10_000, n)
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=n, freq="B"),
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        }
    )


def demo_steps(sample_path: Path) -> list[tuple[str, list[str]]]:
    """Return the labelled commands that make up the demo."""
    return [
        ("Main analysis", ["--csv", str(sample_path)]),
        (
            "Evidence",
            ["evidence", str(sample_path), "--column", "close", "--bootstrap", "100"],
        ),
        (
            "Overfit checks",
            ["overfit", str(sample_path), "--column", "close", "--trials", "10"],
        ),
        (
            "Bootstrap simulation",
            [
                "simulate",
                str(sample_path),
                "--method",
                "bootstrap",
                "--weights",
                "1.0",
                "--scenarios",
                "200",
                "--horizon",
                "20",
                "--block-size",
                "5",
                "--seed",
                "42",
            ],
        ),
    ]


def run_demo(output_dir: str | Path, *, open_report: bool = False) -> int:
    """Run the full demo into *output_dir* and return an exit code."""
    from app import main, open_in_browser

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sample_path = output_dir / "sample_ohlcv.csv"
    build_sample_ohlcv().to_csv(sample_path, index=False)
    print(f"Sample data: {sample_path}")

    for label, arguments in demo_steps(sample_path):
        print(f"\n--- {label} ---")
        exit_code = main(
            [*arguments, "--output-dir", str(output_dir), "--dataset-name", "demo"]
        )
        if exit_code != 0:
            print(f"Demo step failed: {label}")
            return exit_code

    print("\n=== Demo artifacts ===")
    for path in (
        sample_path,
        output_dir / "demo_metrics.csv",
        output_dir / "demo_report.html",
        output_dir / "report.css",
        output_dir / "demo_findings.json",
        output_dir / "demo_predictive.json",
        output_dir / "demo_evidence.json",
        output_dir / "demo_overfitting.json",
        output_dir / "demo_simulation.json",
        output_dir / "plots",
    ):
        print(f"  - {path}")

    report_path = output_dir / "demo_report.html"
    if report_path.is_file():
        print(f"\nOpen the report in a browser:\n  {report_path}")
        if open_report:
            open_in_browser(report_path)

    return 0
