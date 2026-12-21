"""Bare local QuantLab application entry point.

This script provides a lightweight desktop-style workflow for importing a CSV,
running the project's analytics pipeline, calculating liquidity/risk metrics,
exporting reports and charts, and printing a concise summary to the console.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import webbrowser
from collections.abc import Sequence
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

import pandas as pd


def resolve_project_root(start_path: str | Path | None = None) -> Path:
    """Resolve the repository root by walking upward from a given path."""
    candidate = Path(start_path or __file__).resolve()
    if candidate.is_file():
        candidate = candidate.parent

    for path in [candidate, *candidate.parents]:
        if (path / "config.json").is_file() and (path / "src").is_dir():
            return path

    return candidate


ROOT = resolve_project_root(__file__)
SRC = ROOT / "src"
LOG_ROOT = ROOT if SRC.is_dir() else Path.cwd()
# Insert src into sys.path only when running the script directly
while str(SRC) in sys.path:
    sys.path.remove(str(SRC))
sys.path.insert(0, str(SRC))

for module_name in list(sys.modules):
    if module_name == "math_engine" or module_name.startswith("math_engine."):
        del sys.modules[module_name]


import logging

from core.analysis_planner import AnalysisPlanner
from core.config_loader import load_config
from core.data_inspector import DataInspector, to_datetime_lenient
from core.dataset_classifier import DatasetClassifier
from core.logging_utils import configure_logging
from core.pipeline import build_analysis_bundle
from math_engine import MathEngine
from math_engine.optimization import (
    mean_variance_optimization,
    minimum_variance_portfolio,
    sharpe_ratio_optimization,
)
from math_engine.overfitting import (
    deflated_sharpe_ratio,
    hansen_spa_test,
    probabilistic_sharpe_ratio,
    probability_of_backtest_overfitting,
    sharpe_ratio,
    white_reality_check,
)
from math_engine.probability_engine import ProbabilityEngine
from math_engine.risk_engine import RiskEngine
from math_engine.statistical_engine import StatisticalEngine
from metrics import (
    add_order_book_imbalance_column,
    add_returns_column,
    add_volume_imbalance_column,
    calculate_liquidity_score,
    calculate_rolling_spread,
    calculate_rolling_volatility,
    calculate_total_ask_liquidity,
    calculate_total_bid_liquidity,
    detect_market_regime,
)
from pandas_utils import as_series, scalar_float
from quantlab.simulation import (
    bootstrap_portfolio,
    historical_scenario,
    monte_carlo_portfolio,
    portfolio_stress_test,
)
from research import (
    AnomalyDetectionEngine,
    BacktestEngine,
    RecommendationEngine,
    ResearchReportGenerator,
    ScoringEngine,
    SignalEngine,
)
from research.predictive_validation import build_predictive_validation
from research.risk_analytics import build_risk_analytics
from time_series import TimeSeriesEngine
from upload import CSVUploader, UploadReport
from visualizations import plot_all_visualizations

CONFIG = load_config(ROOT / "config.json")
configure_logging(config=CONFIG, project_root=LOG_ROOT)

# Column candidates considered "price-like" when picking the series that
# returns/volatility are computed from. Dataset-agnostic: the first match
# present in the DataFrame wins, whatever the asset or filename.
_PRICE_COLUMN_CANDIDATES: tuple[str, ...] = (
    "close", "midpoint", "price", "adj_close", "closing_price",
    "settle", "settlement",
)


_DATETIME_NAMES = frozenset({
    "system_time", "timestamp", "datetime", "date", "time",
    "date_time", "period", "dt", "trade_date", "trade_time",
    "observation_date", "calendar_date",
})


def ensure_time_ordered(df: pd.DataFrame) -> pd.DataFrame:
    """Return *df* with rows ordered by its datetime column (if any).

    Rolling, returns, and autocorrelation calculations are order
    dependent, so time-series data must be chronological before
    analysis.  If a recognized datetime column exists and is not
    already in ascending order, the rows are stably sorted by it and a
    notice is printed.  Data without a datetime column - or already
    ordered data - is returned unchanged.
    """
    datetime_col = next((c for c in df.columns if c in _DATETIME_NAMES), None)
    if datetime_col is None:
        return df

    series = df[datetime_col]
    if series.dropna().is_monotonic_increasing:
        return df

    ordered = (
        df.sort_values(datetime_col, kind="mergesort", na_position="last")
        .reset_index(drop=True)
    )
    print(
        f"Note: rows were not in chronological order by '{datetime_col}'; "
        "they have been sorted before analysis."
    )
    return ordered


VERDICT_LEGEND = (
    "Verdicts: mean and serial-correlation findings are supported when "
    "q < 0.05 and the 95% interval excludes zero. Normality (Jarque-Bera) "
    "findings have no interval and are supported when q < 0.05. "
    "weak = one of two conditions holds; not supported = no condition holds; "
    "unclear = too few observations."
)


def open_in_browser(path: Path) -> None:
    """Open a local file in the default web browser, or say how to open it."""
    try:
        opened = webbrowser.open(Path(path).resolve().as_uri())
    except OSError:
        opened = False
    if not opened:
        print(f"Could not open a browser. Open this file yourself: {path}")


def load_csv(path: str | Path) -> pd.DataFrame:
    """Load a CSV file for analysis, parsing common datetime columns.

    The function scans the loaded columns for any name in the set of
    well-known datetime identifiers (``system_time``, ``timestamp``,
    ``datetime``, ``date``, …) and converts matches to ``datetime64``.
    This keeps the loader dataset-agnostic — it works with any CSV that
    uses a conventional datetime column name.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    df = pd.read_csv(path)
    for col in df.columns:
        if str(col).lower() in _DATETIME_NAMES:
            df[col] = to_datetime_lenient(as_series(df[col]), errors="coerce")
    return ensure_time_ordered(df)


def get_safe_value(obj: Any, attr: str, default: Any = None) -> Any:
    """Safely read an attribute from an object without raising AttributeError."""
    return getattr(obj, attr, default) if obj is not None else default


def build_analysis_summary(df: pd.DataFrame, dataset_name: str = "dataset") -> dict[str, Any]:
    """Create a structured summary of inspection, classification, and planning."""
    inspection = DataInspector(df).inspect()
    classification = DatasetClassifier(df).classify()
    plan = AnalysisPlanner(df, classification=classification, inspection=inspection).plan()
    return {
        "dataset_name": dataset_name,
        "inspection": inspection,
        "classification": classification,
        "plan": plan,
    }


