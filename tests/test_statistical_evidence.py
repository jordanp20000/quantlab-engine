"""Tests for evidence findings attached to the statistical engine."""

import json

import numpy as np
import pandas as pd
import pytest

from core.analysis_planner import ExecutionPlan
from math_engine.statistical_engine import StatisticalEngine
from math_engine.statistical_evidence import (
    Finding,
    benjamini_hochberg,
    block_bootstrap_ci,
    build_evidence_findings,
)
from research.research_report import ResearchReportGenerator


def test_benjamini_hochberg_known_values() -> None:
    q_values = benjamini_hochberg([0.01, 0.04, 0.03, 0.2])
    assert q_values == pytest.approx([0.04, 0.0533333, 0.0533333, 0.2], rel=1e-5)


def test_benjamini_hochberg_preserves_missing_values() -> None:
    adjusted = benjamini_hochberg([0.02, None, float("nan")])
    assert adjusted[0] == pytest.approx(0.02)
    assert adjusted[1] is None
    assert adjusted[2] is None


def test_block_bootstrap_ci_is_repeatable() -> None:
    rng = np.random.default_rng(7)
    series = pd.Series(rng.normal(0.001, 0.01, size=200))
    first = block_bootstrap_ci(series, n_bootstrap=100, seed=11)
    second = block_bootstrap_ci(series, n_bootstrap=100, seed=11)
    assert first[0] == second[0]
    assert first[1] == second[1]
    assert first[0] < first[1]


def test_strong_drift_is_supported_and_uses_returns_for_price() -> None:
    rng = np.random.default_rng(3)
    returns = rng.normal(0.002, 0.005, size=500)
    prices = pd.Series(100.0 * np.cumprod(1.0 + returns), name="close")
    findings = build_evidence_findings(
        pd.DataFrame({"close": prices}),
        n_bootstrap=150,
        seed=5,
    )
    mean_finding = next(f for f in findings if "mean" in f.claim)
    assert mean_finding.basis == "simple_return"
    assert mean_finding.verdict == "supported"
    assert mean_finding.q_value is not None and mean_finding.q_value < 0.05
    assert mean_finding.ci_lower is not None and mean_finding.ci_lower > 0


def test_findings_are_attached_by_run_and_plan() -> None:
    rng = np.random.default_rng(8)
    df = pd.DataFrame(
        {
            "close": np.cumprod(1.0 + rng.normal(0.001, 0.01, size=150)),
            "spread": rng.normal(0.5, 0.1, size=150),
        }
    )
    result = StatisticalEngine(df, window=10, n_bootstrap=80).run()
    assert len(result.findings) == 6
    assert all(isinstance(finding, Finding) for finding in result.findings)

    plan = ExecutionPlan(
        dataset_type="Generic Time Series",
        confidence=0.9,
        engines=["Statistics"],
        explanation="test",
    )
    planned = StatisticalEngine(df, window=10, n_bootstrap=80).run_from_plan(plan)
    assert len(planned.findings) == len(result.findings)


def test_legacy_to_dict_shape_is_unchanged_and_findings_serialize() -> None:
    rng = np.random.default_rng(4)
    df = pd.DataFrame({"x": rng.normal(0.0, 1.0, size=80)})
    result = StatisticalEngine(df, window=10, n_bootstrap=60).run()
    legacy_keys = {
        "summary",
        "rolling_zscore",
        "ewma",
        "rolling_variance",
        "rolling_quantile",
        "skewness",
        "kurtosis",
        "mad",
        "entropy",
        "autocorrelation",
        "correlation_matrix",
        "covariance_matrix",
        "executed_engines",
        "skipped_engines",
        "notes",
    }
    assert set(result.to_dict().keys()) == legacy_keys
    encoded = json.dumps(result.findings_to_dict(), allow_nan=False)
    assert "mean is different from zero" in encoded


def test_constant_series_does_not_break_findings() -> None:
    df = pd.DataFrame({"a": [5.0] * 60, "b": np.linspace(1.0, 2.0, 60)})
    result = StatisticalEngine(df, window=10, n_bootstrap=40).run()
    assert len(result.findings) == 6
    for finding in result.findings:
        assert finding.verdict in {"supported", "weak", "not_supported", "unclear"}


def test_returns_flag_can_disable_price_conversion() -> None:
    prices = pd.Series(np.linspace(100.0, 200.0, 50), name="close")
    findings = build_evidence_findings(
        pd.DataFrame({"close": prices}),
        n_bootstrap=40,
        use_returns=False,
    )
    assert all(finding.basis == "level" for finding in findings)


def test_normality_finding_uses_q_only_rule() -> None:
    rng = np.random.default_rng(12)
    # Heavy-tailed data should reject normality; the finding has no interval.
    values = rng.standard_t(df=3, size=600)
    findings = build_evidence_findings(
        pd.DataFrame({"x": values}),
        columns=["x"],
        n_bootstrap=60,
    )
    normality = next(f for f in findings if f.test == "Jarque-Bera test")
    assert normality.rule == "q_only"
    assert normality.ci_lower is None and normality.ci_upper is None
    assert normality.q_value is not None and normality.q_value < 0.05
    assert normality.verdict == "supported"
    assert normality.to_dict()["rule"] == "q_only"


def test_normality_finding_can_be_not_supported() -> None:
    rng = np.random.default_rng(13)
    values = rng.normal(0.0, 1.0, size=400)
    findings = build_evidence_findings(
        pd.DataFrame({"x": values}),
        columns=["x"],
        n_bootstrap=40,
    )
    normality = next(f for f in findings if f.test == "Jarque-Bera test")
    assert normality.verdict in {"supported", "not_supported"}
    if normality.q_value is not None and normality.q_value >= 0.05:
        assert normality.verdict == "not_supported"
    assert normality.rule == "q_only"


def test_mean_and_autocorrelation_findings_keep_two_condition_rule() -> None:
    rng = np.random.default_rng(14)
    values = rng.normal(0.0, 1.0, size=120)
    findings = build_evidence_findings(
        pd.DataFrame({"x": values}),
        columns=["x"],
        n_bootstrap=40,
    )
    for finding in findings:
        if finding.test == "Jarque-Bera test":
            continue
        assert finding.rule == "two_condition"


def test_report_renders_evidence_findings() -> None:
    rng = np.random.default_rng(22)
    df = pd.DataFrame(
        {
            "x": rng.normal(0.0, 1.0, size=120),
            "y": rng.normal(0.0, 1.0, size=120),
        }
    )
    result = StatisticalEngine(df, window=10, n_bootstrap=40).run()
    html = ResearchReportGenerator(statistical_result=result).generate()
    assert "Evidence Findings" in html
    assert "mean is different from zero" in html
    assert "Benjamini-Hochberg" in html
