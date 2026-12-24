"""Research report generator for QuantLab.

This module provides the :class:`ResearchReportGenerator` class, which
generates professional HTML reports including:

    - Executive Summary
    - Dataset Metadata
    - Mathematical Summary
    - Statistical Analysis
    - Risk Analysis
    - Probability Analysis
    - Market Microstructure Analysis
    - Research Signals
    - QuantLab Score
    - Recommendations
    - Charts
    - Tables

Typical usage::

    from research.research_report import ResearchReportGenerator

    generator = ResearchReportGenerator(
        df=df_metrics,
        statistical_result=stat_result,
        probability_result=prob_result,
        risk_result=risk_result,
        score=quantlab_score,
        signals=signals,
        recommendations=recommendations,
    )
    html = generator.generate()
    with open("report.html", "w") as f:
        f.write(html)
"""

from __future__ import annotations

import base64
import html
import io
import logging
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, ClassVar

import pandas as pd

from math_engine.result import MathResult
from pandas_utils import as_series

logger = logging.getLogger(__name__)


class ResearchReportGenerator:
    """Generate professional HTML research reports.

    Parameters
    ----------
    df : pandas.DataFrame, optional
        The enriched DataFrame (output of
        :func:`metrics.calculate_all_metrics`).
    statistical_result : object, optional
        The result from :meth:`StatisticalEngine.run` or
        :meth:`StatisticalEngine.run_from_plan`.
    probability_result : object, optional
        The result from :meth:`ProbabilityEngine.run_all`.
    risk_result : object, optional
        The result from :meth:`RiskEngine.run_all`.
    score : object, optional
        The result from :meth:`ScoringEngine.run_all`.
    signals : list, optional
        A list of :class:`ResearchSignal` objects.
    recommendations : list, optional
        A list of :class:`Recommendation` objects.
    dataset_metadata : dict, optional
        Metadata about the dataset (e.g. from
        :class:`DatasetManager` or :class:`DataInspector`).
    time_series_result : object, optional
        The result from :meth:`TimeSeriesEngine.run`.
    math_engine_result : dict, optional
        The results from :meth:`MathEngine.run` — a mapping from
        analysis name to :class:`~math_engine.result.MathResult`.
    title : str, optional
        The title of the report, by default "QuantLab Research Report".

    Attributes
    ----------
    df : pandas.DataFrame or None
        The enriched DataFrame.
    statistical_result : object or None
        The statistical analysis result.
    probability_result : object or None
        The probability analysis result.
    risk_result : object or None
        The risk analysis result.
    score : object or None
        The QuantLab score result.
    signals : list
        The research signals.
    recommendations : list
        The recommendations.
    dataset_metadata : dict or None
        The dataset metadata.
    time_series_result : object or None
        The time-series analysis result.
    math_engine_result : dict or None
        The math engine results.
    title : str
        The report title.
    """

    _CHART_PALETTE: ClassVar[dict[str, str]] = {
        "ink": "#171614",
        "muted": "#736c60",
        "rule": "#d9d2c2",
        "grid": "#e6e0d3",
        "paper": "#f4f1e8",
        "primary": "#171614",
        "secondary": "#9a2f1f",
        "accent": "#9a6a12",
        "bar": "#c9bca4",
    }

    def __init__(
        self,
        df: pd.DataFrame | None = None,
        statistical_result: Any = None,
        probability_result: Any = None,
        risk_result: Any = None,
        score: Any = None,
        signals: list[Any] | None = None,
        recommendations: list[Any] | None = None,
        dataset_metadata: dict[str, Any] | None = None,
        time_series_result: Any = None,
        math_engine_result: Any = None,
        backtest_result: Any = None,
        predictive_result: Any = None,
        risk_analytics: Any = None,
        title: str = "QuantLab Research Report",
    ) -> None:
        self.df = df
        self.statistical_result = statistical_result
        self.probability_result = probability_result
        self.risk_result = risk_result
        self.score = score
        self.signals = signals or []
        self.recommendations = recommendations or []
        self.dataset_metadata = dataset_metadata
        self.time_series_result = time_series_result
        self.math_engine_result = math_engine_result
        self.backtest_result = backtest_result
        self.predictive_result = predictive_result
        self.risk_analytics = risk_analytics
        self.title = title

    # ------------------------------------------------------------------
    # HTML helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _html_text(value: Any) -> str:
        """Escape untrusted text for an ordinary HTML text context."""
        if value is None:
            return "Not Available"
        return html.escape(str(value), quote=True)

    @staticmethod
    def _style_css() -> str:
        """Return the CSS content used by the report stylesheet."""
        return """:root {
    --ink: #171614;
    --ink-soft: #3b3731;
    --muted: #736c60;
    --rule: #d9d2c2;
    --rule-strong: #a79f8e;
    --paper: #f4f1e8;
    --paper-tint: #ece7da;
    --accent: #9a2f1f;
    --green: #2c6549;
    --amber: #9a6a12;
    --slate: #857f74;
    --violet: #665287;
    --font-display: Georgia, 'Iowan Old Style', 'Times New Roman', serif;
    --font-sans: 'Helvetica Neue', Arial, 'Segoe UI', sans-serif;
    --font-mono: 'Cascadia Mono', Consolas, 'SF Mono', 'Courier New', monospace;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--font-display);
    font-size: 15.5px;
    line-height: 1.66;
    -webkit-font-smoothing: antialiased;
}
a { color: var(--accent); }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.masthead { border-top: 6px solid var(--ink); border-bottom: 1px solid var(--ink); }
.masthead-inner { max-width: 1360px; margin: 0 auto; padding: 22px 28px 26px; }
.brandline { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; border-bottom: 1px solid var(--rule); padding-bottom: 12px; }
.brand-mark { font-family: var(--font-sans); font-size: 12px; font-weight: 700; letter-spacing: 0.2em; text-transform: uppercase; color: var(--ink); }
.brand-note { font-family: var(--font-sans); font-size: 10.5px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--muted); border-left: 1px solid var(--rule-strong); padding-left: 14px; }
.masthead h1 {
    font-family: var(--font-display);
    font-size: clamp(2.1rem, 4.6vw, 3.15rem);
    font-weight: 400;
    line-height: 1.06;
    letter-spacing: -0.015em;
    margin: 22px 0 14px;
    color: var(--ink);
    max-width: 22ch;
}
.masthead-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 24px;
    margin: 0;
    font-family: var(--font-sans);
    font-size: 11.5px;
    letter-spacing: 0.02em;
    color: var(--muted);
}
.masthead-meta strong { color: var(--ink); font-weight: 600; }

.container { max-width: 1360px; margin: 0 auto; padding: 0 28px 64px; }
.layout { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 36px; align-items: start; }
.sidebar { position: sticky; top: 26px; padding-top: 34px; }
.toc-title { font-family: var(--font-sans); font-size: 10.5px; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase; color: var(--muted); margin: 0 0 12px; }
.toc ol { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--rule); counter-reset: toc; }
.toc li { border-bottom: 1px solid var(--rule); }
.toc li a {
    display: flex;
    gap: 9px;
    padding: 7px 0;
    color: var(--ink-soft);
    font-family: var(--font-sans);
    font-size: 12px;
    line-height: 1.35;
    text-decoration: none;
}
.toc li a::before {
    counter-increment: toc;
    content: counter(toc, decimal-leading-zero);
    font-family: var(--font-mono);
    font-size: 10px;
    color: var(--muted);
    padding-top: 1px;
}
.toc li a:hover, .toc li a:focus-visible { color: var(--accent); }

.sheet { min-width: 0; padding: 38px 0 10px; counter-reset: section; }

.kpi-band {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    margin-bottom: 34px;
}
.kpi { padding: 16px 22px 15px 0; }
.kpi + .kpi { padding-left: 22px; border-left: 1px solid var(--rule); }
.kpi-label { margin: 0 0 6px; font-family: var(--font-sans); font-size: 10.5px; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase; color: var(--muted); }
.kpi-value { margin: 0; font-family: var(--font-display); font-size: 33px; font-weight: 400; line-height: 1.05; color: var(--ink); font-variant-numeric: tabular-nums lining-nums; }
.kpi-sub { margin: 5px 0 0; font-family: var(--font-sans); font-size: 11px; color: var(--muted); }

.report-section { counter-increment: section; }
h2 {
    font-family: var(--font-display);
    font-size: 29px;
    font-weight: 400;
    line-height: 1.15;
    letter-spacing: -0.01em;
    color: var(--ink);
    margin: 46px 0 12px;
    padding-top: 16px;
    border-top: 2px solid var(--ink);
}
h2::before {
    content: counter(section, decimal-leading-zero);
    display: block;
    margin-bottom: 5px;
    font-family: var(--font-sans);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.18em;
    color: var(--accent);
}
h3 { font-family: var(--font-sans); font-size: 11.5px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--ink); margin: 28px 0 8px; }
p { margin: 10px 0; color: var(--ink-soft); }
.lede { font-family: var(--font-display); font-size: 20.5px; line-height: 1.5; color: var(--ink); max-width: 66ch; margin: 16px 0 18px; }
.section-intro { font-size: 14.5px; color: var(--ink-soft); max-width: 74ch; }
.table-note { font-family: var(--font-sans); font-size: 11.5px; line-height: 1.5; color: var(--muted); max-width: 74ch; }

.summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 22px 32px; margin: 26px 0 6px; }
.summary-block { border-top: 1px solid var(--rule-strong); padding-top: 10px; }
.summary-block h3 { margin: 0 0 6px; }
.summary-block p, .summary-block ul { margin: 4px 0 0; font-size: 14px; color: var(--ink-soft); }
.summary-block ul { padding-left: 17px; }
.summary-block li { margin: 3px 0; }

.verdict-overview { margin: 18px 0 4px; max-width: 560px; }
.verdict-bar { display: flex; gap: 2px; height: 8px; overflow: hidden; background: var(--paper-tint); }
.verdict-bar .seg { display: block; height: 100%; }
.seg-supported { background: var(--green); }
.seg-weak { background: var(--amber); }
.seg-not_supported { background: var(--slate); }
.seg-unclear { background: var(--violet); }
.verdict-legend { display: flex; flex-wrap: wrap; gap: 4px 20px; list-style: none; margin: 9px 0 0; padding: 0; font-family: var(--font-sans); font-size: 11.5px; color: var(--muted); }
.verdict-legend .dot { display: inline-block; width: 7px; height: 7px; margin-right: 7px; }
.dot-supported { background: var(--green); }
.dot-weak { background: var(--amber); }
.dot-not_supported { background: var(--slate); }
.dot-unclear { background: var(--violet); }

.table-scroll { overflow-x: auto; margin: 12px 0 18px; }
table { width: 100%; margin: 12px 0 18px; border-collapse: collapse; font-family: var(--font-sans); font-size: 13px; }
.table-scroll table { margin: 0; min-width: 100%; }
th {
    padding: 8px 10px 8px 0;
    text-align: left;
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--muted);
    white-space: nowrap;
    background: transparent;
    border-bottom: 1.5px solid var(--ink);
}
td {
    padding: 9px 10px 9px 0;
    vertical-align: top;
    text-align: left;
    color: var(--ink-soft);
    border-bottom: 1px solid var(--rule);
    font-variant-numeric: tabular-nums;
}
tbody tr:last-child td { border-bottom: 0; }
tbody tr:hover td { background: rgba(236, 231, 218, 0.5); }
th.num, td.num { text-align: right; white-space: nowrap; padding-right: 18px; font-family: var(--font-mono); font-size: 12px; }
th.num { font-family: var(--font-sans); font-size: 10.5px; }
.data-table td:first-child { color: var(--ink); font-weight: 600; }
.findings-table { min-width: 980px; font-size: 12px; }
.findings-table td { padding-top: 10px; padding-bottom: 10px; }
.findings-table td:nth-child(3), .findings-table td:nth-child(4), .findings-table td:nth-child(5), .findings-table td:nth-child(6), .findings-table td:nth-child(7), .findings-table td:nth-child(8), .findings-table td:nth-child(9) { white-space: nowrap; }
.findings-table .claim-cell { min-width: 200px; font-weight: 600; color: var(--ink); }
.findings-table .claim-cell[title] { cursor: help; }
.verdict {
    display: inline-block;
    padding: 1px 0 1px 8px;
    border-left: 3px solid var(--slate);
    font-family: var(--font-sans);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    white-space: nowrap;
}
.verdict-supported { color: var(--green); border-left-color: var(--green); }
.verdict-weak { color: var(--amber); border-left-color: var(--amber); }
.verdict-not-supported { color: var(--slate); border-left-color: var(--slate); }
.verdict-unclear { color: var(--violet); border-left-color: var(--violet); }
.legend { margin: 8px 0 16px; font-family: var(--font-sans); font-size: 11.5px; line-height: 2; color: var(--muted); max-width: 84ch; }
.legend .verdict { margin: 0 3px; vertical-align: baseline; }

.chart-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 22px; margin: 18px 0 6px; }
.chart-card { margin: 0; padding: 14px 14px 12px; background: #fdfbf5; border: 1px solid var(--rule); }
.chart-card.wide { grid-column: 1 / -1; }
.chart-card img { display: block; width: 100%; height: auto; background: #ffffff; }
.chart-card figcaption { margin-top: 9px; font-family: var(--font-sans); font-size: 11.5px; line-height: 1.5; color: var(--muted); }
.chart-card figcaption strong { display: block; margin-bottom: 1px; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink); }

.appendix { margin: 16px 0; padding: 0 0; border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule); }
.appendix summary { padding: 13px 0; font-family: var(--font-sans); font-size: 11.5px; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase; color: var(--accent); cursor: pointer; }
.appendix summary:hover { color: var(--ink); }
.appendix[open] { padding-bottom: 14px; }

.metadata-table { width: auto; min-width: min(100%, 560px); margin: 14px 0; font-size: 13px; }
.metadata-table td { padding: 8px 28px 8px 0; border-bottom: 1px solid var(--rule); }
.metadata-table td:first-child { width: 190px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
.metadata-table td:last-child { color: var(--ink); }
.metadata-table tr:last-child td { border-bottom: 0; }

.signal-item { margin: 8px 0; padding: 9px 14px; border-left: 3px solid var(--slate); background: var(--paper-tint); font-size: 14px; }
.signal-positive { border-left-color: var(--green); }
.signal-negative { border-left-color: var(--accent); }
.signal-neutral { border-left-color: var(--slate); }
.recommendation-item { margin: 8px 0; padding: 9px 14px; border-left: 3px solid var(--slate); background: var(--paper-tint); font-size: 14px; }
.rec-priority-1 { border-left-color: var(--accent); }
.rec-priority-2 { border-left-color: var(--amber); }
.rec-priority-3 { border-left-color: var(--slate); }

.score-card { display: flex; flex-wrap: wrap; gap: 0; margin: 16px 0; border-top: 1px solid var(--rule-strong); border-bottom: 1px solid var(--rule); }
.score-item { flex: 1; min-width: 130px; padding: 14px 16px 12px 0; }
.score-item + .score-item { padding-left: 16px; border-left: 1px solid var(--rule); }
.score-value { font-family: var(--font-display); font-size: 27px; color: var(--ink); }
.score-label { font-family: var(--font-sans); font-size: 10.5px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }

.interp-card { margin: 0; padding: 22px 0 8px; border-top: 1px solid var(--rule-strong); }
.interp-head { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: baseline; margin-bottom: 10px; }
.interp-claim { font-family: var(--font-display); font-size: 19px; line-height: 1.3; color: var(--ink); }
.interp-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px 26px; margin: 0; }
.interp-grid dt { font-family: var(--font-sans); font-size: 10px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); margin: 0 0 3px; }
.interp-grid dd { margin: 0; font-size: 13.8px; line-height: 1.55; color: var(--ink-soft); }

.caveat { margin: 18px 0 8px; padding: 11px 15px; background: var(--paper-tint); border-left: 3px solid var(--accent); font-size: 13.5px; color: var(--ink-soft); max-width: 80ch; }
.limits-list { font-family: var(--font-sans); font-size: 12px; color: var(--muted); }
.method-notes { display: grid; grid-template-columns: repeat(auto-fit, minmax(215px, 1fr)); gap: 18px 30px; margin-top: 14px; }
.method-notes > div { border-top: 1px solid var(--rule-strong); padding-top: 10px; }
.method-notes h3 { margin: 0 0 4px; }
.method-notes p { margin: 0; font-size: 13.5px; }

.footer { max-width: 1360px; margin: 0 auto; padding: 0 28px 42px; color: var(--muted); font-family: var(--font-sans); font-size: 11px; }
.footer-inner { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px 18px; padding-top: 14px; border-top: 1px solid var(--rule-strong); }

@media (max-width: 960px) {
    .layout { grid-template-columns: 1fr; gap: 0; }
    .sidebar { display: none; }
    .sheet { padding-top: 26px; }
    .chart-grid { grid-template-columns: 1fr; }
    .container { padding: 0 16px 40px; }
    .masthead-inner { padding: 18px 16px 20px; }
    .footer { padding: 0 16px 30px; }
}
@media print {
    body { background: #ffffff; }
    .sidebar, .footer { display: none; }
    .sheet { padding-top: 0; }
    .report-section { break-inside: avoid-page; }
    .masthead { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""

    _VERDICT_ORDER = ("supported", "weak", "not_supported", "unclear")
    _METADATA_LABELS: ClassVar[dict[str, str]] = {
        "dataset_name": "Dataset name",
        "dataset_type": "Dataset type",
        "rows": "Rows",
        "columns": "Columns",
        "confidence": "Type confidence",
        "engines": "Engines",
        "pre_processing": "Pre-processing",
        "asset": "Asset",
        "timeframe": "Timeframe",
        "system_time": "System time",
    }

    @classmethod
    def _verdict_key(cls, verdict: Any) -> str:
        """Normalize a finding verdict to one of the four report keys."""
        text = str(verdict or "unclear").strip().lower().replace(" ", "_")
        return text if text in cls._VERDICT_ORDER else "unclear"

    @classmethod
    def _verdict_badge(cls, verdict: Any) -> str:
        """Return a colored pill for a finding verdict."""
        key = cls._verdict_key(verdict)
        return (
            f'<span class="verdict verdict-{key.replace("_", "-")}">'
            f"{cls._html_text(key.replace('_', ' '))}</span>"
        )

    @classmethod
    def _evidence_rule_label(cls, finding: Any) -> str:
        """Return a short label for the test-specific verdict rule."""
        rule = str(getattr(finding, "rule", "two_condition") or "two_condition")
        return "q only" if rule == "q_only" else "q + 95% interval"

    @staticmethod
    def _clip_text(value: Any, limit: int) -> str:
        """Collapse whitespace and clip long text to *limit* characters."""
        text = " ".join(str(value).split())
        if len(text) > limit:
            return text[: limit - 3].rstrip() + "..."
        return text

    @classmethod
    def _format_optional_number(cls, value: Any, digits: int = 4) -> str:
        """Format a finite number compactly, or return ``n/a``."""
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return f"{float(value):.{digits}g}"
        return "n/a"

    @classmethod
    def _format_percent(cls, value: Any, digits: int = 2) -> str | None:
        """Format a finite fraction as a percent string, or return ``None``."""
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return f"{float(value):.{digits}%}"
        return None

    @classmethod
    def _format_metric_number(cls, value: Any, digits: int = 4) -> str:
        """Format a non-percent metric for table display."""
        text = cls._format_optional_number(value, digits)
        return "Not Available" if text == "n/a" else text

    @classmethod
    def _format_periods(cls, value: Any) -> str | None:
        """Format a period count for table display."""
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return f"{float(value):.0f} periods"
        return None

    @staticmethod
    def _is_math_result(value: Any) -> bool:
        """Return True for MathResult objects, including copies from a reloaded module."""
        if isinstance(value, MathResult):
            return True
        return (
            hasattr(value, "analysis_name")
            and hasattr(value, "value")
            and hasattr(value, "interpretation")
        )

    @classmethod
    def _format_math_value(cls, value: Any, limit: int = 64) -> str:
        """Format a math-result value as plain text instead of a Python repr."""
        if isinstance(value, pd.DataFrame):
            columns = ", ".join(str(column) for column in value.columns[:4])
            if len(value.columns) > 4:
                columns += f", ... ({len(value.columns)} columns)"
            summary = f"{len(value)} rows x {len(value.columns)} columns: {columns}"
            return cls._clip_text(summary, limit)
        if hasattr(value, "tolist") and not isinstance(value, (str, bytes)):
            shape = getattr(value, "shape", None)
            ndim = getattr(value, "ndim", 0)
            if ndim and ndim > 1 and shape is not None:
                size = " x ".join(str(part) for part in shape)
                flat = value.ravel() if hasattr(value, "ravel") else value
                first = cls._format_math_value(flat[0] if len(flat) else None, limit=24)
                return f"{size} matrix, first value {first}"
            value = value.tolist()
        if value is None:
            return "Not Available"
        if isinstance(value, bool):
            return str(value)
        if isinstance(value, (int, float)):
            text = cls._format_optional_number(value, 6)
            return "Not Available" if text == "n/a" else text
        if isinstance(value, (list, tuple)):
            items = [
                cls._format_math_value(item, limit=24)
                for item in value
                if not cls._is_missing_report_value(item)
            ]
            if not items:
                return "Not Available"
            shown = ", ".join(items[:4])
            if len(items) > 4:
                shown += f", ... ({len(items)} values)"
            return cls._clip_text(shown, limit)
        if isinstance(value, dict):
            parts = [
                f"{str(key).replace('_', ' ')}: {cls._format_math_value(item, limit=32)}"
                for key, item in list(value.items())[:4]
            ]
            joined = "; ".join(parts)
            if len(value) > 4:
                joined += f"; ... ({len(value)} items)"
            return cls._clip_text(joined, limit)
        if cls._is_missing_report_value(value):
            return "Not Available"
        return cls._clip_text(value, limit)

    @classmethod
    def _kpi_card(cls, label: str, value: str, sub: str = "") -> str:
        sub_html = f'<p class="kpi-sub">{cls._html_text(sub)}</p>' if sub else ""
        return (
            f'<div class="kpi"><p class="kpi-label">{cls._html_text(label)}</p>'
            f'<p class="kpi-value">{cls._html_text(value)}</p>{sub_html}</div>'
        )

    def _kpi_band(self) -> str:
        """Build the top strip of headline metrics."""
        cards: list[str] = []
        findings = getattr(self.statistical_result, "findings", None) or []
        if findings:
            counts: dict[str, int] = {}
            for finding in findings:
                key = self._verdict_key(getattr(finding, "verdict", "unclear"))
                counts[key] = counts.get(key, 0) + 1
            sub = ", ".join(
                f"{counts.get(key, 0)} {key.replace('_', ' ')}"
                for key in self._VERDICT_ORDER
                if counts.get(key, 0)
            )
            cards.append(self._kpi_card("Evidence findings", str(len(findings)), sub))

        if self.risk_result is not None:
            drawdown = self._format_percent(getattr(self.risk_result, "max_drawdown", None))
            if drawdown is not None:
                cards.append(self._kpi_card("Max drawdown", drawdown, "Peak-to-trough decline"))
            volatility = self._format_percent(
                getattr(self.risk_result, "historical_volatility", None)
            )
            if volatility is not None:
                cards.append(self._kpi_card("Historical volatility", volatility, "From observed returns"))

        if self.probability_result is not None:
            var = self._format_percent(getattr(self.probability_result, "var", None))
            cvar = self._format_percent(getattr(self.probability_result, "cvar", None))
            level = getattr(self.probability_result, "confidence_level", None)
            if var is not None:
                label = "Value at Risk"
                if isinstance(level, (int, float)) and math.isfinite(float(level)):
                    label = f"VaR ({float(level):.0%})"
                cards.append(self._kpi_card(label, var, f"CVaR {cvar}" if cvar else ""))

        if not cards:
            return ""
        return f'<section class="kpi-band" aria-label="Key metrics">{"".join(cards)}</section>'

    @classmethod
    def _render_findings_table(cls, findings: list[Any]) -> str:
        """Render evidence findings as a readable table with verdict pills."""
        rows: list[str] = []
        for finding in findings:
            lower = getattr(finding, "ci_lower", None)
            upper = getattr(finding, "ci_upper", None)
            if isinstance(lower, (int, float)) and isinstance(upper, (int, float)):
                interval = (
                    f"[{cls._format_optional_number(lower)}, "
                    f"{cls._format_optional_number(upper)}]"
                )
            else:
                interval = "n/a"
            basis = str(getattr(finding, "basis", "")).replace("_", " ")
            interpretation = cls._html_text(getattr(finding, "interpretation", ""))
            rows.append(
                "<tr>"
                f'<td class="claim-cell" title="{interpretation}">'
                f'{cls._html_text(getattr(finding, "claim", ""))}</td>'
                f"<td>{cls._html_text(basis)}</td>"
                f'<td class="num">{cls._html_text(cls._format_optional_number(getattr(finding, "estimate", None)))}</td>'
                f'<td class="num">{cls._html_text(interval)}</td>'
                f"<td>{cls._html_text(getattr(finding, 'test', ''))}</td>"
                f"<td>{cls._html_text(cls._evidence_rule_label(finding))}</td>"
                f'<td class="num">{cls._html_text(cls._format_optional_number(getattr(finding, "p_value", None)))}</td>'
                f'<td class="num">{cls._html_text(cls._format_optional_number(getattr(finding, "q_value", None)))}</td>'
                f"<td>{cls._verdict_badge(getattr(finding, 'verdict', 'unclear'))}</td>"
                "</tr>"
            )
        return (
            '<div class="table-scroll"><table class="findings-table">'
            "<thead><tr><th>Claim</th><th>Basis</th>"
            '<th class="num">Estimate</th><th class="num">95% interval</th>'
            '<th>Test</th><th>Rule</th><th class="num">p-value</th><th class="num">q-value</th>'
            "<th>Verdict</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>"
        )

    @classmethod
    def _verdict_overview(cls, findings: list[Any]) -> str:
        """Render a stacked bar and legend for the verdict split."""
        counts: dict[str, int] = {}
        for finding in findings:
            key = cls._verdict_key(getattr(finding, "verdict", "unclear"))
            counts[key] = counts.get(key, 0) + 1
        segments: list[str] = []
        legend: list[str] = []
        for key in cls._VERDICT_ORDER:
            count = counts.get(key, 0)
            if not count:
                continue
            segments.append(f'<span class="seg seg-{key}" style="flex: {count}"></span>')
            legend.append(
                f'<li><span class="dot dot-{key}" aria-hidden="true"></span>'
                f"{count} {cls._html_text(key.replace('_', ' '))}</li>"
            )
        if not segments:
            return ""
        summary = ", ".join(
            f"{counts.get(key, 0)} {key.replace('_', ' ')}"
            for key in cls._VERDICT_ORDER
            if counts.get(key, 0)
        )
        return (
            '<div class="verdict-overview">'
            f'<div class="verdict-bar" role="img" aria-label="Verdict split: {cls._html_text(summary)}">'
            f"{''.join(segments)}</div>"
            f'<ul class="verdict-legend">{"".join(legend)}</ul>'
            "</div>"
        )

    @staticmethod
    def _price_column(df: pd.DataFrame) -> str | None:
        """Return the first recognized price-like column name in *df*."""
        for candidate in (
            "close", "midpoint", "price", "adj_close", "closing_price",
            "settle", "settlement",
        ):
            if candidate in df.columns:
                return candidate
        return None

    @staticmethod
    def _pyplot():
        """Import pyplot with the non-interactive Agg backend."""
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt

    @staticmethod
    def _chart_time_axis(df: pd.DataFrame) -> tuple[Any, bool]:
        """Return x-axis values for *df* and whether they are dates."""
        x_values: Any = df.index
        for candidate in ("date", "timestamp", "datetime", "system_time", "time"):
            if candidate not in df.columns:
                continue
            try:
                parsed = pd.to_datetime(df[candidate], errors="coerce")
            except Exception:
                logger.debug(
                    "Could not parse date column %s", candidate, exc_info=True
                )
                parsed = None
            if parsed is not None and parsed.notna().any():
                return parsed, True
        return x_values, False

    @classmethod
    def _chart_axis(
        cls, ax, title: str, ylabel: str, *, date_axis: bool = False
    ) -> None:
        """Apply the report chart style to *ax*."""
        import matplotlib.dates as mdates
        from matplotlib.ticker import MaxNLocator

        colors = cls._CHART_PALETTE
        ax.set_facecolor("none")
        ax.set_title(
            title,
            loc="left",
            fontsize=11.5,
            fontweight="bold",
            color=colors["ink"],
            pad=10,
        )
        ax.set_ylabel(ylabel, fontsize=9, color=colors["muted"])
        ax.tick_params(colors=colors["muted"], labelsize=8.5, length=0)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(colors["rule"])
        ax.grid(axis="y", color=colors["grid"], linewidth=0.8)
        ax.set_axisbelow(True)
        if date_axis:
            locator = mdates.AutoDateLocator(minticks=3, maxticks=6)
            ax.xaxis.set_major_locator(locator)
            ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
        else:
            ax.xaxis.set_major_locator(MaxNLocator(nbins=6))

    @classmethod
    def _finish_chart(cls, fig, plt) -> str:
        """Render *fig* to a base64 PNG and close it."""
        fig.tight_layout()
        image = cls._fig_to_base64(fig)
        plt.close(fig)
        return image

    @classmethod
    def _figure_html(
        cls, img: str, alt: str, title: str, caption: str, *, wide: bool = False
    ) -> str:
        css_class = "chart-card wide" if wide else "chart-card"
        return (
            f'<figure class="{css_class}">'
            f'<img src="data:image/png;base64,{img}" alt="{cls._html_text(alt)}" />'
            f"<figcaption>{cls._html_text(caption)}</figcaption></figure>"
        )

    @staticmethod
    def _is_missing_report_value(value: Any) -> bool:
        """Return True when a value should be displayed as 'Not Available'."""
        if value is None:
            return True
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return True
            return cleaned.lower() in {"nan", "none", "nat", "not available"}
        if isinstance(value, (list, tuple, set, dict)):
            return len(value) == 0
        try:
            return bool(pd.isna(value))
        except Exception:  # noqa: BLE001
            return False

    @classmethod
    def _format_report_value(cls, value: Any) -> Any:
        """Normalize report-facing values for safe, readable display."""
        if cls._is_missing_report_value(value):
            return "Not Available"

        if isinstance(value, (list, tuple, set)):
            cleaned = [cls._format_report_value(v) for v in value if not cls._is_missing_report_value(v)]
            return ", ".join(str(v) for v in cleaned) if cleaned else "Not Available"

        if isinstance(value, dict):
            cleaned_items = [
                f"{key}: {cls._format_report_value(val)}"
                for key, val in value.items()
                if not cls._is_missing_report_value(val)
            ]
            return ", ".join(cleaned_items) if cleaned_items else "Not Available"

        if isinstance(value, str):
            return value.strip() or "Not Available"

        if isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                return "Not Available"
            if abs(value) >= 1_000_000:
                return f"{value:.3e}"
            if abs(value) >= 100:
                return f"{value:.4f}"
            if abs(value) >= 1:
                return f"{value:.4f}"
            if abs(value) >= 0.01:
                return f"{value:.6f}"
            return f"{value:.8f}"

        if isinstance(value, int):
            return str(value)

        return str(value)

    @staticmethod
    def _flatten_columns(columns: Any) -> list[str]:
        """Flatten pandas column indexes and normalize headings for HTML tables."""
        flattened: list[str] = []
        for column in columns:
            if isinstance(column, tuple):
                parts = [str(part).strip() for part in column if str(part).strip()]
                flattened.append(" ".join(parts) if parts else "Column")
            else:
                text = str(column).strip()
                flattened.append(text if text else "Column")
        return flattened

    @classmethod
    def _df_to_html_table(cls, df: pd.DataFrame, max_rows: int = 20) -> str:
        """Convert a DataFrame to a cleaned HTML table."""
        if df.empty:
            return "<p><em>No data available.</em></p>"

        display_df = df.head(max_rows).copy()
        display_df.columns = cls._flatten_columns(display_df.columns)

        for col in display_df.columns:
            display_df[col] = display_df[col].map(cls._format_report_value)

        html = display_df.to_html(
            classes="data-table",
            border=0,
            escape=True,
            index=False,
        )
        html = re.sub(r'\s*style="[^"]*"', "", html)
        html = re.sub(r'(?i)\b(?:nan|none|nat)\b', "Not Available", html)
        html = html.replace("\n", "")
        if len(df) > max_rows:
            html += f'<p class="table-note">Showing {max_rows} of {len(df)} rows.</p>'
        return f'<div class="table-scroll">{html}</div>'

    @staticmethod
    def _fig_to_base64(fig) -> str:
        """Convert a matplotlib figure to a base64-encoded PNG string.

        Parameters
        ----------
        fig : matplotlib.figure.Figure
            The figure to convert.

        Returns
        -------
        str
            A base64-encoded PNG string.
        """
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
        buf.seek(0)
        img_str = base64.b64encode(buf.read()).decode("utf-8")
        buf.close()
        return img_str

    def _clean_series_frame(
        self, column: str
    ) -> tuple[pd.Series, pd.Series, bool] | None:
        """Return a clean numeric series and its x-axis values."""
        if self.df is None or column not in self.df.columns:
            return None
        numeric = as_series(pd.to_numeric(as_series(self.df[column]), errors="coerce"))
        numeric = numeric.replace([float("inf"), float("-inf")], float("nan"))
        mask = numeric.notna()
        if not bool(mask.any()):
            return None
        x_values, x_is_date = self._chart_time_axis(self.df)
        all_x = pd.Series(x_values, index=self.df.index)
        x_axis = pd.Series(all_x.to_numpy()[mask.to_numpy()])
        series = numeric[mask].reset_index(drop=True)
        return series, x_axis, x_is_date

    def _drawdown_chart(self) -> str:
        """Build a drawdown-from-peak chart for the price column."""
        if self.df is None:
            return ""
        column = self._price_column(self.df)
        if column is None:
            return ""
        frame = self._clean_series_frame(column)
        if frame is None:
            return ""
        try:
            plt = self._pyplot()
        except ImportError:
            return ""
        from matplotlib.ticker import FuncFormatter

        prices, x_axis, x_is_date = frame
        drawdown = prices / prices.cummax() - 1.0
        if not drawdown.notna().any():
            return ""
        colors = self._CHART_PALETTE
        x_plot = x_axis.to_numpy()
        y_plot = drawdown.to_numpy()
        fig, ax = plt.subplots(figsize=(10, 3.0))
        ax.fill_between(
            x_plot, y_plot, 0, color=colors["secondary"], alpha=0.16, linewidth=0
        )
        ax.plot(x_plot, y_plot, color=colors["secondary"], linewidth=1.3)
        self._chart_axis(
            ax, "Drawdown from prior peak", "Drawdown", date_axis=x_is_date
        )
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda value, _pos: f"{value:.0%}")
        )
        label = column.replace("_", " ")
        return self._figure_html(
            self._finish_chart(fig, plt),
            f"Drawdown from prior peak for {label} line chart",
            "Drawdown from prior peak",
            f"Percent fall from the highest {label} value seen so far in the "
            "sample.",
            wide=True,
        )

    def _distribution_charts(self) -> list[str]:
        """Build a period-return histogram and a Monte Carlo percentile chart."""
        cards: list[str] = []
        if self.df is None:
            return cards
        column = self._price_column(self.df)
        if column is None:
            return cards
        frame = self._clean_series_frame(column)
        if frame is None:
            return cards
        try:
            plt = self._pyplot()
        except ImportError:
            return cards
        from matplotlib.lines import Line2D
        from matplotlib.ticker import FuncFormatter

        colors = self._CHART_PALETTE
        prices, _x_axis, _x_is_date = frame
        returns = (
            prices.pct_change()
            .replace([float("inf"), float("-inf")], float("nan"))
            .dropna()
        )
        if len(returns) >= 5:
            fig, ax = plt.subplots(figsize=(5.6, 2.9))
            bins = min(40, max(10, int(len(returns) ** 0.5) * 2))
            ax.hist(
                returns.to_numpy(),
                bins=bins,
                color=colors["bar"],
                edgecolor=colors["paper"],
                linewidth=0.6,
            )
            ax.axvline(0.0, color=colors["ink"], linewidth=0.9)
            handles: list[Any] = []
            legend_labels: list[str] = []
            var = getattr(self.probability_result, "var", None)
            if isinstance(var, (int, float)) and math.isfinite(float(var)):
                ax.axvline(
                    float(var), color=colors["secondary"], linewidth=1.1, linestyle="--"
                )
                handles.append(
                    Line2D([0], [0], color=colors["secondary"], linewidth=1.1, linestyle="--")
                )
                legend_labels.append(f"VaR 95% ({float(var):.1%})")
            cvar = getattr(self.probability_result, "cvar", None)
            if isinstance(cvar, (int, float)) and math.isfinite(float(cvar)):
                ax.axvline(
                    float(cvar), color=colors["accent"], linewidth=1.1, linestyle=":"
                )
                handles.append(
                    Line2D([0], [0], color=colors["accent"], linewidth=1.1, linestyle=":")
                )
                legend_labels.append(f"CVaR 95% ({float(cvar):.1%})")
            self._chart_axis(ax, "Distribution of period returns", "Periods")
            ax.xaxis.set_major_formatter(
                FuncFormatter(lambda value, _pos: f"{value:.0%}")
            )
            if handles:
                legend = ax.legend(
                    handles, legend_labels, frameon=False, fontsize=8, loc="upper left"
                )
                for item in legend.get_texts():
                    item.set_color(colors["muted"])
            cards.append(
                self._figure_html(
                    self._finish_chart(fig, plt),
                    "Histogram of period returns with tail risk lines",
                    "Distribution of period returns",
                    "Histogram of simple period returns from the price column. "
                    "Dashed and dotted lines mark the 95% Value at Risk and CVaR "
                    "levels when available.",
                )
            )

        monte_carlo = getattr(self.risk_analytics, "monte_carlo", None) or {}
        raw_values = [
            monte_carlo.get("q05"),
            monte_carlo.get("median_return"),
            monte_carlo.get("mean_return"),
            monte_carlo.get("q95"),
        ]
        if all(
            isinstance(value, (int, float)) and math.isfinite(float(value))
            for value in raw_values
        ):
            numbers = [float(value) for value in raw_values]
            labels = ["5th pct", "Median", "Mean", "95th pct"]
            fig, ax = plt.subplots(figsize=(5.6, 2.9))
            bar_colors = [
                colors["secondary"] if value < 0 else colors["bar"] for value in numbers
            ]
            ax.bar(range(len(numbers)), numbers, color=bar_colors, width=0.62)
            ax.axhline(0.0, color=colors["ink"], linewidth=0.9)
            self._chart_axis(
                ax, "Monte Carlo terminal return percentiles", "Terminal return"
            )
            ax.set_xticks(range(len(numbers)), labels)
            ax.yaxis.set_major_formatter(
                FuncFormatter(lambda value, _pos: f"{value:.0%}")
            )
            horizon = monte_carlo.get("horizon_steps")
            horizon_text = f" over {horizon} periods" if horizon else ""
            cards.append(
                self._figure_html(
                    self._finish_chart(fig, plt),
                    "Bar chart of Monte Carlo terminal return percentiles",
                    "Monte Carlo terminal return percentiles",
                    f"Simulated terminal returns{horizon_text}: 5th percentile, "
                    "median, mean, and 95th percentile. The simulation assumes "
                    "normal period returns with constant mean and covariance.",
                )
            )
        return cards

    def _predictive_chart(self) -> str:
        """Build a gross cumulative return chart for the walk-forward forecast."""
        result = self.predictive_result
        if result is None or not getattr(result, "n_predictions", 0):
            return ""
        if self.df is None:
            return ""
        column = getattr(result, "column", "") or self._price_column(self.df)
        if not column:
            return ""
        frame = self._clean_series_frame(column)
        if frame is None:
            return ""
        try:
            plt = self._pyplot()
        except ImportError:
            return ""

        prices, x_axis, x_is_date = frame
        returns = (
            prices.pct_change()
            .replace([float("inf"), float("-inf")], float("nan"))
            .dropna()
        )
        train_window = int(getattr(result, "train_window", 0) or 0)
        if train_window < 5 or len(returns) <= train_window:
            return ""
        forecast = returns.rolling(train_window).mean().shift(1)
        pairs = pd.DataFrame(
            {"realised": returns, "forecast": forecast}
        ).iloc[train_window:].dropna()
        if pairs.empty:
            return ""
        positions = (pairs["forecast"] > 0).astype(float)
        strategy = (1.0 + positions * pairs["realised"]).cumprod()
        buy_hold = (1.0 + pairs["realised"]).cumprod()
        x_plot = x_axis.iloc[pairs.index.to_numpy()].to_numpy()
        colors = self._CHART_PALETTE
        fig, ax = plt.subplots(figsize=(10, 3.2))
        ax.plot(
            x_plot, buy_hold.to_numpy(), color=colors["accent"], linewidth=1.3, label="Buy and hold"
        )
        ax.plot(
            x_plot,
            strategy.to_numpy(),
            color=colors["primary"],
            linewidth=1.6,
            label=str(getattr(result, "model", "Forecast")),
        )
        ax.axhline(1.0, color=colors["rule"], linewidth=1.0)
        self._chart_axis(
            ax, "Out-of-sample growth of 1 (gross)", "Growth of 1", date_axis=x_is_date
        )
        legend = ax.legend(frameon=False, fontsize=8, loc="upper left")
        for item in legend.get_texts():
            item.set_color(colors["muted"])
        return self._figure_html(
            self._finish_chart(fig, plt),
            "Out-of-sample growth of 1 for the forecast rule and buy and hold",
            "Out-of-sample growth",
            "Cumulative growth of 1 from the forecast rule (long when the "
            "forecast is positive, cash otherwise) and from buy and hold. Both "
            "lines are gross of costs and match the gross simulation table.",
            wide=True,
        )

    def _equity_chart(self, equity: Any) -> str:
        """Build a line chart of the backtest equity curve."""
        try:
            plt = self._pyplot()
        except ImportError:
            return ""
        from matplotlib.ticker import FuncFormatter

        values = pd.to_numeric(pd.Series(equity), errors="coerce")
        values = values.replace([float("inf"), float("-inf")], float("nan")).dropna()
        if values.empty:
            return ""
        index = values.index
        x: Any = index
        x_is_date = False
        if isinstance(index, pd.DatetimeIndex) or any(
            isinstance(item, str) for item in list(index[:5])
        ):
            parsed = pd.to_datetime(index, errors="coerce")
            if pd.notna(pd.Series(parsed)).any():
                x = parsed
                x_is_date = True
        colors = self._CHART_PALETTE
        y_plot = values.to_numpy()
        fig, ax = plt.subplots(figsize=(10, 3.2))
        ax.fill_between(
            x, y_plot, float(values.min()), color=colors["bar"], alpha=0.25, linewidth=0
        )
        ax.plot(x, y_plot, color=colors["primary"], linewidth=1.6)
        self._chart_axis(ax, "Equity curve", "Account value", date_axis=x_is_date)
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda value, _pos: f"{value:,.0f}")
        )
        return self._figure_html(
            self._finish_chart(fig, plt),
            "Backtest equity curve line chart",
            "Equity curve",
            "Account value across the backtest, net of commissions and using "
            "fill prices for slippage.",
            wide=True,
        )

    # ------------------------------------------------------------------
    # Section generators
    # ------------------------------------------------------------------

    def _section_executive_summary(self) -> str:
        """Generate a concise executive summary based on the actual computed results."""
        parts = ["<h2>Executive Summary</h2>"]
        findings = getattr(self.statistical_result, "findings", None) or []
        verdict_counts: dict[str, int] = {}
        for finding in findings:
            key = self._verdict_key(getattr(finding, "verdict", "unclear"))
            verdict_counts[key] = verdict_counts.get(key, 0) + 1

        lede_bits: list[str] = []
        if self.df is not None:
            lede_bits.append(
                f"This report examines {len(self.df)} rows across "
                f"{len(self.df.columns)} columns."
            )
        if self.dataset_metadata and isinstance(self.dataset_metadata, dict):
            dataset_type = self.dataset_metadata.get("dataset_type")
            if dataset_type is not None and not self._is_missing_report_value(dataset_type):
                lede_bits.append(f"Dataset type: {dataset_type}.")
        if findings:
            supported_count = verdict_counts.get("supported", 0)
            lede_bits.append(
                f"Of {len(findings)} statistical findings, {supported_count} "
                f"{'is' if supported_count == 1 else 'are'} supported after "
                "multiple-testing adjustment."
            )

        blocks: list[str] = []
        if findings:
            supported = [
                finding
                for finding in findings
                if self._verdict_key(getattr(finding, "verdict", "unclear")) == "supported"
            ]
            weak = [
                finding
                for finding in findings
                if self._verdict_key(getattr(finding, "verdict", "unclear")) == "weak"
            ]
            if supported:
                items = "".join(
                    f"<li>{self._html_text(self._clip_text(getattr(f, 'claim', ''), 90))}"
                    f" (q = {self._html_text(self._format_optional_number(getattr(f, 'q_value', None)))})</li>"
                    for f in supported[:3]
                )
                blocks.append(
                    '<div class="summary-block"><h3>What the data supports</h3>'
                    f"<ul>{items}</ul></div>"
                )
            else:
                blocks.append(
                    '<div class="summary-block"><h3>What the data supports</h3>'
                    "<p>No finding passed both the interval and the q-value rule.</p></div>"
                )
            if weak:
                items = "".join(
                    f"<li>{self._html_text(self._clip_text(getattr(f, 'claim', ''), 90))}"
                    f" (q = {self._html_text(self._format_optional_number(getattr(f, 'q_value', None)))})</li>"
                    for f in weak[:3]
                )
                blocks.append(
                    '<div class="summary-block"><h3>Weak signals</h3>'
                    f"<ul>{items}</ul></div>"
                )
            else:
                blocks.append(
                    '<div class="summary-block"><h3>Weak signals</h3>'
                    "<p>No partial signals were flagged in this sample.</p></div>"
                )

        risk_items: list[str] = []
        if self.risk_result is not None:
            drawdown = self._format_percent(getattr(self.risk_result, "max_drawdown", None))
            if drawdown is not None:
                risk_items.append(f"Max drawdown: {drawdown}")
            vol = self._format_percent(getattr(self.risk_result, "historical_volatility", None))
            if vol is not None:
                risk_items.append(f"Historical volatility: {vol}")
        if self.probability_result is not None:
            var = self._format_percent(getattr(self.probability_result, "var", None))
            if var is not None:
                risk_items.append(f"Value at Risk: {var}")
            cvar = self._format_percent(getattr(self.probability_result, "cvar", None))
            if cvar is not None:
                risk_items.append(f"CVaR: {cvar}")
        if self.signals:
            pos = sum(1 for s in self.signals if getattr(s, "direction", None) == "positive")
            neg = sum(1 for s in self.signals if getattr(s, "direction", None) == "negative")
            risk_items.append(
                f"Signals: {pos} positive, {neg} negative, "
                f"{len(self.signals) - pos - neg} neutral"
            )
        if self.recommendations:
            risk_items.append(f"Recommendations: {len(self.recommendations)} actionable items")
        if risk_items:
            items = "".join(f"<li>{self._html_text(text)}</li>" for text in risk_items)
            blocks.append(
                '<div class="summary-block"><h3>Risk at a glance</h3>'
                f"<ul>{items}</ul></div>"
            )

        if not lede_bits and not blocks:
            parts.append(
                "<p><em>Executive summary unavailable because no analysis results were generated for this dataset.</em></p>"
            )
            return "\n".join(parts)

        if lede_bits:
            parts.append(f'<p class="lede">{self._html_text(" ".join(lede_bits))}</p>')
        if findings:
            parts.append(self._verdict_overview(findings))
        if blocks:
            parts.append(f'<div class="summary-grid">{"".join(blocks)}</div>')

        return "\n".join(parts)

    @classmethod
    def _format_metadata_value(cls, value: Any) -> Any:
        """Render metadata values in a human-readable, report-safe form."""
        formatted = cls._format_report_value(value)
        return formatted if formatted != "Not Available" else "Not Available"

    @classmethod
    def _format_metadata_label(cls, key: Any) -> str:
        """Turn a metadata key into a readable row label."""
        text = str(key).strip()
        label = cls._METADATA_LABELS.get(text.lower())
        if label:
            return label
        cleaned = text.replace("_", " ").strip()
        return cleaned[:1].upper() + cleaned[1:] if cleaned else "Field"

    def _section_dataset_metadata(self) -> str:
        """Generate the dataset metadata section."""
        parts = ["<h2>Dataset Metadata</h2>"]

        if self.dataset_metadata:
            rows = []
            for key, value in self.dataset_metadata.items():
                if value is None:
                    continue
                if key == "confidence" and isinstance(value, (int, float)):
                    formatted_value = f"{float(value) * 100:.1f}%"
                else:
                    formatted_value = self._format_metadata_value(value)
                rows.append(
                    f"<tr><td>{self._html_text(self._format_metadata_label(key))}</td>"
                    f"<td>{self._html_text(formatted_value)}</td></tr>"
                )
            if rows:
                parts.append(f"<table class='metadata-table'>{''.join(rows)}</table>")
            else:
                parts.append("<p><em>No dataset metadata available.</em></p>")
        elif self.df is not None:
            rows = [
                f"<tr><td>Rows</td><td>{len(self.df)}</td></tr>",
                f"<tr><td>Columns</td><td>{len(self.df.columns)}</td></tr>",
                (
                    "<tr><td>Column Names</td><td>"
                    f"{self._html_text(', '.join(str(column) for column in self.df.columns))}"
                    "</td></tr>"
                ),
            ]
            if "system_time" in self.df.columns:
                rows.append(
                    f"<tr><td>Date Range</td><td>"
                    f"{self._html_text(self.df['system_time'].min())} to "
                    f"{self._html_text(self.df['system_time'].max())}</td></tr>"
                )
            parts.append(f"<table class='metadata-table'>{''.join(rows)}</table>")
        else:
            parts.append("<p><em>No dataset metadata available.</em></p>")

        return "\n".join(parts)

    def _section_mathematical_summary(self) -> str:
        """Generate the mathematical summary section.

        This section displays results from the :class:`~math_engine.math_engine.MathEngine`,
        which runs a wide range of mathematical analyses (descriptive
        statistics, linear algebra, optimization, probability models,
        stochastic processes, information theory, spectral analysis,
        hypothesis tests, fractal analysis, and math utilities).
        """
        parts = ["<h2>Mathematical Summary</h2>"]

        if self.math_engine_result is None:
            parts.append("<p><em>No mathematical analysis available.</em></p>")
            return "\n".join(parts)

        if not isinstance(self.math_engine_result, dict):
            parts.append("<p><em>Mathematical results are not in the expected format.</em></p>")
            return "\n".join(parts)

        if not self.math_engine_result:
            parts.append("<p><em>No mathematical analyses were executed.</em></p>")
            return "\n".join(parts)

        # Build a summary table of all math results
        show_interpretation = any(
            self._is_math_result(result)
            and bool(str(getattr(result, "interpretation", "") or "").strip())
            for result in self.math_engine_result.values()
        )
        math_data = []
        for name, result in self.math_engine_result.items():
            is_result = self._is_math_result(result)
            value = result.value if is_result else result
            row = {
                "Analysis": str(name).replace("_", " "),
                "Value": self._format_math_value(value),
            }
            if show_interpretation:
                interpretation = getattr(result, "interpretation", "") if is_result else ""
                row["Interpretation"] = self._clip_text(interpretation, 170)
            math_data.append(row)

        parts.append(
            '<p class="section-intro">The math engine ran '
            f"{len(math_data)} checks, covering descriptive statistics, linear "
            "algebra, optimization, probability, stochastic processes, "
            "information theory, spectral analysis, and hypothesis tests. "
            "Open the table to see every result.</p>"
        )

        # Collect warnings if any
        warnings = []
        for name, result in self.math_engine_result.items():
            if self._is_math_result(result) and getattr(result, "warnings", None):
                for w in result.warnings:
                    warnings.append(
                        f"<li><strong>{self._html_text(name)}</strong>: "
                        f"{self._html_text(w)}</li>"
                    )

        appendix_parts = [
            (
                '<details class="appendix"><summary>View all '
                f"{len(math_data)} mathematical checks</summary>"
            )
        ]
        if math_data:
            appendix_parts.append(
                self._df_to_html_table(pd.DataFrame(math_data), max_rows=len(math_data))
            )
        if warnings:
            appendix_parts.append("<h3>Warnings</h3><ul>")
            appendix_parts.extend(warnings)
            appendix_parts.append("</ul>")
        appendix_parts.append("</details>")
        parts.append("".join(appendix_parts))

        return "\n".join(parts)

    def _section_statistical_analysis(self) -> str:
        """Generate the statistical analysis section."""
        parts = ["<h2>Statistical Analysis</h2>"]

        if self.statistical_result is None:
            parts.append("<p><em>No statistical analysis available.</em></p>")
            return "\n".join(parts)

        # Evidence findings: estimates, uncertainty, and adjusted significance.
        findings = getattr(self.statistical_result, "findings", None)
        if findings:
            parts.append("<h3>Evidence Findings</h3>")
            parts.append(
                "<p>Each finding shows the estimate, its 95% block-bootstrap "
                "interval, the raw p-value, and the Benjamini-Hochberg adjusted "
                "q-value used across the tested columns. Hover a claim to read the "
                "full interpretation.</p>"
            )
            parts.append(self._render_findings_table(findings))
            parts.append(
                '<p class="legend">How verdicts work: '
                f'{self._verdict_badge("supported")} the rule for the test passes. '
                "Mean and serial-correlation findings need q &lt; 0.05 and a 95% "
                "interval that excludes zero. Normality (Jarque-Bera) findings "
                "need only q &lt; 0.05. "
                f'{self._verdict_badge("weak")} one of the two conditions holds. '
                f'{self._verdict_badge("not_supported")} no condition holds. '
                f'{self._verdict_badge("unclear")} too few observations.</p>'
            )

        # Summary statistics
        summary = getattr(self.statistical_result, "summary", None)
        if summary is not None:
            summary_df = None
            if isinstance(summary, pd.DataFrame):
                summary_df = summary.copy()
            elif isinstance(summary, dict):
                summary_df = pd.DataFrame(summary).T
            elif hasattr(summary, "to_frame"):
                summary_df = summary.to_frame().T
            if summary_df is not None and not summary_df.empty:
                summary_df = summary_df.reset_index()
                summary_columns = list(summary_df.columns)
                summary_columns[0] = "Column"
                summary_df.columns = summary_columns
                parts.append("<h3>Summary Statistics</h3>")
                parts.append(self._df_to_html_table(summary_df))

        # Skewness and Kurtosis
        skewness = getattr(self.statistical_result, "skewness", None)
        kurtosis = getattr(self.statistical_result, "kurtosis", None)
        if skewness:
            parts.append("<h3>Distribution Shape</h3>")
            shape_data = []
            for col in skewness:
                shape_data.append(
                    {
                        "Column": col,
                        "Skewness": skewness[col],
                        "Kurtosis": (
                            kurtosis.get(col, float("nan"))
                            if isinstance(kurtosis, dict)
                            else float("nan")
                        ),
                    }
                )
            parts.append(self._df_to_html_table(pd.DataFrame(shape_data)))

        # Entropy
        entropy = getattr(self.statistical_result, "entropy", None)
        if entropy:
            parts.append("<h3>Shannon Entropy</h3>")
            entropy_data = [{"Column": k, "Entropy": v} for k, v in entropy.items()]
            parts.append(self._df_to_html_table(pd.DataFrame(entropy_data)))

        # Autocorrelation
        autocorrelation = getattr(self.statistical_result, "autocorrelation", None)
        if autocorrelation:
            parts.append("<h3>Autocorrelation (Lag-1)</h3>")
            autocorr_data = [
                {"Column": k, "Autocorrelation": v} for k, v in autocorrelation.items()
            ]
            parts.append(self._df_to_html_table(pd.DataFrame(autocorr_data)))

        # Correlation matrix
        if not self.statistical_result.correlation_matrix.empty:
            corr_df = self.statistical_result.correlation_matrix.round(4).copy()
            corr_df = corr_df.reset_index()
            corr_columns = list(corr_df.columns)
            corr_columns[0] = "Column"
            corr_df.columns = corr_columns
            parts.append("<h3>Correlation Matrix</h3>")
            parts.append(self._df_to_html_table(corr_df))

        return "\n".join(parts)

    def _section_risk_analysis(self) -> str:
        """Generate the risk analysis section."""
        parts = ["<h2>Risk Analysis</h2>"]

        if self.risk_result is None:
            parts.append("<p><em>No risk analysis available.</em></p>")
            return "\n".join(parts)

        expected_shortfall = getattr(self.risk_result, "expected_shortfall", None)
        if expected_shortfall is None:
            expected_shortfall = getattr(self.risk_result, "cvar_cva_value", None)
        rolling_window = getattr(self.risk_result, "rolling_drawdown_window", None) or 20
        risk_rows = [
            (
                "Max Drawdown",
                self._format_percent(getattr(self.risk_result, "max_drawdown", None)),
            ),
            (
                "Sortino Ratio",
                self._format_metric_number(getattr(self.risk_result, "sortino_ratio", None)),
            ),
            (
                "Calmar Ratio",
                self._format_metric_number(getattr(self.risk_result, "calmar_ratio", None)),
            ),
            ("Beta", self._format_metric_number(getattr(self.risk_result, "beta", None))),
            (
                "Historical Volatility",
                self._format_percent(getattr(self.risk_result, "historical_volatility", None)),
            ),
            (
                "Tracking Error",
                self._format_percent(getattr(self.risk_result, "tracking_error", None)),
            ),
            (
                "Expected Shortfall (95%)",
                self._format_percent(expected_shortfall),
            ),
            (
                "Downside Deviation (annualized)",
                self._format_percent(getattr(self.risk_result, "downside_deviation", None)),
            ),
            (
                "Max Drawdown Recovery Time",
                self._format_periods(getattr(self.risk_result, "max_recovery_time", None)),
            ),
            (
                "Longest Recovery Time",
                self._format_periods(getattr(self.risk_result, "longest_recovery_time", None)),
            ),
            (
                f"Worst Rolling Drawdown ({rolling_window}-period window)",
                self._format_percent(
                    getattr(self.risk_result, "worst_rolling_drawdown", None)
                ),
            ),
        ]
        risk_data = [
            {"Metric": label, "Value": "Not Available" if value is None else value}
            for label, value in risk_rows
        ]
        parts.append(
            '<p class="section-intro">Drawdown, volatility, tracking error, expected '
            "shortfall, downside deviation, and rolling drawdown are shown as "
            "percentages. Sortino, Calmar, and beta are shown as ratios. Recovery "
            "times are shown in observation periods.</p>"
        )
        parts.append(self._df_to_html_table(pd.DataFrame(risk_data)))
        drawdown_chart = self._drawdown_chart()
        if drawdown_chart:
            parts.append('<div class="chart-grid">' + drawdown_chart + "</div>")

        analytics = self.risk_analytics
        if analytics is not None:
            scenarios = getattr(analytics, "stress_scenarios", None) or []
            parts.append("<h3>Stress and Historical Scenario Analysis</h3>")
            if scenarios:
                scenario_rows = [
                    {
                        "Scenario": row.get("scenario", ""),
                        "Horizon (periods)": row.get("horizon_periods", ""),
                        "Cumulative return": self._format_percent(
                            row.get("cumulative_return"), 2
                        )
                        or "Not Available",
                        "Per-period return": self._format_percent(
                            row.get("per_period_return"), 2
                        )
                        or "Not Available",
                    }
                    for row in scenarios
                ]
                parts.append(self._df_to_html_table(pd.DataFrame(scenario_rows)))
                parts.append(
                    '<p class="table-note">Historical scenarios show the worst '
                    "windows in this sample. Sigma scenarios apply a fixed down move "
                    "of two or three standard deviations below the mean period "
                    "return. They are not forecasts.</p>"
                )
            else:
                parts.append(
                    "<p><em>No stress scenarios were computed for this return series.</em></p>"
                )

            monte_carlo = getattr(analytics, "monte_carlo", None) or {}
            parts.append("<h3>Monte Carlo Portfolio Simulation</h3>")
            if monte_carlo:
                monte_rows = [
                    ("Horizon (periods)", str(monte_carlo.get("horizon_steps", "Not Available"))),
                    ("Scenarios", str(monte_carlo.get("n_scenarios", "Not Available"))),
                    ("Seed", str(monte_carlo.get("seed", "Not Available"))),
                    (
                        "Mean terminal return",
                        self._format_percent(monte_carlo.get("mean_return"), 2),
                    ),
                    (
                        "Median terminal return",
                        self._format_percent(monte_carlo.get("median_return"), 2),
                    ),
                    (
                        "5th percentile terminal return",
                        self._format_percent(monte_carlo.get("q05"), 2),
                    ),
                    (
                        "95th percentile terminal return",
                        self._format_percent(monte_carlo.get("q95"), 2),
                    ),
                    ("VaR (95%)", self._format_percent(monte_carlo.get("var"), 2)),
                    ("CVaR (95%)", self._format_percent(monte_carlo.get("cvar"), 2)),
                    (
                        "Probability of loss",
                        self._format_percent(monte_carlo.get("probability_of_loss"), 1),
                    ),
                ]
                monte_data = [
                    {"Metric": label, "Value": value if value is not None else "Not Available"}
                    for label, value in monte_rows
                ]
                parts.append(self._df_to_html_table(pd.DataFrame(monte_data)))
                parts.append(
                    '<p class="table-note">Terminal returns come from seeded '
                    "simulated paths that assume normal period returns with constant "
                    "mean and covariance. Real returns can have fatter tails.</p>"
                )
            else:
                parts.append(
                    "<p><em>Monte Carlo simulation was not available for this return series.</em></p>"
                )

            distribution_charts = self._distribution_charts()
            if distribution_charts:
                parts.append(
                    '<div class="chart-grid">'
                    + "".join(distribution_charts)
                    + "</div>"
                )

            parts.append("<h3>Correlation and Covariance of Returns</h3>")
            correlation_columns = getattr(analytics, "correlation_columns", None) or []
            if correlation_columns:
                corr_df = pd.DataFrame.from_dict(
                    getattr(analytics, "correlation_matrix", {}) or {},
                    orient="index",
                )
                cov_df = pd.DataFrame.from_dict(
                    getattr(analytics, "covariance_matrix", {}) or {},
                    orient="index",
                )
                parts.append(
                    f"<p class='table-note'>{getattr(analytics, 'n_matrix_observations', 0)} "
                    "aligned observations across: "
                    f"{self._html_text(', '.join(correlation_columns))}.</p>"
                )
                parts.append("<h3>Correlation Matrix</h3>")
                parts.append(self._df_to_html_table(corr_df.round(4), max_rows=len(corr_df)))
                parts.append("<h3>Covariance Matrix</h3>")
                parts.append(self._df_to_html_table(cov_df.round(6), max_rows=len(cov_df)))
            else:
                parts.append(
                    "<p><em>Correlation and covariance were not available for this "
                    "dataset. They need at least two numeric return series with three "
                    "or more aligned observations.</em></p>"
                )

            warnings = getattr(analytics, "warnings", None) or []
            if warnings:
                items = "".join(f"<li>{self._html_text(item)}</li>" for item in warnings)
                parts.append(f'<ul class="limits-list">{items}</ul>')

        return "\n".join(parts)

    def _section_probability_analysis(self) -> str:
        """Generate the probability analysis section."""
        parts = ["<h2>Probability Analysis</h2>"]

        if self.probability_result is None:
            parts.append("<p><em>No probability analysis available.</em></p>")
            return "\n".join(parts)

        level = getattr(self.probability_result, "confidence_level", None)
        if isinstance(level, (int, float)) and math.isfinite(float(level)):
            level_text = f"{float(level):.0%}"
            ci_prefix = f"Mean Return {level_text} CI"
        else:
            level_text = "Not Available"
            ci_prefix = "Mean Return CI"
        bootstrap_means = getattr(self.probability_result, "bootstrap_means", None)
        bootstrap_count = (
            len(bootstrap_means)
            if bootstrap_means is not None and hasattr(bootstrap_means, "__len__")
            else "Not Available"
        )
        prob_rows = [
            (
                "Value at Risk (VaR)",
                self._format_percent(getattr(self.probability_result, "var", None)),
            ),
            (
                "Conditional VaR (CVaR)",
                self._format_percent(getattr(self.probability_result, "cvar", None)),
            ),
            (
                f"{ci_prefix} Lower",
                self._format_percent(getattr(self.probability_result, "ci_lower", None)),
            ),
            (
                f"{ci_prefix} Upper",
                self._format_percent(getattr(self.probability_result, "ci_upper", None)),
            ),
            ("Confidence Level", level_text),
            ("Bootstrap Samples", bootstrap_count),
        ]
        prob_data = [
            {"Metric": label, "Value": "Not Available" if value is None else value}
            for label, value in prob_rows
        ]
        parts.append(
            '<p class="section-intro">All figures are shown as percentages, except '
            "the sample count. The confidence interval is a bootstrap interval for "
            "the mean return, not for Value at Risk.</p>"
        )
        parts.append(self._df_to_html_table(pd.DataFrame(prob_data)))

        return "\n".join(parts)

    def _section_predictive_validation(self) -> str:
        """Render walk-forward out-of-sample predictive validation."""
        parts = ["<h2>Predictive Validation</h2>"]
        result = self.predictive_result
        if result is None:
            parts.append(
                "<p><em>Predictive validation was not generated because the dataset "
                "did not provide a usable price series.</em></p>"
            )
            return "\n".join(parts)

        if not getattr(result, "n_predictions", 0):
            warnings = getattr(result, "warnings", None) or []
            detail = " ".join(str(item) for item in warnings) or (
                "Not enough observations to score a walk-forward forecast."
            )
            parts.append(f'<p class="section-intro">{self._html_text(detail)}</p>')
            return "\n".join(parts)

        parts.append(
            '<p class="section-intro">Walk-forward test of the '
            f"{self._html_text(getattr(result, 'model', 'Rolling mean return'))} "
            "forecast on "
            f"{self._html_text(getattr(result, 'column', 'price'))} returns. Each "
            "forecast uses only earlier observations and is scored on the next "
            "realised return. Benchmarks are a random walk (zero forecast) and an "
            "expanding mean, both scored on the same out-of-sample periods.</p>"
        )

        settings_rows = [
            {"Metric": "Price column", "Value": getattr(result, "column", "") or "Not Available"},
            {"Metric": "Return observations", "Value": str(getattr(result, "n_observations", 0))},
            {"Metric": "Out-of-sample predictions", "Value": str(getattr(result, "n_predictions", 0))},
            {"Metric": "Training window", "Value": str(getattr(result, "train_window", 0))},
            {"Metric": "Rolling window", "Value": str(getattr(result, "rolling_window", 0))},
        ]
        if getattr(result, "oos_start", "") or getattr(result, "oos_end", ""):
            settings_rows.append(
                {
                    "Metric": "Out-of-sample range",
                    "Value": f"{getattr(result, 'oos_start', '')} to {getattr(result, 'oos_end', '')}",
                }
            )
        parts.append(self._df_to_html_table(pd.DataFrame(settings_rows)))

        models = getattr(result, "models", None) or {}
        if models:
            rows = []
            for name, metrics in models.items():
                rows.append(
                    {
                        "Model": name,
                        "MAE": self._format_percent(metrics.get("mae"), 3) or "Not Available",
                        "RMSE": self._format_percent(metrics.get("rmse"), 3) or "Not Available",
                        "Bias": self._format_percent(metrics.get("bias"), 3) or "Not Available",
                        "Directional accuracy": self._format_percent(
                            metrics.get("directional_accuracy"), 1
                        ) or "Not Available",
                    }
                )
            parts.append("<h3>Out-of-Sample Forecast Error and Benchmarks</h3>")
            parts.append(
                '<p class="table-note">Errors are shown as percentages of one '
                "period's return. Lower MAE and RMSE are better. Directional "
                "accuracy is the share of periods where forecast and realised "
                "return have the same sign.</p>"
            )
            parts.append(self._df_to_html_table(pd.DataFrame(rows)))

        accuracy = getattr(result, "rolling_accuracy", None) or {}
        ic_stats = getattr(result, "rolling_ic", None) or {}
        stability = getattr(result, "signal_stability", None) or {}
        rolling_rows = [
            (
                "Mean rolling hit rate",
                self._format_percent(accuracy.get("mean"), 1),
            ),
            (
                "Lowest rolling hit rate",
                self._format_percent(accuracy.get("min"), 1),
            ),
            (
                "Highest rolling hit rate",
                self._format_percent(accuracy.get("max"), 1),
            ),
            (
                "Share of windows above 50%",
                self._format_percent(accuracy.get("share_above_half"), 1),
            ),
            (
                "Mean rolling information coefficient",
                self._format_optional_number(ic_stats.get("mean"), 4),
            ),
            (
                "Share of rolling IC positive",
                self._format_percent(ic_stats.get("share_positive"), 1),
            ),
            (
                "Sign persistence",
                self._format_percent(stability.get("sign_persistence"), 1),
            ),
            (
                "Share of periods long",
                self._format_percent(stability.get("share_long"), 1),
            ),
        ]
        rolling_data = [
            {"Metric": label, "Value": value if value is not None else "Not Available"}
            for label, value in rolling_rows
        ]
        parts.append("<h3>Rolling Predictive Accuracy and Signal Stability</h3>")
        parts.append(self._df_to_html_table(pd.DataFrame(rolling_data)))

        sub_periods = getattr(result, "sub_periods", None) or []
        if sub_periods:
            rows = [
                {
                    "Period": row.get("period", ""),
                    "Predictions": row.get("predictions", 0),
                    "Hit rate": self._format_percent(row.get("hit_rate"), 1) or "Not Available",
                    "RMSE": self._format_percent(row.get("rmse"), 3) or "Not Available",
                    "MAE": self._format_percent(row.get("mae"), 3) or "Not Available",
                }
                for row in sub_periods
            ]
            parts.append("<h3>Persistence Across the Out-of-Sample Period</h3>")
            parts.append(self._df_to_html_table(pd.DataFrame(rows)))

        trading = getattr(result, "trading_simulation", None) or {}
        if trading:
            trading_rows = [
                (
                    "Strategy total return (long/flat, gross)",
                    self._format_percent(trading.get("strategy_total_return"), 2),
                ),
                (
                    "Buy and hold total return (same window)",
                    self._format_percent(trading.get("buy_hold_total_return"), 2),
                ),
                (
                    "Excess total return (gross)",
                    self._format_percent(trading.get("excess_total_return"), 2),
                ),
                (
                    "Average long position",
                    self._format_percent(trading.get("average_position"), 1),
                ),
            ]
            trading_data = [
                {"Metric": label, "Value": value if value is not None else "Not Available"}
                for label, value in trading_rows
            ]
            parts.append("<h3>Gross Signal Check Against Buy and Hold</h3>")
            parts.append(self._df_to_html_table(pd.DataFrame(trading_data)))
            parts.append(
                '<p class="table-note">The long/flat rule holds the asset when the '
                "forecast is positive and stays in cash otherwise. It ignores "
                "commissions, slippage, taxes, and financing costs, so positive "
                "gross results are not proof of a tradable edge.</p>"
            )

        predictive_chart = self._predictive_chart()
        if predictive_chart:
            parts.append('<div class="chart-grid">' + predictive_chart + "</div>")

        warnings = getattr(result, "warnings", None) or []
        if warnings:
            items = "".join(f"<li>{self._html_text(item)}</li>" for item in warnings)
            parts.append(f'<h3>Limits</h3><ul class="limits-list">{items}</ul>')

        return "\n".join(parts)

    @staticmethod
    def _finding_kind(finding: Any) -> str:
        """Return the interpretation family for a finding."""
        text = (
            f"{getattr(finding, 'claim', '')} {getattr(finding, 'test', '')}"
        ).lower()
        if "normality" in text or "jarque" in text:
            return "normality"
        if "serial correlation" in text or "ljung" in text:
            return "serial_correlation"
        return "mean"

    def _interpretation_financial_meaning(self, finding: Any) -> str:
        """Translate one finding into a financial reading."""
        kind = self._finding_kind(finding)
        estimate = getattr(finding, "estimate", None)
        basis = str(getattr(finding, "basis", "") or "").replace("_", " ")
        if kind == "normality":
            metadata = getattr(finding, "metadata", None) or {}
            kurtosis = metadata.get("excess_kurtosis", estimate)
            skewness = metadata.get("skewness")
            parts = []
            if isinstance(kurtosis, (int, float)):
                parts.append(f"Excess kurtosis is {float(kurtosis):.3f}")
            if isinstance(skewness, (int, float)):
                parts.append(f"skewness is {float(skewness):.3f}")
            summary = "; ".join(parts) if parts else "The shape of the distribution differs from normal"
            text = (
                f"{summary}. Fat tails mean large moves happen more often than a "
                "normal distribution predicts, and skew means gains and losses are "
                "asymmetric. Risk models that assume normality can understate tail "
                "losses; historical VaR, expected shortfall, and stress scenarios are "
                "better suited to this series."
            )
            risk_result = self.risk_result
            if risk_result is not None:
                shortfall = getattr(risk_result, "expected_shortfall", None)
                if shortfall is None:
                    shortfall = getattr(risk_result, "cvar_cva_value", None)
                shortfall_text = self._format_percent(shortfall, 2)
                if shortfall_text is not None:
                    text += f" Observed expected shortfall (95%) is {shortfall_text} per period."
            return text

        if kind == "serial_correlation":
            if not isinstance(estimate, (int, float)) or not math.isfinite(float(estimate)):
                return "The serial-correlation estimate is not available."
            rho = float(estimate)
            if rho > 0:
                direction = "positive, which points to persistence or momentum"
            elif rho < 0:
                direction = "negative, which points to mean reversion"
            else:
                direction = "zero"
            magnitude = abs(rho)
            if magnitude < 0.05:
                strength = "very small"
            elif magnitude < 0.15:
                strength = "small"
            elif magnitude < 0.30:
                strength = "moderate"
            else:
                strength = "large"
            share = min(100.0, rho * rho * 100.0)
            return (
                f"Lag-1 autocorrelation of {basis or 'the series'} is {rho:.4f} "
                f"({direction}). The relation is {strength}: about {share:.1f}% of "
                "period-to-period variation is linearly tied to the previous period. "
                "Small values usually do not cover realistic trading costs."
            )

        if not isinstance(estimate, (int, float)) or not math.isfinite(float(estimate)):
            return "The mean estimate is not available."
        if basis == "simple return":
            per_period = self._format_percent(estimate, 3) or f"{float(estimate):.6g}"
            lower = getattr(finding, "ci_lower", None)
            upper = getattr(finding, "ci_upper", None)
            interval = ""
            if isinstance(lower, (int, float)) and isinstance(upper, (int, float)):
                lower_text = self._format_percent(lower, 3) or "n/a"
                upper_text = self._format_percent(upper, 3) or "n/a"
                interval = f" The 95% interval runs from {lower_text} to {upper_text} per period."
            return (
                f"Mean simple return is {per_period} per period.{interval} "
                "A positive mean suggests a drift in the sample, but the estimate is "
                "small relative to return volatility and excludes no risk, costs, or "
                "the possibility that the drift is zero in future data."
            )
        return (
            f"The mean level is {float(estimate):.6g} for basis '{basis or 'level'}'. "
            "This is a descriptive statement about the sample, not a return forecast "
            "and not evidence of profitability."
        )

    def _interpretation_strength(self, finding: Any) -> str:
        """Summarize the statistical strength in plain language."""
        kind = self._finding_kind(finding)
        estimate = self._format_optional_number(getattr(finding, "estimate", None))
        q_value = self._format_optional_number(getattr(finding, "q_value", None))
        lower = getattr(finding, "ci_lower", None)
        upper = getattr(finding, "ci_upper", None)
        interval = ""
        if isinstance(lower, (int, float)) and isinstance(upper, (int, float)):
            interval = (
                f"; 95% interval [{self._format_optional_number(lower)}, "
                f"{self._format_optional_number(upper)}]"
            )
        if kind == "normality":
            return (
                f"Estimate {estimate}; adjusted q-value {q_value}. Jarque-Bera has no "
                "interval, so this verdict uses the q-value only (rule: q only)."
            )
        return (
            f"Estimate {estimate}{interval}; adjusted q-value {q_value}. The verdict "
            "uses both the interval and the q-value (rule: q + 95% interval)."
        )

    def _finding_matches_predictive(self, finding: Any) -> bool:
        """Return True when the walk-forward test covers this finding's series."""
        result = self.predictive_result
        if result is None or not getattr(result, "n_predictions", 0):
            return False
        basis = str(getattr(finding, "basis", "") or "")
        column = str(getattr(finding, "column", "") or "")
        predictive_column = str(getattr(result, "column", "") or "")
        if basis != "simple_return":
            return False
        return not predictive_column or column == predictive_column

    def _predictive_scope_note(self, finding: Any) -> str:
        """Explain that the walk-forward test covers only one return series."""
        result = self.predictive_result
        predictive_column = getattr(result, "column", "") if result is not None else ""
        if predictive_column:
            return (
                f"Not tested for this series. The walk-forward check covers "
                f"{predictive_column} returns only."
            )
        return "Not tested for this series. No walk-forward check covers it."

    def _interpretation_persistence(self, finding: Any) -> str:
        """Describe persistence across the out-of-sample split."""
        if self._finding_kind(finding) == "normality":
            return (
                "Not tested. This is a distribution property, not a directional "
                "signal; check the shape on later data before relying on tail estimates."
            )
        if not self._finding_matches_predictive(finding):
            return self._predictive_scope_note(finding)
        result = self.predictive_result
        if result is None or not getattr(result, "n_predictions", 0):
            return "Not tested. No walk-forward split is available for this sample."
        sub_periods = getattr(result, "sub_periods", None) or []
        parts: list[str] = []
        for row in sub_periods:
            hit_rate = self._format_percent(row.get("hit_rate"), 1)
            if hit_rate is not None:
                parts.append(f"{row.get('period', 'Period')}: {hit_rate}")
        if not parts:
            return "Not tested. The walk-forward split produced no sub-period hit rates."
        hit_values = [row.get("hit_rate") for row in sub_periods if row.get("hit_rate") is not None]
        held_all = bool(hit_values) and all(value > 0.5 for value in hit_values)
        held_any = bool(hit_values) and any(value > 0.5 for value in hit_values)
        if held_all:
            tail = "Directional hit rate stayed above 50% in every split."
        elif held_any:
            tail = "Directional hit rate did not stay above 50% in every split."
        else:
            tail = "Directional hit rate stayed at or below 50% in every split."
        return f"Walk-forward directional hit rate: {'; '.join(parts)}. {tail}"

    def _interpretation_out_of_sample(self, finding: Any) -> str:
        """Describe whether the result survived out-of-sample scoring."""
        if self._finding_kind(finding) == "normality":
            return (
                "Not a forecast test. Re-check kurtosis and skewness on later data "
                "before relying on the tail estimate."
            )
        if not self._finding_matches_predictive(finding):
            return self._predictive_scope_note(finding)
        result = self.predictive_result
        if result is None or not getattr(result, "n_predictions", 0):
            return "Not tested. Walk-forward validation was not available."
        models = getattr(result, "models", None) or {}
        candidate = models.get(getattr(result, "model", "Rolling mean return"), {})
        random_walk = models.get("Random walk (zero forecast)", {})
        expanding = models.get("Expanding mean return", {})
        accuracy = candidate.get("directional_accuracy")
        accuracy_text = self._format_percent(accuracy, 1)
        parts: list[str] = []
        if accuracy_text is not None:
            parts.append(f"Directional accuracy was {accuracy_text} (50% is chance)")
        candidate_rmse = candidate.get("rmse")
        rw_rmse = random_walk.get("rmse")
        exp_rmse = expanding.get("rmse")
        if candidate_rmse is not None and rw_rmse is not None:
            comparison = "lower than" if candidate_rmse < rw_rmse else "not lower than"
            exp_text = f" and {exp_rmse:.6f} for an expanding mean" if exp_rmse is not None else ""
            parts.append(
                f"RMSE was {candidate_rmse:.6f}, {comparison} "
                f"{rw_rmse:.6f} for a random walk{exp_text}"
            )
        if not parts:
            return "Not tested. No out-of-sample metrics were available."
        return "; ".join(parts) + "."

    def _interpretation_trading(self, finding: Any) -> str:
        """Describe possible trading meaning without claiming profitability."""
        result = self.predictive_result
        if self._finding_kind(finding) == "normality":
            return (
                "Indirect: fat tails affect position sizing, stop losses, and margin "
                "risk more than directional signals. Large losses can cluster."
            )
        if not self._finding_matches_predictive(finding):
            predictive_column = (
                getattr(self.predictive_result, "column", "")
                if self.predictive_result is not None
                else ""
            )
            if predictive_column:
                return (
                    f"Unknown for this series. The walk-forward check covers "
                    f"{predictive_column} returns only."
                )
            return "Unknown for this series. No walk-forward check covers it."
        if result is None or not getattr(result, "n_predictions", 0):
            return "Unknown. There is no out-of-sample test to measure trading value."
        trading = getattr(result, "trading_simulation", None) or {}
        strategy = self._format_percent(trading.get("strategy_total_return"), 2)
        buy_hold = self._format_percent(trading.get("buy_hold_total_return"), 2)
        excess = self._format_percent(trading.get("excess_total_return"), 2)
        if strategy is None or buy_hold is None:
            return "Unknown. No gross signal check was available."
        excess_value = trading.get("excess_total_return")
        if isinstance(excess_value, (int, float)) and excess_value > 0:
            verdict = "beat buy and hold gross of costs"
        else:
            verdict = "did not beat buy and hold gross of costs"
        return (
            f"A long/flat rule on the forecast sign returned {strategy} gross versus "
            f"{buy_hold} for buy and hold over the same window (excess {excess}); it "
            f"{verdict}. Commissions, slippage, and taxes are not included."
        )

    @staticmethod
    def _interpretation_evidence_needed(finding: Any) -> str:
        """List the extra evidence needed before acting on a finding."""
        kind = ResearchReportGenerator._finding_kind(finding)
        if kind == "normality":
            return (
                "More observations across different market regimes, a comparison of "
                "tail estimates with historical VaR and expected shortfall, and a "
                "check that a small departure has practical size."
            )
        if kind == "serial_correlation":
            return (
                "Confirmation in out-of-sample forecasts, several assets, different "
                "lags, and a turnover and cost estimate before treating the relation "
                "as tradable."
            )
        basis = str(getattr(finding, "basis", "") or "")
        if basis != "simple_return":
            return (
                "A longer sample and a check that the level is stable across "
                "sub-periods. This is a descriptive statistic, not a return and "
                "not a tradable signal."
            )
        return (
            "A longer sample, a check that the drift holds in sub-periods, and "
            "net-of-cost estimates before treating the mean return as tradable."
        )

    def _section_research_interpretation(self) -> str:
        """Translate statistical findings into financial implications."""
        parts = ["<h2>Research Interpretation</h2>"]
        findings = getattr(self.statistical_result, "findings", None) or []
        if not findings:
            parts.append(
                "<p><em>Research interpretation was not generated because no "
                "statistical findings were available for this dataset.</em></p>"
            )
            return "\n".join(parts)

        parts.append(
            '<p class="section-intro">This section gives the financial reading '
            "for each finding, strongest first. Each card shows the result, the "
            "strength of the evidence, the out-of-sample checks, the possible "
            "trading meaning, and the evidence still needed. Statistical "
            "significance does not prove profitability.</p>"
        )

        priority = {"supported": 0, "weak": 1, "not_supported": 2, "unclear": 3}

        def _q_key(finding: Any) -> float:
            value = getattr(finding, "q_value", None)
            if isinstance(value, (int, float)) and math.isfinite(float(value)):
                return float(value)
            return 1.0

        ordered = sorted(
            findings,
            key=lambda f: (
                priority.get(self._verdict_key(getattr(f, "verdict", "unclear")), 3),
                _q_key(f),
            ),
        )
        shown = ordered[:8]
        for finding in shown:
            claim = self._html_text(getattr(finding, "claim", ""))
            badge = self._verdict_badge(getattr(finding, "verdict", "unclear"))
            cards = [
                ("What the result says", self._html_text(getattr(finding, "interpretation", "") or "Not Available")),
                ("Financial meaning", self._html_text(self._interpretation_financial_meaning(finding))),
                ("Strength of evidence", self._html_text(self._interpretation_strength(finding))),
                ("Persistence", self._html_text(self._interpretation_persistence(finding))),
                ("Out-of-sample survival", self._html_text(self._interpretation_out_of_sample(finding))),
                ("Potential trading significance", self._html_text(self._interpretation_trading(finding))),
                ("Additional evidence needed", self._html_text(self._interpretation_evidence_needed(finding))),
            ]
            grid = "".join(
                f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in cards
            )
            parts.append(
                '<div class="interp-card">'
                f'<div class="interp-head"><span class="interp-claim">{claim}</span>'
                f"{badge}</div>"
                f'<dl class="interp-grid">{grid}</dl>'
                "</div>"
            )

        if len(ordered) > len(shown):
            parts.append(
                f'<p class="table-note">Showing {len(shown)} of {len(ordered)} '
                "findings, ordered by verdict strength and q-value. The full table is "
                "in Statistical Analysis.</p>"
            )

        parts.append(
            '<p class="caveat"><strong>Key limit:</strong> a low q-value and an '
            "interval that excludes zero show that a pattern is unlikely under the "
            "tested null. They do not show that a strategy earns money after costs, "
            "survives regime changes, or generalizes to other assets.</p>"
        )
        return "\n".join(parts)

    def _section_market_microstructure(self) -> str:
        """Generate the market microstructure analysis section."""
        parts = ["<h2>Market Microstructure Analysis</h2>"]

        if self.df is None:
            parts.append(
                "<p><em>Market microstructure analysis is unavailable because no dataset was supplied.</em></p>"
            )
            return "\n".join(parts)

        relevant_columns = {
            "liquidity_score",
            "spread",
            "order_book_imbalance",
            "net_order_flow",
            "buy_sell_ratio",
            "rolling_volatility",
            "bids_notional_0",
            "asks_notional_0",
        }
        available_columns = set(self.df.columns)
        if not relevant_columns.intersection(available_columns):
            parts.append(
                "<p><em>Market microstructure analysis is unavailable because the dataset does not contain order-book or bid/ask data.</em></p>"
            )
            return "\n".join(parts)

        metrics = []
        for col in [
            "liquidity_score",
            "spread",
            "order_book_imbalance",
            "net_order_flow",
            "buy_sell_ratio",
            "rolling_volatility",
        ]:
            if col in self.df.columns:
                series = as_series(
                    pd.to_numeric(as_series(self.df[col]), errors="coerce")
                )
                metrics.append(
                    {
                        "Metric": col,
                        "Mean": self._format_report_value(series.mean()),
                        "Std": self._format_report_value(series.std()),
                        "Min": self._format_report_value(series.min()),
                        "Max": self._format_report_value(series.max()),
                    }
                )

        if metrics:
            parts.append(self._df_to_html_table(pd.DataFrame(metrics)))
        else:
            parts.append(
                "<p><em>Market microstructure analysis is unavailable because the dataset does not contain order-book or bid/ask data.</em></p>"
            )

        return "\n".join(parts)

    def _section_research_signals(self) -> str:
        """Generate the research signals section."""
        parts = ["<h2>Research Signals</h2>"]

        if not self.signals:
            parts.append(
                "<p><em>Research signals were not generated because the required analysis inputs were unavailable for this dataset configuration.</em></p>"
            )
            return "\n".join(parts)

        for signal in self.signals:
            direction = str(signal.direction).lower()
            css_class = f"signal-{direction}" if direction in {"positive", "negative", "neutral"} else "signal-neutral"
            parts.append(
                f"<div class='signal-item {css_class}'>"
                f"<strong>{self._html_text(signal.name)}</strong> "
                f"(direction: {self._html_text(signal.direction)}, "
                f"strength: {signal.strength:.2f}, "
                f"confidence: {signal.confidence:.2f})<br>"
                f"<em>{self._html_text(signal.explanation)}</em>"
                f"</div>"
            )

        return "\n".join(parts)

    def _section_quantlab_score(self) -> str:
        """Generate the QuantLab score section."""
        parts = ["<h2>QuantLab Score</h2>"]

        if self.score is None:
            parts.append(
                "<p><em>QuantLab score was not generated because the required analysis inputs were unavailable for this dataset configuration.</em></p>"
            )
            return "\n".join(parts)

        score_data = [
            {"Dimension": "Liquidity", "Score": f"{self.score.liquidity_score:.1f}"},
            {"Dimension": "Volatility", "Score": f"{self.score.volatility_score:.1f}"},
            {"Dimension": "Risk", "Score": f"{self.score.risk_score:.1f}"},
            {"Dimension": "Market Quality", "Score": f"{self.score.market_quality_score:.1f}"},
            {
                "Dimension": "Execution Quality",
                "Score": f"{self.score.execution_quality_score:.1f}",
            },
            {
                "Dimension": "Statistical Stability",
                "Score": f"{self.score.statistical_stability_score:.1f}",
            },
            {"Dimension": "Overall", "Score": f"{self.score.overall_score:.1f}"},
        ]
        parts.append(self._df_to_html_table(pd.DataFrame(score_data)))

        return "\n".join(parts)

    def _section_recommendations(self) -> str:
        """Generate the recommendations section."""
        parts = ["<h2>Recommendations</h2>"]

        if not self.recommendations:
            parts.append(
                "<p><em>Recommendations were not generated because the required analysis inputs were unavailable for this dataset configuration.</em></p>"
            )
            return "\n".join(parts)

        for rec in self.recommendations:
            priority = rec.priority if rec.priority in {1, 2, 3} else 3
            css_class = f"rec-priority-{priority}"
            parts.append(
                f"<div class='recommendation-item {css_class}'>"
                f"<strong>[{self._html_text(rec.category)}]</strong> "
                f"{self._html_text(rec.text)}"
                f"</div>"
            )

        return "\n".join(parts)

    def _section_charts(self) -> str:
        """Generate the charts section."""
        parts = ["<h2>Charts</h2>"]

        if self.df is None:
            parts.append("<p><em>No chart data available.</em></p>")
            return "\n".join(parts)

        try:
            plt = self._pyplot()
        except ImportError:
            parts.append("<p><em>matplotlib not available.</em></p>")
            return "\n".join(parts)
        from matplotlib.ticker import FuncFormatter

        df = self.df
        x_values, x_is_date = self._chart_time_axis(df)
        palette = self._CHART_PALETTE

        def style_axis(ax, title: str, ylabel: str) -> None:
            self._chart_axis(ax, title, ylabel, date_axis=x_is_date)

        def finish(fig) -> str:
            return self._finish_chart(fig, plt)

        def numeric(column: str) -> pd.Series:
            return as_series(pd.to_numeric(as_series(df[column]), errors="coerce"))

        def simple_returns(series: pd.Series) -> pd.Series:
            try:
                return series.pct_change(fill_method=None)
            except TypeError:
                return series.pct_change()

        cards: list[str] = []
        price_col = self._price_column(df)

        if price_col is not None:
            series = numeric(price_col)
            if series.notna().any():
                fig, ax = plt.subplots(figsize=(10, 3.4))
                ax.plot(x_values, series, color=palette["primary"], linewidth=1.6)
                style_axis(ax, f"{price_col.replace('_', ' ').title()} over time", "Price")
                cards.append(
                    self._figure_html(
                        finish(fig),
                        f"{price_col} over time line chart",
                        f"{price_col.replace('_', ' ').title()}",
                        "Price-like series across the sample period.",
                        wide=True,
                    )
                )

        vol_series: pd.Series | None = None
        if "rolling_volatility" in df.columns:
            vol_series = numeric("rolling_volatility")
        elif price_col is not None:
            vol_series = simple_returns(numeric(price_col)).rolling(20).std()
        if vol_series is not None and vol_series.notna().any():
            fig, ax = plt.subplots(figsize=(5.6, 2.9))
            ax.plot(x_values, vol_series, color=palette["secondary"], linewidth=1.4)
            style_axis(ax, "Rolling volatility (20 periods)", "Std. dev. of returns")
            cards.append(
                self._figure_html(
                    finish(fig),
                    "Rolling volatility line chart",
                    "Rolling volatility",
                    "20-period standard deviation of simple returns.",
                )
            )

        if "volume" in df.columns:
            series = numeric("volume")
            if series.notna().any():
                fig, ax = plt.subplots(figsize=(5.6, 2.9))
                ax.bar(
                    x_values,
                    series,
                    color="#c9bca4",
                    width=1.4 if x_is_date else 0.8,
                )
                style_axis(ax, "Volume", "Units")
                ax.yaxis.set_major_formatter(
                    FuncFormatter(lambda value, _pos: f"{value:,.0f}")
                )
                cards.append(
                    self._figure_html(
                        finish(fig),
                        "Volume bar chart",
                        "Volume",
                        "Traded volume across the sample period.",
                    )
                )

        for column, title, caption, color in (
            (
                "liquidity_score",
                "Liquidity score",
                "Composite liquidity score across the sample period.",
                palette["accent"],
            ),
            (
                "spread",
                "Bid-ask spread",
                "Quoted spread across the sample period.",
                palette["primary"],
            ),
        ):
            if column not in df.columns or column == price_col:
                continue
            series = numeric(column)
            if not series.notna().any():
                continue
            fig, ax = plt.subplots(figsize=(5.6, 2.9))
            ax.plot(x_values, series, color=color, linewidth=1.4)
            style_axis(
                ax,
                title,
                "Score" if column == "liquidity_score" else "Spread",
            )
            cards.append(
                self._figure_html(
                    finish(fig),
                    f"{title} line chart",
                    title,
                    caption,
                )
            )

        if not cards:
            parts.append(
                "<p><em>No numeric columns suitable for charts were found in this dataset.</em></p>"
            )
            return "\n".join(parts)

        parts.append('<div class="chart-grid">' + "".join(cards) + "</div>")
        return "\n".join(parts)

    def _section_time_series_analysis(self) -> str:
        """Generate the time-series analysis section.

        This section includes trend analysis, stationarity testing,
        forecasting, and regime detection results from the
        :class:`~time_series.time_series_engine.TimeSeriesEngine`.
        """
        parts = ["<h2>Time-Series Analysis</h2>"]

        if self.time_series_result is None:
            parts.append(
                "<p><em>Time-series analysis was not generated because the required time-series inputs were unavailable for this dataset configuration.</em></p>"
            )
            return "\n".join(parts)

        ts = self.time_series_result

        # --- Trend Analysis ---
        if ts.trend_results:
            parts.append("<h3>Trend Analysis</h3>")
            trend_data = []
            for name, result in ts.trend_results.items():
                if isinstance(result, MathResult):
                    trend_data.append(
                        {
                            "Analysis": name,
                            "Interpretation": result.interpretation,
                        }
                    )
            if trend_data:
                parts.append(self._df_to_html_table(pd.DataFrame(trend_data)))

        # --- Stationarity Analysis ---
        if ts.stationarity_results:
            parts.append("<h3>Stationarity Analysis</h3>")
            stationarity_data = []
            for name, result in ts.stationarity_results.items():
                if isinstance(result, MathResult):
                    stationarity_data.append(
                        {
                            "Analysis": name,
                            "Interpretation": result.interpretation,
                        }
                    )
            if stationarity_data:
                parts.append(self._df_to_html_table(pd.DataFrame(stationarity_data)))

        # --- Forecasting ---
        if ts.forecasting_results:
            parts.append("<h3>Forecasting</h3>")
            forecast_data = []
            for name, result in ts.forecasting_results.items():
                if isinstance(result, MathResult):
                    forecast_data.append(
                        {
                            "Analysis": name,
                            "Interpretation": result.interpretation,
                        }
                    )
            if forecast_data:
                parts.append(self._df_to_html_table(pd.DataFrame(forecast_data)))

        # --- Regime Detection ---
        if ts.regime_results:
            parts.append("<h3>Regime Detection</h3>")
            regime_data = []
            for name, result in ts.regime_results.items():
                if isinstance(result, MathResult):
                    regime_data.append(
                        {
                            "Analysis": name,
                            "Interpretation": result.interpretation,
                        }
                    )
            if regime_data:
                parts.append(self._df_to_html_table(pd.DataFrame(regime_data)))

        # --- Execution Summary ---
        if ts.executed_analyses or ts.skipped_analyses:
            parts.append("<h3>Execution Summary</h3>")
            exec_data = [
                {
                    "Category": "Executed Analyses",
                    "Count": len(ts.executed_analyses),
                    "Details": ", ".join(ts.executed_analyses[:10]),
                },
                {
                    "Category": "Skipped Analyses",
                    "Count": len(ts.skipped_analyses),
                    "Details": ", ".join(ts.skipped_analyses[:10]),
                },
            ]
            parts.append(self._df_to_html_table(pd.DataFrame(exec_data)))

        if ts.notes:
            parts.append("<h3>Notes</h3><ul>")
            for note in ts.notes:
                parts.append(f"<li>{self._html_text(note)}</li>")
            parts.append("</ul>")

        return "\n".join(parts)

    def _section_backtest(self) -> str:
        """Render a summary of the vectorized strategy backtest."""
        parts = ["<h2>Backtest</h2>"]

        if self.backtest_result is None:
            parts.append(
                "<p><em>Backtest data was not generated because the dataset did not provide valid price data or the strategy inputs were unavailable.</em></p>"
            )
            return "\n".join(parts)

        result = self.backtest_result
        total_commission = sum(
            trade.entry_commission + trade.exit_commission for trade in result.trades
        )
        summary_rows = [
            {"Metric": "Initial Cash", "Value": f"{result.initial_cash:,.2f}"},
            {"Metric": "Final Value", "Value": f"{result.final_value:,.2f}"},
            {"Metric": "Total Return", "Value": f"{result.total_return:.2%}"},
            {"Metric": "Trades", "Value": str(result.num_trades)},
            {"Metric": "Win Rate", "Value": f"{result.win_rate:.2%}"},
            {"Metric": "Average Trade PnL", "Value": f"{result.average_trade_pnl:,.2f}"},
            {"Metric": "Total Commission", "Value": f"{total_commission:,.2f}"},
        ]
        parts.append(self._df_to_html_table(pd.DataFrame(summary_rows)))
        parts.append(
            "<p><em>Trade PnL is net of commissions; slippage is reflected in fill "
            "prices. Short-sale proceeds are restricted. Borrow fees, availability, "
            "and margin calls are not modeled.</em></p>"
        )

        if result.equity_curve is not None and not result.equity_curve.empty:
            equity_chart = self._equity_chart(result.equity_curve)
            if equity_chart:
                parts.append('<div class="chart-grid">' + equity_chart + "</div>")
            equity_snapshot = pd.DataFrame(
                {
                    "Index": result.equity_curve.index[:10],
                    "Equity": result.equity_curve.iloc[:10].tolist(),
                }
            )
            parts.append("<h3>Equity Curve Snapshot</h3>")
            parts.append(self._df_to_html_table(equity_snapshot))

        if result.trades:
            trade_rows = [
                {
                    "Entry": trade.entry_index,
                    "Exit": trade.exit_index,
                    "Side": trade.side,
                    "Gross PnL": f"{trade.gross_pnl:,.2f}",
                    "Entry Commission": f"{trade.entry_commission:,.2f}",
                    "Exit Commission": f"{trade.exit_commission:,.2f}",
                    "Net PnL": f"{trade.pnl:,.2f}",
                }
                for trade in result.trades[:10]
            ]
            parts.append("<h3>Recent Trades</h3>")
            parts.append(self._df_to_html_table(pd.DataFrame(trade_rows)))

        return "\n".join(parts)

    def _section_method(self) -> str:
        """Generate the method and limits section."""
        return (
            "<h2>Method and Limits</h2>"
            '<div class="method-notes">'
            "<div><h3>Evidence rule</h3><p>Rules depend on the test. Mean and "
            "serial-correlation findings are supported when the Benjamini-Hochberg "
            "adjusted q-value is below 0.05 and the 95% interval excludes zero. "
            "Normality (Jarque-Bera) findings have no interval, so they are "
            "supported when q is below 0.05. A finding is weak when one of two "
            "conditions holds, and not supported when no condition holds.</p></div>"
            "<div><h3>Uncertainty and multiple tests</h3><p>Intervals use a block "
            "bootstrap over time, so they keep some of the dependence in the data. "
            "The Benjamini-Hochberg step limits false positives across the tested "
            "columns in each test family.</p></div>"
            "<div><h3>Scope</h3><p>The report describes the supplied local CSV "
            "sample only. It does not forecast future prices and it is not "
            "investment advice. Check the row count and date range before you "
            "compare results across datasets.</p></div>"
            "</div>"
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self) -> str:
        """Generate the full HTML report.

        Returns
        -------
        str
            The complete HTML report as a string.
        """
        logger.info("Generating research report...")

        raw_sections: list[str] = [
            self._section_executive_summary(),
            self._section_statistical_analysis(),
            self._section_predictive_validation(),
            self._section_research_interpretation(),
            self._section_charts(),
            self._section_risk_analysis(),
            self._section_probability_analysis(),
        ]

        has_deep_research = bool(
            self.signals
            or self.recommendations
            or self.score is not None
            or self.time_series_result is not None
            or self.backtest_result is not None
        )
        if has_deep_research:
            raw_sections.extend(
                [
                    self._section_research_signals(),
                    self._section_quantlab_score(),
                    self._section_recommendations(),
                    self._section_time_series_analysis(),
                    self._section_backtest(),
                ]
            )

        raw_sections.extend(
            [
                self._section_market_microstructure(),
                self._section_dataset_metadata(),
                self._section_mathematical_summary(),
                self._section_method(),
            ]
        )

        sections: list[str] = []
        toc_items: list[str] = []
        for index, raw in enumerate(raw_sections, start=1):
            match = re.search(r"<h2[^>]*>(.*?)</h2>", raw, flags=re.DOTALL)
            if match:
                label = re.sub(r"<[^>]+>", "", match.group(1)).strip() or f"Section {index}"
                raw = (
                    raw[: match.start()]
                    + f'<h2 id="section-{index}">{match.group(1)}</h2>'
                    + raw[match.end() :]
                )
            else:
                label = f"Section {index}"
            sections.append(f'<section class="report-section">{raw}</section>')
            toc_items.append(
                f'<li><a href="#section-{index}">{self._html_text(label)}</a></li>'
            )

        timestamp = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        findings_count = len(getattr(self.statistical_result, "findings", None) or [])
        title = self._html_text(self.title)

        meta_items = [
            f"Generated on <strong>{self._html_text(timestamp)}</strong>",
            f"Evidence findings: <strong>{findings_count}</strong>",
        ]
        if self.dataset_metadata and isinstance(self.dataset_metadata, dict):
            for key, label in (("dataset_name", "Dataset"), ("dataset_type", "Type")):
                value = self.dataset_metadata.get(key)
                if value is not None and not self._is_missing_report_value(value):
                    meta_items.append(
                        f"{label}: <strong>{self._html_text(self._format_report_value(value))}</strong>"
                    )

        meta_html = "".join(f"<span>{item}</span>" for item in meta_items)
        toc_html = "".join(toc_items)

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link rel="stylesheet" href="report.css">
</head>
<body>
    <header class="masthead">
        <div class="masthead-inner">
            <div class="brandline">
                <span class="brand-mark">QuantLab</span>
                <span class="brand-note">Local CSV research</span>
            </div>
            <h1>{title}</h1>
            <p class="masthead-meta">{meta_html}</p>
        </div>
    </header>
    <div class="container layout">
        <aside class="sidebar">
            <nav class="toc" aria-label="Report contents">
                <p class="toc-title">Contents</p>
                <ol>{toc_html}</ol>
            </nav>
        </aside>
        <main class="sheet">
            {self._kpi_band()}
            {"".join(sections)}
        </main>
    </div>
    <footer class="footer">
        <div class="footer-inner">
            <span>QuantLab Research Report</span>
            <span>Local CSV analysis. Not investment advice.</span>
        </div>
    </footer>
</body>
</html>"""

        return html

    def save(self, filepath: str) -> str:
        """Generate the report and save it to a file.

        Parameters
        ----------
        filepath : str
            The path to save the HTML report.

        Returns
        -------
        str
            The path to the saved file.
        """
        html = self.generate()
        output_path = Path(filepath)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=output_path.parent,
                prefix=f".{output_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temp_html:
                temp_html.write(html)
                temp_html_path = temp_html.name

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=output_path.parent,
                prefix=".report.css.",
                suffix=".tmp",
                delete=False,
            ) as temp_css:
                temp_css.write(self._style_css())
                temp_css_path = temp_css.name

            os.replace(temp_html_path, output_path)
            os.replace(temp_css_path, output_path.with_name("report.css"))
        except Exception:
            for temporary in (
                locals().get("temp_html_path"),
                locals().get("temp_css_path"),
            ):
                if temporary is None:
                    continue
                try:
                    Path(temporary).unlink(missing_ok=True)
                except OSError:
                    logger.exception("Could not clean temporary report file: %s", temporary)
            raise
        logger.info("Report saved to: %s", filepath)
        return filepath