def run_research_pipeline(
    df: pd.DataFrame, dataset_name: str = "dataset", full_mode: bool = False
) -> dict[str, Any]:
    """Run the analysis pipeline and return a serializable summary.

    The default workflow exposes the standard analysis results required by the
    README: statistics, risk, probability, and the main report output. The
    deeper research stack is opt-in via ``full_mode`` and includes signals,
    scoring, recommendations, anomaly detection, and time-series analysis.
    """
    bundle = build_analysis_bundle(df, dataset_name=dataset_name)
    stats_engine = StatisticalEngine(df, window=CONFIG["analysis"]["default_window"])
    stat_result = stats_engine.run_from_plan(bundle["plan"])

    _PRICE_COLUMN_CANDIDATES: tuple[str, ...] = (
        "close", "midpoint", "price", "adj_close", "closing_price",
        "settle", "settlement",
    )

    returns = pd.Series(dtype=float)
    price_col = next(
        (c for c in _PRICE_COLUMN_CANDIDATES if c in df.columns), None
    )
    if price_col is not None:
        returns = as_series(df[price_col]).pct_change().dropna()

    prob_engine = ProbabilityEngine(returns)
    prob_result = prob_engine.run_all()
    risk_engine = RiskEngine(returns)
    risk_result = risk_engine.run_all()
    predictive_result = build_predictive_validation(df)
    risk_analytics = build_risk_analytics(df, returns)

    math_engine = MathEngine(df, window=CONFIG["analysis"]["default_window"])
    math_engine_result = math_engine.run()

    score = None
    signals: list[Any] = []
    recommendations: list[Any] = []
    anomaly_result = None
    ts_result = None
    backtest_result = None

    if full_mode:
        signal_engine = SignalEngine(
            df=df,
            statistical_result=stat_result,
            probability_result=prob_result,
            risk_result=risk_result,
            time_series_result=None,
            math_engine_result=math_engine_result,
        )
        signals = signal_engine.run_all()

        score_engine = ScoringEngine(
            df=df,
            statistical_result=stat_result,
            probability_result=prob_result,
            risk_result=risk_result,
        )
        score = score_engine.run_all()

        rec_engine = RecommendationEngine(
            df=df,
            statistical_result=stat_result,
            probability_result=prob_result,
            risk_result=risk_result,
            score=score,
        )
        recommendations = rec_engine.run_all()

        anomaly_engine = AnomalyDetectionEngine(df)
        anomaly_result = anomaly_engine.run_all()

        ts_engine = TimeSeriesEngine(df, window=CONFIG["analysis"]["default_window"])
        ts_result = ts_engine.run()
        signal_engine.time_series_result = ts_result
        signals = signal_engine.run_all()

        price_col = next((c for c in _PRICE_COLUMN_CANDIDATES if c in df.columns), None)
        if price_col is not None:
            window_short = max(2, min(10, len(df) // 20))
            window_long = max(3, min(30, len(df) // 10))
            if window_short < window_long:
                try:
                    backtest_engine = BacktestEngine(initial_cash=10_000.0)
                    backtest_result = backtest_engine.run(
                        df,
                        fast_window=window_short,
                        slow_window=window_long,
                        price_col=price_col,
                    )
                except Exception:  # noqa: BLE001
                    backtest_result = None

    report_generator = ResearchReportGenerator(
        df=df,
        statistical_result=stat_result,
        probability_result=prob_result,
        risk_result=risk_result,
        score=score,
        signals=signals,
        recommendations=recommendations,
        time_series_result=ts_result,
        math_engine_result=math_engine_result,
        dataset_metadata=bundle["summary"],
        backtest_result=backtest_result,
        predictive_result=predictive_result,
        risk_analytics=risk_analytics,
    )

    return {
        "bundle": bundle,
        "stat_result": stat_result,
        "prob_result": prob_result,
        "risk_result": risk_result,
        "signals": signals,
        "score": score,
        "recommendations": recommendations,
        "anomaly_result": anomaly_result,
        "ts_result": ts_result,
        "backtest_result": backtest_result,
        "math_engine_result": math_engine_result,
        "predictive_result": predictive_result,
        "risk_analytics": risk_analytics,
        "report_html": report_generator.generate(),
    }


def compute_liquidity_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute a concise liquidity/risk summary from a DataFrame."""
    price_col = next(
        (c for c in _PRICE_COLUMN_CANDIDATES if c in df.columns), None
    )
    avg_price = (
        scalar_float(as_series(df[price_col]).mean())
        if price_col is not None else float("nan")
    )
    avg_spread = _finite_mean(df, "spread")
    liquidity_score = _finite_mean(df, "liquidity_score")
    volatility = (
        scalar_float(as_series(df["rolling_volatility"]).mean()) if "rolling_volatility" in df.columns else float("nan")
    )
    market_regime = (
        as_series(df["market_regime"]).iloc[-1] if "market_regime" in df.columns and not df.empty else None
    )
    var_series = as_series(df["returns"]) if "returns" in df.columns else pd.Series(dtype=float)
    return {
        "avg_price": avg_price,
        "avg_spread": avg_spread,
        "avg_liquidity_score": liquidity_score,
        "avg_rolling_volatility": volatility,
        "current_market_regime": market_regime,
        "returns_count": int(var_series.notna().sum()),
    }


def _finite_mean(df: pd.DataFrame, column: str) -> float | None:
    """Return a finite numeric mean, or None when no usable values exist."""
    if column not in df.columns:
        return None
    values = as_series(pd.to_numeric(as_series(df[column]), errors="coerce"))
    values = values.replace([float("inf"), float("-inf")], float("nan")).dropna()
    if values.empty:
        return None
    return scalar_float(values.mean())


def _unavailable_metric_reason(df: pd.DataFrame, metric: str) -> str:
    """Explain which measured inputs are missing for a market metric."""
    if metric == "avg_spread":
        if "spread" not in df.columns:
            return (
                "no measured 'spread' column was supplied; OHLCV prices are not "
                "used as a substitute"
            )
        return "the spread column has no finite numeric observations"

    required_groups = (
        ("spread", {"spread"}),
        ("bid depth", {f"bids_notional_{i}" for i in range(15)}),
        ("ask depth", {f"asks_notional_{i}" for i in range(15)}),
    )
    missing = [label for label, columns in required_groups if not columns.issubset(df.columns)]
    if missing:
        return (
            "requires measured spread and all 15 bid/ask notional depth levels; "
            f"missing {', '.join(missing)}"
        )
    return "liquidity inputs produced no finite numeric score observations"


def enrich_market_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of *df* with derived market-metric columns added.

    This wires the metric-adding convenience functions from
    :mod:`metrics` into the application pipeline. Every derived metric
    is **capability-gated**: it is only computed when the columns it
    needs are actually present, so order-book, OHLCV, and generic
    time-series datasets each get exactly the metrics they support and
    nothing raises on missing optional columns.

    Derived columns (when their inputs exist):

    * ``returns`` — needs a price-like column
    * ``volume_imbalance`` — needs ``buys``/``sells``
    * ``rolling_spread`` — needs ``spread``
    * ``rolling_volatility`` — needs a price-like column
    * ``total_bid_liquidity`` / ``total_ask_liquidity`` /
      ``order_book_imbalance`` — need the 15 bid/ask notional levels
    * ``liquidity_score`` — needs both liquidity totals and ``spread``
    * ``market_regime`` — needs ``liquidity_score`` and
      ``rolling_volatility``

    The input DataFrame is never modified, so the analysis engines
    always operate on the original uploaded columns — analysis results
    are unaffected by this enrichment.
    """
    enriched = df.copy()
    price_col = next(
        (c for c in _PRICE_COLUMN_CANDIDATES if c in enriched.columns), None
    )

    if price_col is not None:
        enriched = add_returns_column(enriched, price_col=price_col)
    if {"buys", "sells"}.issubset(enriched.columns):
        enriched = add_volume_imbalance_column(enriched)
    if "spread" in enriched.columns:
        enriched = calculate_rolling_spread(enriched)
    if price_col is not None:
        enriched = calculate_rolling_volatility(enriched, price_col=price_col)

    bid_levels = {f"bids_notional_{i}" for i in range(15)}
    ask_levels = {f"asks_notional_{i}" for i in range(15)}
    if bid_levels.issubset(enriched.columns) and ask_levels.issubset(enriched.columns):
        enriched = calculate_total_bid_liquidity(enriched)
        enriched = calculate_total_ask_liquidity(enriched)
        enriched = add_order_book_imbalance_column(enriched)
        if "spread" in enriched.columns:
            enriched = calculate_liquidity_score(enriched)
            if price_col is not None and "rolling_volatility" in enriched.columns:
                enriched = detect_market_regime(enriched)
    return enriched


def print_summary(
    df: pd.DataFrame,
    summary: dict[str, Any],
    research: dict[str, Any],
    metrics_df: pd.DataFrame | None = None,
) -> None:
    """Print a concise console summary for the user.

    ``metrics_df`` optionally provides an enriched frame (see
    :func:`enrich_market_metrics`) whose derived columns feed the
    liquidity/market snapshot. When omitted, the snapshot falls back to
    whatever derived columns are already present in ``df``.
    """
    print("\n=== QuantLab analysis complete ===")
    print(f"Rows: {len(df)} | Columns: {len(df.columns)}")
    print(f"Dataset type: {summary['classification'].dataset_type}")
    print(f"Confidence: {summary['classification'].confidence:.2%}")
    print(f"Planned engines: {', '.join(summary['plan'].engines)}")

    metrics_summary = compute_liquidity_metrics(
        df if metrics_df is None else metrics_df
    )
    metrics_frame = df if metrics_df is None else metrics_df
    print("\nLiquidity / market snapshot:")
    for key, value in metrics_summary.items():
        if value is None and key in {"avg_spread", "avg_liquidity_score"}:
            reason = _unavailable_metric_reason(metrics_frame, key)
            print(f"  - {key}: unavailable ({reason})")
        else:
            print(f"  - {key}: {value}")

    score = get_safe_value(research["score"], "overall_score", None)
    if score is not None:
        print(f"QuantLab score: {score:.1f}/100")

    risk_result = research["risk_result"]
    risk_drawdown = get_safe_value(risk_result, "max_drawdown", None)
    if risk_drawdown is not None:
        print(f"Max drawdown: {risk_drawdown:.4f}")

    prob_result = research["prob_result"]
    var_value = get_safe_value(prob_result, "var", None)
    cvar_value = get_safe_value(prob_result, "cvar", None)
    if var_value is not None and cvar_value is not None:
        print(f"VaR: {var_value:.6f} | CVaR: {cvar_value:.6f}")

    predictive_result = research.get("predictive_result")
    if predictive_result is not None and getattr(predictive_result, "n_predictions", 0):
        accuracy = getattr(predictive_result, "directional_accuracy", None)
        models = getattr(predictive_result, "models", {}) or {}
        model_name = getattr(predictive_result, "model", "Rolling mean return")
        model_metrics = models.get(model_name, {})
        benchmark_metrics = models.get("Random walk (zero forecast)", {})
        print("\nPredictive validation (walk-forward, out of sample):")
        print(f"  - predictions: {predictive_result.n_predictions}")
        if accuracy is not None:
            print(f"  - directional accuracy: {accuracy:.2%}")
        if model_metrics and benchmark_metrics:
            print(
                "  - RMSE vs random walk: "
                f"{model_metrics.get('rmse', float('nan')):.6f} vs "
                f"{benchmark_metrics.get('rmse', float('nan')):.6f}"
            )

    stat_result = research.get("stat_result")
    findings = getattr(stat_result, "findings", None) or []
    print("\nEvidence findings:")
    if findings:
        counts: dict[str, int] = {}
        for finding in findings:
            verdict = str(getattr(finding, "verdict", "unclear"))
            counts[verdict] = counts.get(verdict, 0) + 1
        order = ("supported", "weak", "not_supported", "unclear")
        counts_text = ", ".join(
            f"{verdict.replace('_', ' ')}: {counts.get(verdict, 0)}"
            for verdict in order
        )
        print(f"  - total: {len(findings)} ({counts_text})")
        print(f"  {VERDICT_LEGEND}")
        for finding in findings:
            verdict = str(getattr(finding, "verdict", "unclear")).replace("_", " ")
            print(
                f"  - [{verdict}] {getattr(finding, 'column', '')}: "
                f"{getattr(finding, 'claim', '')}"
            )
    else:
        print("  - none")


def print_upload_report(report: UploadReport) -> None:
    """Print a clear inspection summary for an uploaded dataset.

    This mirrors the user-facing workflow requirements: filename, rows,
    columns, memory usage, datetime information, numeric columns, missing
    values, duplicate rows, detected dataset type, classification
    confidence, and recommended analyses.
    """
    print("\n" + "=" * 70)
    print("QuantLab - CSV Upload Inspection")
    print("=" * 70)
    print(f"Filename:        {report.filename}")
    print(f"Rows:            {report.rows}")
    print(f"Columns:         {report.n_columns} ({', '.join(report.columns)})")
    print(f"Memory usage:    {report.memory_usage_human} ({report.memory_usage_bytes} bytes)")
    print(f"File size:       {report.file_size_human} ({report.file_size_bytes} bytes)")
    print(f"Upload timestamp: {report.upload_timestamp}")
    print(f"Processing time:  {report.processing_time_seconds:.3f}s")

    print("\nColumn data types:")
    for col, dtype in report.dtype_summary.items():
        print(f"  - {col}: {dtype}")

    if report.datetime_columns:
        print("\nDatetime information:")
        for col, freq in report.datetime_columns.items():
            info = report.datetime_info.get(col, {})
            print(
                f"  - {col}: frequency={freq} "
                f"(range {info.get('min')} -> {info.get('max')}, "
                f"parse errors={info.get('parse_errors', 0)})"
            )
    else:
        print("\nDatetime information: none detected")

    print(f"\nNumeric columns:   {', '.join(report.numeric_columns) or 'none'}")
    print(f"Categorical columns: {', '.join(report.categorical_columns) or 'none'}")

    if report.missing_values:
        print("\nMissing values:")
        for col, count in report.missing_values.items():
            print(f"  - {col}: {count}")
    else:
        print("\nMissing values: none")

    print(f"Duplicate rows:    {report.duplicate_rows}")

    if report.invalid_values:
        print("\nInvalid values:")
        for col, count in report.invalid_values.items():
            print(f"  - {col}: {count}")

    print("\n" + "-" * 70)
    print("Dataset classification")
    print("-" * 70)
    print(f"Detected dataset type:   {report.dataset_type}")
    print(f"Classification confidence: {report.confidence:.1%}")
    print(f"Matched columns:         {', '.join(report.matched_columns) or 'none'}")

    print("\nRecommended analyses (available):")
    if report.recommended_analyses:
        for engine in report.recommended_analyses:
            print(f"  - {engine}")
    else:
        print("  (no analyses available)")
    if report.pre_processing:
        print(f"\nPre-processing steps: {', '.join(report.pre_processing)}")

    if report.issues:
        print(f"\nValidation findings ({len(report.issues)}):")
        for issue in report.issues:
            print(f"  [{issue.severity.upper():7}] ({issue.category}) {issue.message}")

    status = (
        "SUPPORTED - ready for analysis"
        if report.is_supported
        else "NOT SUPPORTED - analysis cannot proceed"
    )
    print(f"\nStatus: {status}")
    print("=" * 70)


def export_outputs(
    df: pd.DataFrame, research: dict[str, Any], output_dir: Path, dataset_name: str
) -> list[Path]:
    """Export metrics CSV, plots, and HTML report to disk."""
    logger = logging.getLogger(__name__)
    output_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = output_dir / f"{dataset_name}_metrics.csv"
    report_path = output_dir / f"{dataset_name}_report.html"
    plots_dir = output_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    df.to_csv(metrics_path, index=False)

    try:
        plot_all_visualizations(df, plots_dir=str(plots_dir))
    except Exception:
        logger.warning("Plot generation failed for %s", dataset_name, exc_info=True)

    try:
        report_html = research.get("report_html", "") or ""
        if not report_html:
            raise ValueError("No report HTML generated")
        Path(report_path).write_text(report_html, encoding="utf-8")
    except Exception:  # noqa: BLE001
        fallback_html = (
            "<!DOCTYPE html><html><body>"
            f"<h1>{dataset_name} analysis export</h1>"
            f"<p>Metrics file: {metrics_path.name}</p>"
            f"<p>Plots directory: {plots_dir.name}</p>"
            "</body></html>"
        )
        Path(report_path).write_text(fallback_html, encoding="utf-8")

    css_path = output_dir / "report.css"
    try:
        if "report.css" in Path(report_path).read_text(encoding="utf-8"):
            css_path.write_text(ResearchReportGenerator._style_css(), encoding="utf-8")
    except Exception:  # noqa: BLE001
        css_path.write_text(ResearchReportGenerator._style_css(), encoding="utf-8")

    findings_path = output_dir / f"{dataset_name}_findings.json"
    stat_result = research.get("stat_result")
    findings = getattr(stat_result, "findings", None) or []
    findings_payload = {
        "dataset_name": dataset_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(findings),
        "findings": [finding.to_dict() for finding in findings],
    }
    findings_path.write_text(
        json.dumps(_json_safe(findings_payload), indent=2, sort_keys=True, allow_nan=False),
        encoding="utf-8",
    )

    paths = [metrics_path, report_path, plots_dir, css_path, findings_path]

    predictive_result = research.get("predictive_result")
    if predictive_result is not None and hasattr(predictive_result, "to_dict"):
        predictive_path = output_dir / f"{dataset_name}_predictive.json"
        predictive_payload = {
            "dataset_name": dataset_name,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "predictive_validation": predictive_result.to_dict(),
        }
        predictive_path.write_text(
            json.dumps(_json_safe(predictive_payload), indent=2, sort_keys=True, allow_nan=False),
            encoding="utf-8",
        )
        paths.append(predictive_path)

    return paths


def print_project_status(output_dir: str | Path = "quantlab_output") -> int:
    """Report installed package metadata and check the default output directory."""
    output_dir = Path(output_dir).resolve()
    checks_passed = True

    print("\n=== QuantLab project status ===")
    try:
        print(f"QuantLab version: {metadata.version('quantlab')}")
    except metadata.PackageNotFoundError:
        print("QuantLab version: not installed")
        checks_passed = False

    python_version = ".".join(str(part) for part in sys.version_info[:3])
    python_supported = sys.version_info >= (3, 10)
    print(f"Python version: {python_version} ({'supported' if python_supported else 'unsupported'})")
    checks_passed = checks_passed and python_supported

    dependencies = ("pandas", "numpy", "matplotlib", "scipy", "scikit-learn", "pandera")
    print("Dependencies:")
    for dependency in dependencies:
        try:
            version = metadata.version(dependency)
        except metadata.PackageNotFoundError:
            print(f"  {dependency}: missing")
            checks_passed = False
        else:
            print(f"  {dependency}: {version}")

    output_writable = False
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=output_dir):
            pass
        output_writable = True
    except OSError as error:
        print(f"Output directory: {output_dir} (not writable: {error})")
    else:
        print(f"Output directory: {output_dir} (writable)")
    checks_passed = checks_passed and output_writable

    print(f"Status: {'ready' if checks_passed else 'not ready'}")
    return 0 if checks_passed else 1


def print_quick_start() -> None:
    """Print the quickest local commands for first-time use."""
    print("\n=== QuantLab quick start ===")
    print("1. Check the application:")
    print("   quantlab-app status")
    print("\n2. Analyze a CSV:")
    print("   quantlab-app --csv C:\\path\\to\\data.csv --dataset-name mydata")
    print("\n3. Use the upload workflow:")
    print("   quantlab-app upload C:\\path\\to\\data.csv --dataset-name mydata")
    print("\n4. Use full research mode when supported:")
    print("   quantlab-app --csv C:\\path\\to\\data.csv --dataset-name mydata --full-mode")
    print("\n5. Run optimization:")
    print("   quantlab-app optimize C:\\path\\to\\asset_returns.csv --method minimum_variance")
    print("\n6. Run evidence checks:")
    print("   quantlab-app evidence C:\\path\\to\\data.csv")
    print("\n7. Run the repeatable demo:")
    print("   quantlab-app demo")
    print("\n8. Open the HTML report in a browser when a run finishes:")
    print("   quantlab-app --csv C:\\path\\to\\data.csv --open")


def _find_asset_returns(df: pd.DataFrame) -> pd.DataFrame:
    numeric = df.select_dtypes(include="number").copy()
    ignored = {"open", "high", "low", "close", "volume", "adj_close"}
    candidates = [column for column in numeric.columns if column not in ignored]
    if candidates:
        return numeric[candidates].dropna()

    price_col = next(
        (column for column in _PRICE_COLUMN_CANDIDATES if column in df.columns),
        None,
    )
    if price_col is None:
        raise ValueError(
            "No asset-return columns or recognized price column were found."
        )
    prices = pd.to_numeric(as_series(df[price_col]), errors="coerce").dropna()
    if len(prices) < 2:
        raise ValueError("At least two valid prices are required.")
    return pd.DataFrame({"portfolio": prices.pct_change().dropna()})


def run_optimize(args: argparse.Namespace) -> int:
    """Run portfolio optimization as a standalone application workflow."""
    try:
        df = load_csv(args.file)
        returns = _find_asset_returns(df)
        weight_bounds = (
            (float(args.min_weight), float(args.max_weight))
            if args.min_weight is not None and args.max_weight is not None
            else None
        )
        if args.method == "minimum_variance":
            result = minimum_variance_portfolio(
                returns,
                long_only=args.long_only,
                weight_bounds=weight_bounds,
                investment=float(args.investment),
            )
        elif args.method == "sharpe":
            result = sharpe_ratio_optimization(
                returns,
                risk_free_rate=float(args.risk_free_rate),
                long_only=args.long_only,
                weight_bounds=weight_bounds,
                investment=float(args.investment),
            )
        else:
            result = mean_variance_optimization(
                returns,
                target_return=(
                    float(args.target_return)
                    if args.target_return is not None
                    else None
                ),
                risk_free_rate=float(args.risk_free_rate),
                long_only=args.long_only,
                weight_bounds=weight_bounds,
                investment=float(args.investment),
            )
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}")
        return 1

    output = result.to_dict()
    print(f"\n=== QuantLab optimization: {args.method} ===")
    if result.value is None:
        print(output["interpretation"])
        for warning in result.warnings:
            print(f"Warning: {warning}")
        return 1

    weights = result.value["weights"]
    print("Weights:")
    for asset, weight in zip(returns.columns, weights, strict=False):
        print(f"  - {asset}: {weight:.8f}")
    print(f"Expected return: {result.value['return']:.8f}")
    print(f"Volatility: {result.value['volatility']:.8f}")
    print(f"Investment: {result.value['investment']:.8f}")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{_sanitize_dataset_name(args.dataset_name)}_optimization.json"
    json_path.write_text(
        json.dumps(output, indent=2, sort_keys=True, allow_nan=False),
        encoding="utf-8",
    )
    print(f"Exported: {json_path}")
    return 0


def run_stress(args: argparse.Namespace) -> int:
    """Run named additive stress scenarios for a standalone portfolio."""
    try:
        df = load_csv(args.file)
        returns = _find_asset_returns(df)
        if len(returns.columns) != len(args.weights):
            raise ValueError(
                "The number of weights must match the number of asset return columns."
            )
        scenarios: dict[str, dict[str, float]] = {}
        for item in args.scenario:
            name, shocks_text = item.split("=", 1)
            shocks: dict[str, float] = {}
            for shock in shocks_text.split(","):
                asset, value = shock.split(":", 1)
                shocks[asset.strip()] = float(value)
            scenarios[name.strip()] = shocks
        results = portfolio_stress_test(
            returns,
            [float(weight) for weight in args.weights],
            scenarios,
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Error: {exc}")
        return 1

    print("\n=== QuantLab stress test ===")
    rows = []
    for name, result in results.items():
        print(
            f"{name}: cumulative={result.cumulative_return:.8f}, "
            f"VaR={result.var:.8f}, CVaR={result.cvar:.8f}"
        )
        rows.append(
            {
                "scenario": name,
                "cumulative_return": result.cumulative_return,
                "volatility": result.volatility,
                "var": result.var,
                "cvar": result.cvar,
            }
        )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{_sanitize_dataset_name(args.dataset_name)}_stress.json"
    json_path.write_text(
        json.dumps({"scenarios": rows}, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    print(f"Exported: {json_path}")
    return 0


def _overfit_returns(df: pd.DataFrame, column: str) -> pd.Series:
    """Return a return series for one column, converting price-like columns."""
    series = pd.to_numeric(as_series(df[column]), errors="coerce")
    series = series.replace([float("inf"), float("-inf")], float("nan")).dropna()
    normalized = column.strip().lower()
    price_names = {
        "open", "high", "low", "close", "adj_close", "adj close",
        "price", "midpoint", "mid_price", "midprice", "settle",
        "settlement", "nav",
    }
    if normalized in price_names:
        return series.pct_change(fill_method=None).dropna()
    return series


def _json_safe(value: Any) -> Any:
    """Recursively replace non-finite numbers with ``None``."""
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def run_overfit(args: argparse.Namespace) -> int:
    """Run probabilistic and deflated Sharpe checks plus data-snooping tests."""
    try:
        df = load_csv(args.file)
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        if not numeric_cols:
            raise ValueError("No numeric columns found in the CSV file.")

        if args.variants:
            missing = [col for col in args.variants if col not in df.columns]
            if missing:
                raise ValueError(f"Unknown variant column(s): {missing}")
            variant_columns = list(args.variants)
        else:
            column = args.column
            if column is None:
                price_names = {
                    "close", "adj_close", "price", "midpoint", "mid_price",
                    "settle", "settlement", "nav",
                }
                column = next(
                    (col for col in numeric_cols if col.strip().lower() in price_names),
                    numeric_cols[0],
                )
            if column not in df.columns:
                raise ValueError(
                    f"Unknown column: {column}. "
                    f"Numeric columns: {', '.join(numeric_cols) or 'none'}"
                )
            variant_columns = [column]

        returns_by_column = {
            col: _overfit_returns(df, col) for col in variant_columns
        }
        primary = returns_by_column[variant_columns[0]]
        output: dict[str, Any] = {
            "file": str(args.file),
            "columns": variant_columns,
            "n_observations": len(primary),
            "n_trials": int(args.trials),
            "sharpe_ratio": sharpe_ratio(primary),
            "probabilistic_sharpe_ratio": probabilistic_sharpe_ratio(primary),
            "deflated_sharpe_ratio": deflated_sharpe_ratio(
                primary, n_trials=int(args.trials)
            ),
        }

        if len(variant_columns) >= 2:
            matrix = pd.DataFrame(returns_by_column)
            output["probability_of_backtest_overfitting"] = (
                probability_of_backtest_overfitting(
                    matrix, n_splits=int(args.n_splits)
                )
            )
            if args.benchmark:
                if args.benchmark not in df.columns:
                    raise ValueError(f"Unknown benchmark column: {args.benchmark}")
                benchmark = _overfit_returns(df, args.benchmark)
            else:
                benchmark = pd.Series(
                    0.0, index=primary.index, dtype=float
                )
            aligned = matrix.join(benchmark.rename("__benchmark__"), how="inner")
            candidates = aligned[variant_columns]
            bench = aligned["__benchmark__"]
            output["white_reality_check"] = white_reality_check(
                candidates,
                bench,
                n_bootstrap=int(args.n_bootstrap),
                seed=int(args.seed),
            ).to_dict()
            output["hansen_spa_test"] = hansen_spa_test(
                candidates,
                bench,
                n_bootstrap=int(args.n_bootstrap),
                seed=int(args.seed),
            ).to_dict()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Error: {exc}")
        return 1

    output = _json_safe(output)
    print("\n=== QuantLab overfitting checks ===")
    print(f"Sharpe ratio: {output.get('sharpe_ratio')}")
    print(f"Probabilistic Sharpe ratio: {output.get('probabilistic_sharpe_ratio')}")
    print(f"Deflated Sharpe ratio: {output.get('deflated_sharpe_ratio')}")
    if "probability_of_backtest_overfitting" in output:
        print(
            "Probability of backtest overfitting: "
            f"{output['probability_of_backtest_overfitting']}"
        )
        wrc = output["white_reality_check"]
        spa = output["hansen_spa_test"]
        print(f"White Reality Check p-value: {wrc['p_value']}")
        print(f"Hansen SPA p-value: {spa['p_value']}")
    else:
        print(
            "Note: PBO, White Reality Check, and Hansen SPA "
            "need two or more --variants."
        )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{_sanitize_dataset_name(args.dataset_name)}_overfitting.json"
    json_path.write_text(
        json.dumps(output, indent=2, sort_keys=True, allow_nan=False),
        encoding="utf-8",
    )
    print(f"Exported: {json_path}")
    return 0


def run_simulate(args: argparse.Namespace) -> int:
    """Run Monte Carlo or historical simulation as a standalone workflow."""
    try:
        df = load_csv(args.file)
        if args.method == "historical":
            returns = _find_asset_returns(df)
            result = historical_scenario(
                returns,
                weights=[float(weight) for weight in args.weights],
                confidence_level=float(args.confidence_level),
            )
            output = result.to_dict()
        elif args.method == "bootstrap":
            returns = _find_asset_returns(df)
            result = bootstrap_portfolio(
                returns,
                weights=[float(weight) for weight in args.weights],
                n_samples=int(args.scenarios),
                horizon_steps=int(args.horizon),
                block_size=int(args.block_size),
                confidence_level=float(args.confidence_level),
                seed=args.seed,
            )
            output = result.to_dict()
        else:
            returns = _find_asset_returns(df)
            if len(returns.columns) != len(args.weights):
                raise ValueError(
                    "The number of weights must match the number of asset return columns."
                )
            means = returns.mean().to_numpy(dtype=float)
            covariance = returns.cov().to_numpy(dtype=float)
            result = monte_carlo_portfolio(
                means,
                covariance,
                [float(weight) for weight in args.weights],
                horizon_steps=int(args.horizon),
                n_scenarios=int(args.scenarios),
                confidence_level=float(args.confidence_level),
                seed=args.seed,
            )
            output = result.to_dict()
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}")
        return 1

    print(f"\n=== QuantLab simulation: {args.method} ===")
    if hasattr(result, "mean_return"):
        print(f"Mean return: {result.mean_return:.8f}")
        print(f"Volatility: {result.volatility:.8f}")
        print(f"VaR: {result.var:.8f}")
        print(f"CVaR: {result.cvar:.8f}")
        print(f"Probability of loss: {result.probability_of_loss:.2%}")
    else:
        print(f"Cumulative return: {result.cumulative_return:.8f}")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{_sanitize_dataset_name(args.dataset_name)}_simulation.json"
    json_path.write_text(
        json.dumps(output, indent=2, sort_keys=True, allow_nan=False),
        encoding="utf-8",
    )
    print(f"Exported: {json_path}")
    return 0


def _format_number(value: Any, digits: int = 4) -> str:
    """Format an optional number for the evidence table."""
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return f"{float(value):.{digits}g}"
    return "n/a"


def run_evidence(args: argparse.Namespace) -> int:
    """Run statistical evidence checks on a CSV and export the findings."""
    try:
        df = load_csv(args.file)
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        if not numeric_cols:
            raise ValueError("No numeric columns found in the CSV file.")
        if args.column is not None and args.column not in df.columns:
            raise ValueError(
                f"Unknown column: {args.column}. "
                f"Numeric columns: {', '.join(numeric_cols) or 'none'}"
            )
        columns = [args.column] if args.column is not None else None
        if columns is not None and args.column not in numeric_cols:
            raise ValueError(
                f"Column is not numeric: {args.column}. "
                f"Numeric columns: {', '.join(numeric_cols) or 'none'}"
            )
        engine = StatisticalEngine(
            df,
            window=int(args.window),
            columns=columns,
            n_bootstrap=int(args.bootstrap),
            alpha=float(args.alpha),
            seed=int(args.seed),
        )
        result = engine.run()
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}")
        return 1

    findings = result.findings
    print("\n=== QuantLab evidence findings ===")
    print(f"Columns: {', '.join(engine.columns)}")
    if findings:
        print(
            f"{'Verdict':<14} {'Column':<16} {'Basis':<14} "
            f"{'Estimate':>12} {'95% interval':>24} {'q-value':>10}  Claim"
        )
        for finding in findings:
            interval = (
                f"[{_format_number(finding.ci_lower)}, "
                f"{_format_number(finding.ci_upper)}]"
                if finding.ci_lower is not None and finding.ci_upper is not None
                else "n/a"
            )
            print(
                f"{finding.verdict.replace('_', ' '):<14} "
                f"{finding.column!s:<16} {finding.basis:<14} "
                f"{_format_number(finding.estimate):>12} {interval:>24} "
                f"{_format_number(finding.q_value):>10}  {finding.claim}"
            )
    else:
        print("No evidence findings were produced.")

    if findings:
        counts: dict[str, int] = {}
        for finding in findings:
            verdict = str(finding.verdict)
            counts[verdict] = counts.get(verdict, 0) + 1
        order = ("supported", "weak", "not_supported", "unclear")
        counts_text = ", ".join(
            f"{verdict.replace('_', ' ')}: {counts.get(verdict, 0)}"
            for verdict in order
        )
        print(f"\nSummary: {len(findings)} findings ({counts_text})")
    print(VERDICT_LEGEND)

    dataset_name = _sanitize_dataset_name(args.dataset_name)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "file": str(args.file),
        "dataset_name": dataset_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "columns": engine.columns,
        "settings": {
            "window": int(args.window),
            "bootstrap": int(args.bootstrap),
            "alpha": float(args.alpha),
            "seed": int(args.seed),
        },
        "count": len(findings),
        "findings": result.findings_to_dict(),
        "analyses_run": result.analyses_run,
        "executed_engines": result.executed_engines,
        "skipped_engines": result.skipped_engines,
        "notes": result.notes,
    }
    json_path = output_dir / f"{dataset_name}_evidence.json"
    json_path.write_text(
        json.dumps(_json_safe(payload), indent=2, sort_keys=True, allow_nan=False),
        encoding="utf-8",
    )
    print(f"Exported: {json_path}")
    return 0


def run_upload(args: argparse.Namespace) -> int:
    """Run the user-facing CSV upload workflow.

    This validates an uploaded CSV via :class:`CSVUploader`, prints a clear
    inspection report (dataset type, confidence, available analyses), and
    then feeds the in-memory DataFrame into the **existing** QuantLab
    analysis pipeline (build_analysis_summary + run_research_pipeline +
    export_outputs).  The uploaded file is never written to the repository.
    """
    csv_path = Path(args.file)
    output_dir = Path(args.output_dir)
    dataset_name = _sanitize_dataset_name(args.dataset_name)

    # Fail fast with a clear message when the file does not exist, instead
    # of reporting a confusing empty "unsupported dataset" later.
    if not csv_path.is_file():
        print(f"Error: file not found: {csv_path}")
        print("Check the path and try again (see --help for usage examples).")
        return 1

    # --- 1-4. Upload + validate + load into memory ------------------------
    uploader = CSVUploader(csv_path, dataset_name=dataset_name)
    report = uploader.validate()

    # --- 5-9. Display inspection summary ----------------------------------
    print_upload_report(report)

    # --- Unsupported / unreadable datasets: stop gracefully -------------
    if not report.is_supported or report.dataframe is None:
        print(f"\nCannot proceed with analysis for '{report.filename}' (dataset not supported).")
        return 1

    df = ensure_time_ordered(report.dataframe)

    # --- 10-11. Run the existing analysis pipeline on the uploaded data --
    # NOTE: this reuses the exact same pipeline as the local-dataset
    # workflow - build_analysis_summary -> run_research_pipeline.
    summary = build_analysis_summary(df, dataset_name=dataset_name)
    research = run_research_pipeline(df, dataset_name=dataset_name, full_mode=args.full_mode)

    # Enriched copy for the dashboard snapshot and metrics export; the
    # analysis engines above always see the original uploaded columns.
    metrics_df = enrich_market_metrics(df)
    print_summary(df, summary, research, metrics_df=metrics_df)

    # --- 13. Export the resulting report ---------------------------------
    exported = export_outputs(metrics_df, research, output_dir, dataset_name)
    print("\nExported artifacts:")
    for path in exported:
        print(f"  - {path}")

    report_path = output_dir / f"{dataset_name}_report.html"
    print(f"\nReport: {report_path}")
    if args.open_report:
        open_in_browser(report_path)

    return 0


def _sanitize_dataset_name(name: str) -> str:
    """Return a filesystem-safe version of *name* for output filenames.

    Keeps alphanumerics, dashes, underscores, and dots; every other
    character (including path separators such as ``/`` and ``\\``) is
    replaced with ``_``.  Leading dots are stripped so the result can
    never be a hidden file or a ``..`` traversal, and an empty result
    falls back to ``quantlab_dataset``.
    """
    cleaned = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
    cleaned = cleaned.lstrip(".")
    return cleaned or "quantlab_dataset"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    epilog = (
        "examples:\n"
        '  quantlab-app upload path/to/your_data.csv --dataset-name sample\n'
        "      Import a CSV: it is inspected and classified automatically, then only\n"
        "      the analyses its columns support are run (unsupported ones are skipped).\n\n"
        '  python run_quantlab.py --csv path/to/data.csv --dataset-name mydata --full-mode\n'
        "      Legacy workflow; --full-mode adds the deep research stack\n"
        "      (signals, scoring, recommendations, anomaly detection, time series).\n"
    )
    parser = argparse.ArgumentParser(
        description="Run the QuantLab analysis pipeline locally",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Backward-compatible top-level options (legacy default workflow:
    # ``quantlab --csv <file>`` continues to work exactly as before).
    parser.add_argument(
        "--csv",
        default=None,
        help="Path to the input CSV file (required unless using the 'upload' subcommand)",
    )
    parser.add_argument(
        "--output-dir", default="quantlab_output", help="Directory for exported artifacts"
    )
    parser.add_argument(
        "--dataset-name", default="quantlab_dataset", help="Base name used for exported files"
    )
    parser.add_argument(
        "--full-mode",
        action="store_true",
        help="Run the full research stack including signals, scoring, recommendations, anomaly detection, and time-series analysis",
    )
    parser.add_argument(
        "--open",
        dest="open_report",
        action="store_true",
        help="Open the HTML report in the default browser when the run finishes",
    )

    # ``upload`` sub-command - the user-facing CSV upload workflow.
    # Uploaded files are validated in memory and run through the same pipeline.
    subparsers = parser.add_subparsers(dest="command")

    status_parser = subparsers.add_parser(
        "status",
        help="Check the installed package and output directory",
        description="Report installed package and dependency versions and check whether the output directory accepts writes.",
    )
    status_parser.add_argument(
        "--output-dir",
        default="quantlab_output",
        help="Directory to check for writable output (default: ./quantlab_output)",
    )
    status_parser.set_defaults(command="status")

    quickstart_parser = subparsers.add_parser(
        "quickstart",
        help="Show the common commands for running QuantLab locally",
        description="Print the essential commands for setup, sample analysis, upload workflow, and status checks.",
    )
    quickstart_parser.set_defaults(command="quickstart")

    demo_parser = subparsers.add_parser(
        "demo",
        help="Run the repeatable demo on synthetic sample data",
        description="Create a deterministic sample CSV and run the main analysis, "
        "evidence checks, overfit checks, and a bootstrap simulation.",
    )
    demo_parser.add_argument(
        "--output-dir",
        default="quantlab_output/demo",
        help="Directory for demo artifacts (default: ./quantlab_output/demo)",
    )
    demo_parser.add_argument(
        "--open",
        dest="open_report",
        action="store_true",
        help="Open the HTML report in the default browser when the demo finishes",
    )
    demo_parser.set_defaults(command="demo")

    optimize_parser = subparsers.add_parser(
        "optimize",
        help="Run a standalone portfolio optimization workflow",
        description="Optimize portfolio weights from asset-return or OHLCV data.",
    )
    optimize_parser.add_argument("file", help="Path to the CSV file")
    optimize_parser.add_argument(
        "--method",
        choices=["minimum_variance", "sharpe", "mean_variance"],
        default="minimum_variance",
        help="Optimization method",
    )
    optimize_parser.add_argument("--output-dir", default="quantlab_output")
    optimize_parser.add_argument("--dataset-name", default="quantlab_portfolio")
    optimize_parser.add_argument("--investment", type=float, default=1.0)
    optimize_parser.add_argument("--min-weight", type=float, default=None)
    optimize_parser.add_argument("--max-weight", type=float, default=None)
    optimize_parser.add_argument("--target-return", type=float, default=None)
    optimize_parser.add_argument("--risk-free-rate", type=float, default=0.0)
    optimize_parser.add_argument(
        "--long-only",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Allow or disable negative asset weights",
    )
    optimize_parser.set_defaults(command="optimize")

    simulate_parser = subparsers.add_parser(
        "simulate",
        help="Run a standalone simulation or historical scenario",
        description="Run Monte Carlo, bootstrap, or historical portfolio simulation.",
    )
    simulate_parser.add_argument("file", help="Path to the CSV file")
    simulate_parser.add_argument(
        "--method",
        choices=["monte_carlo", "bootstrap", "historical"],
        default="monte_carlo",
        help="Simulation method",
    )
    simulate_parser.add_argument(
        "--weights",
        nargs="+",
        type=float,
        required=True,
        help="Portfolio weights in CSV asset-column order",
    )
    simulate_parser.add_argument("--horizon", type=int, default=252)
    simulate_parser.add_argument("--scenarios", type=int, default=10_000)
    simulate_parser.add_argument("--block-size", type=int, default=1)
    simulate_parser.add_argument("--confidence-level", type=float, default=0.95)
    simulate_parser.add_argument("--seed", type=int, default=None)
    simulate_parser.add_argument("--output-dir", default="quantlab_output")
    simulate_parser.add_argument("--dataset-name", default="quantlab_simulation")
    simulate_parser.set_defaults(command="simulate")

    stress_parser = subparsers.add_parser(
        "stress",
        help="Run named additive portfolio stress scenarios",
        description="Apply documented additive shocks to local asset returns.",
    )
    stress_parser.add_argument("file", help="Path to the CSV file")
    stress_parser.add_argument(
        "--weights",
        nargs="+",
        type=float,
        required=True,
        help="Portfolio weights in asset-return column order",
    )
    stress_parser.add_argument(
        "--scenario",
        action="append",
        required=True,
        metavar="NAME=A:SHOCK,B:SHOCK",
        help="Named additive shock scenario",
    )
    stress_parser.add_argument("--output-dir", default="quantlab_output")
    stress_parser.add_argument("--dataset-name", default="quantlab_stress")
    stress_parser.set_defaults(command="stress")

    overfit_parser = subparsers.add_parser(
        "overfit",
        help="Check a strategy or strategy family for overfitting and data snooping",
        description="Compute probabilistic and deflated Sharpe ratios, the "
        "probability of backtest overfitting, White's Reality Check, and "
        "Hansen's SPA test.",
    )
    overfit_parser.add_argument("file", help="Path to the CSV file")
    overfit_parser.add_argument(
        "--column",
        default=None,
        help="Return or price column for a single-strategy check",
    )
    overfit_parser.add_argument(
        "--trials",
        type=int,
        default=1,
        help="Number of strategy variants tried before selection (default: 1)",
    )
    overfit_parser.add_argument(
        "--variants",
        nargs="+",
        default=None,
        help="Two or more return or price columns for the strategy-family checks",
    )
    overfit_parser.add_argument(
        "--benchmark",
        default=None,
        help="Return or price column to compare against; defaults to zero return",
    )
    overfit_parser.add_argument("--n-splits", type=int, default=8)
    overfit_parser.add_argument("--n-bootstrap", type=int, default=1000)
    overfit_parser.add_argument("--seed", type=int, default=42)
    overfit_parser.add_argument("--output-dir", default="quantlab_output")
    overfit_parser.add_argument("--dataset-name", default="quantlab_overfitting")
    overfit_parser.set_defaults(command="overfit")

    evidence_parser = subparsers.add_parser(
        "evidence",
        help="Compute evidence findings for a CSV file",
        description="Run the statistical evidence checks and write the findings "
        "to a JSON file.",
    )
    evidence_parser.add_argument("file", help="Path to the CSV file")
    evidence_parser.add_argument(
        "--column",
        default=None,
        help="Numeric column to analyze; defaults to all numeric columns",
    )
    evidence_parser.add_argument("--window", type=int, default=20)
    evidence_parser.add_argument("--bootstrap", type=int, default=400)
    evidence_parser.add_argument("--alpha", type=float, default=0.05)
    evidence_parser.add_argument("--seed", type=int, default=42)
    evidence_parser.add_argument("--output-dir", default="quantlab_output")
    evidence_parser.add_argument("--dataset-name", default="quantlab_evidence")
    evidence_parser.set_defaults(command="evidence")

    upload_parser = subparsers.add_parser(
        "upload",
        help="Upload a CSV file from disk and run the QuantLab analysis pipeline on it",
        description="Upload a CSV file and run the QuantLab analysis pipeline. "
        "The file is read into memory, validated, inspected, classified, "
        "planned, analyzed, and exported - reusing the same pipeline as the "
        "local-dataset workflow.",
        epilog="The dataset is inspected automatically; available analyses "
        "depend on the detected column structure, and unsupported analyses "
        "are skipped with an explanation rather than crashing.",
    )
    upload_parser.add_argument("file", help="Path to the CSV file to upload")
    upload_parser.add_argument(
        "--output-dir", default="quantlab_output", help="Directory for exported artifacts"
    )
    upload_parser.add_argument(
        "--dataset-name", default="quantlab_dataset", help="Base name used for exported files"
    )
    upload_parser.add_argument(
        "--full-mode",
        action="store_true",
        help="Run the full research stack including signals, scoring, recommendations, anomaly detection, and time-series analysis",
    )
    upload_parser.add_argument(
        "--open",
        dest="open_report",
        action="store_true",
        help="Open the HTML report in the default browser when the run finishes",
    )

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)

    if getattr(args, "command", None) == "status":
        return print_project_status(args.output_dir)

    if getattr(args, "command", None) == "quickstart":
        print_quick_start()
        return 0

    if getattr(args, "command", None) == "demo":
        from quantlab.demo import run_demo

        return run_demo(args.output_dir, open_report=args.open_report)

    if getattr(args, "command", None) == "optimize":
        return run_optimize(args)

    if getattr(args, "command", None) == "simulate":
        return run_simulate(args)

    if getattr(args, "command", None) == "stress":
        return run_stress(args)

    if getattr(args, "command", None) == "overfit":
        return run_overfit(args)

    if getattr(args, "command", None) == "evidence":
        return run_evidence(args)

    # ``upload`` sub-command: user-facing CSV upload workflow.
    if getattr(args, "command", None) == "upload":
        return run_upload(args)

    # Default workflow: analyse a CSV specified via --csv.
    if not args.csv:
        print("Error: --csv <path> is required (or use the 'upload' or 'status' subcommand).")
        print("Run with --help for usage information.")
        return 1

    csv_path = Path(args.csv)
    output_dir = Path(args.output_dir)
    dataset_name = _sanitize_dataset_name(args.dataset_name)

    if not csv_path.is_file():
        print(f"Error: file not found: {csv_path}")
        print(
            "Check the path and try again "
            "(run 'quantlab-app quickstart' for examples)."
        )
        return 1
    try:
        df = load_csv(csv_path)
    except (OSError, ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        print(f"Error: could not read CSV: {exc}")
        return 1
    if df.empty:
        print(f"Error: CSV has no rows: {csv_path}")
        return 1

    summary = build_analysis_summary(df, dataset_name=dataset_name)
    research = run_research_pipeline(df, dataset_name=dataset_name, full_mode=args.full_mode)

    # Enriched copy for the dashboard snapshot and metrics export; the
    # analysis engines above always see the original loaded columns.
    metrics_df = enrich_market_metrics(df)
    print_summary(df, summary, research, metrics_df=metrics_df)

    exported = export_outputs(metrics_df, research, output_dir, dataset_name)
    print("\nExported artifacts:")
    for path in exported:
        print(f"  - {path}")

    report_path = output_dir / f"{dataset_name}_report.html"
    print(f"\nReport: {report_path}")
    if getattr(args, "open_report", False):
        open_in_browser(report_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
