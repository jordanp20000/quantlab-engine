"""Test suite for the research.research_report module."""

import os
import sys
from typing import Any

import numpy as np
import pandas as pd
import pytest

SRC_DIR = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, os.path.abspath(SRC_DIR))

from math_engine.statistical_engine import StatisticalResult
from research.backtest_engine import BacktestResult, Trade
from research.research_report import ResearchReportGenerator

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """A sample DataFrame with microstructure metrics."""
    np.random.seed(42)
    n = 100
    return pd.DataFrame(
        {
            "liquidity_score": np.random.uniform(40, 80, n),
            "spread": np.random.uniform(0.1, 2.0, n),
            "order_book_imbalance": np.random.uniform(-0.05, 0.05, n),
            "net_order_flow": np.random.normal(0, 100, n),
            "buy_sell_ratio": np.random.uniform(0.8, 1.2, n),
            "rolling_volatility": np.random.uniform(0.001, 0.02, n),
        }
    )


@pytest.fixture
def mock_stat_result() -> Any:
    """A mock statistical result object."""

    class MockStatResult:
        def __init__(self):
            self.skewness = {"col1": 0.5}
            self.kurtosis = {"col1": 2.0}
            self.entropy = {"col1": 3.5}
            self.autocorrelation = {"col1": 0.1}
            self.correlation_matrix = pd.DataFrame({"col1": [1.0]}, index=["col1"])
            self.covariance_matrix = pd.DataFrame({"col1": [0.001]}, index=["col1"])
            self.executed_engines = ["Statistics"]
            self.skipped_engines = ["Liquidity"]
            self.notes = []
            self.summary = {
                "col1": {
                    "mean": 0.001,
                    "std": 0.02,
                    "min": -0.05,
                    "max": 0.05,
                }
            }

    return MockStatResult()


@pytest.fixture
def mock_prob_result() -> Any:
    """A mock probability result object."""

    class MockProbResult:
        def __init__(self):
            self.var = -0.03
            self.cvar = -0.05
            self.kde = None
            self.bootstrap_means = np.random.normal(0.001, 0.005, 1000)
            self.ci_lower = 0.0005
            self.ci_upper = 0.0015
            self.confidence_level = 0.95
            self.notes = []

    return MockProbResult()


@pytest.fixture
def mock_risk_result() -> Any:
    """A mock risk result object."""

    class MockRiskResult:
        def __init__(self):
            self.max_drawdown = -0.05
            self.sortino_ratio = 1.5
            self.calmar_ratio = 2.0
            self.beta = 1.2
            self.historical_volatility = 0.15
            self.tracking_error = 0.05
            self.drawdown_series = pd.Series(np.random.uniform(-0.05, 0, 100))
            self.notes = []

    return MockRiskResult()


@pytest.fixture
def mock_score() -> Any:
    """A mock QuantLabScore object."""

    class MockScore:
        def __init__(self):
            self.liquidity_score = 75.0
            self.volatility_score = 60.0
            self.risk_score = 70.0
            self.market_quality_score = 65.0
            self.execution_quality_score = 80.0
            self.statistical_stability_score = 70.0
            self.overall_score = 71.0
            self.notes = []

    return MockScore()


@pytest.fixture
def mock_signals() -> list:
    """A list of mock research signals."""

    class MockSignal:
        def __init__(self, name, direction, strength, confidence, explanation):
            self.name = name
            self.direction = direction
            self.strength = strength
            self.confidence = confidence
            self.explanation = explanation
            self.contributing_metrics = {}

    return [
        MockSignal("volatility_regime", "positive", 0.5, 0.8, "Test signal 1"),
        MockSignal("risk_level", "negative", 0.3, 0.85, "Test signal 2"),
    ]


@pytest.fixture
def mock_recommendations() -> list:
    """A list of mock recommendations."""

    class MockRecommendation:
        def __init__(self, category, text, priority):
            self.category = category
            self.text = text
            self.priority = priority
            self.contributing_metrics = {}

    return [
        MockRecommendation("liquidity", "Liquidity is high.", 2),
        MockRecommendation("execution", "Execution costs are low.", 2),
    ]


# ---------------------------------------------------------------------------
# ResearchReportGenerator
# ---------------------------------------------------------------------------


class TestResearchReportGenerator:
    """Tests for the ResearchReportGenerator class."""

    def test_init_defaults(self) -> None:
        """Default initialization should set all attributes."""
        generator = ResearchReportGenerator()
        assert generator.df is None
        assert generator.statistical_result is None
        assert generator.probability_result is None
        assert generator.risk_result is None
        assert generator.score is None
        assert generator.signals == []
        assert generator.recommendations == []
        assert generator.dataset_metadata is None
        assert generator.title == "QuantLab Research Report"

    def test_backtest_section_discloses_net_pnl_and_cost_assumptions(self) -> None:
        trade = Trade(
            entry_index=0,
            exit_index=1,
            side="short",
            entry_price=10.0,
            exit_price=9.0,
            quantity=2.0,
            pnl=7.0,
            gross_pnl=2.0,
            entry_commission=1.0,
            exit_commission=2.0,
        )
        result = BacktestResult(
            equity_curve=pd.Series([100.0, 107.0]),
            trades=[trade],
            initial_cash=100.0,
            final_value=107.0,
            total_return=0.07,
            num_trades=1,
            win_rate=1.0,
            average_trade_pnl=7.0,
        )

        html = ResearchReportGenerator(backtest_result=result)._section_backtest()

        assert "Total Commission" in html
        assert "3.00" in html
        assert "Gross PnL" in html
        assert "Entry Commission" in html
        assert "Exit Commission" in html
        assert "Net PnL" in html
        assert "Short-sale proceeds are restricted" in html
        assert "Borrow fees, availability, and margin calls are not modeled" in html

    def test_init_with_all_params(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Initialization with all parameters should set them correctly."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
            dataset_metadata={"rows": 100},
            title="Custom Report",
        )
        assert generator.df is not None
        assert generator.statistical_result is not None
        assert generator.probability_result is not None
        assert generator.risk_result is not None
        assert generator.score is not None
        assert len(generator.signals) == 2
        assert len(generator.recommendations) == 2
        assert generator.dataset_metadata == {"rows": 100}
        assert generator.title == "Custom Report"

    def test_generate_returns_html(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """generate should return an HTML string."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert isinstance(html, str)
        assert "<!DOCTYPE html>" in html
        assert "</html>" in html

    def test_generate_handles_dataframe_summary(
        self,
        sample_df: pd.DataFrame,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """generate should tolerate DataFrame-backed statistical summaries."""
        stat_result = StatisticalResult(
            summary=pd.DataFrame({"col1": [0.001, 0.002]}, index=["mean", "std"]),
            skewness={"col1": 0.5},
            kurtosis={"col1": 2.0},
            entropy={"col1": 3.5},
            autocorrelation={"col1": 0.1},
            correlation_matrix=pd.DataFrame({"col1": [1.0]}, index=["col1"]),
            covariance_matrix=pd.DataFrame({"col1": [0.001]}, index=["col1"]),
        )
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert isinstance(html, str)
        assert "Statistical Analysis" in html

    def test_generate_has_title(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Generated HTML should contain the report title."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
            title="My Custom Report",
        )
        html = generator.generate()
        assert "My Custom Report" in html

    def test_generate_has_all_sections(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Generated HTML should contain all section headers."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert "Executive Summary" in html
        assert "Dataset Metadata" in html
        assert "Statistical Analysis" in html
        assert "Risk Analysis" in html
        assert "Probability Analysis" in html
        assert "Market Microstructure Analysis" in html
        assert "Research Signals" in html
        assert "QuantLab Score" in html
        assert "Recommendations" in html
        assert "Charts" in html

    def test_generate_has_css(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Generated HTML should link to an external stylesheet."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert '<link rel="stylesheet" href="report.css">' in html
        assert "<style>" not in html

    def test_generate_has_timestamp(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Generated HTML should contain a timestamp."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert "Generated on" in html

    def test_generate_with_no_data(self) -> None:
        """generate with no data should still produce valid HTML."""
        generator = ResearchReportGenerator()
        html = generator.generate()
        assert "<!DOCTYPE html>" in html
        assert "</html>" in html

    def test_generate_with_dataset_metadata(self, sample_df: pd.DataFrame) -> None:
        """generate should include dataset metadata."""
        generator = ResearchReportGenerator(
            df=sample_df,
            dataset_metadata={"asset": "BTC", "timeframe": "1min"},
        )
        html = generator.generate()
        assert "BTC" in html
        assert "1min" in html

    def test_generate_dataset_metadata_renders_as_html_table_rows(
        self, sample_df: pd.DataFrame
    ) -> None:
        """Dataset metadata should render as real HTML table rows, not Python list text."""
        generator = ResearchReportGenerator(
            df=sample_df,
            dataset_metadata={
                "dataset_name": "sample",
                "rows": 300,
                "columns": 6,
                "engines": ["Statistics", "Risk", "Probability"],
            },
        )
        html = generator.generate()
        assert "<tr><td>Dataset name</td><td>sample</td></tr>" in html
        assert "<tr><td>Rows</td><td>300</td></tr>" in html
        assert "<tr><td>Columns</td><td>6</td></tr>" in html
        assert "<tr><td>Engines</td><td>Statistics, Risk, Probability</td></tr>" in html
        assert "['Statistics'" not in html

    def test_save_to_file(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
        tmp_path: Any,
    ) -> None:
        """save should write the HTML report to a file."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        filepath = str(tmp_path / "test_report.html")
        result_path = generator.save(filepath)
        assert result_path == filepath
        assert os.path.exists(filepath)
        with open(filepath) as f:
            content = f.read()
        assert "<!DOCTYPE html>" in content

    def test_df_to_html_table_empty(self) -> None:
        """_df_to_html_table should handle empty DataFrames."""
        html = ResearchReportGenerator._df_to_html_table(pd.DataFrame())
        assert "No data available" in html

    def test_df_to_html_table_with_data(self) -> None:
        """_df_to_html_table should produce an HTML table."""
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        html = ResearchReportGenerator._df_to_html_table(df)
        assert "<table" in html
        assert "1" in html

    def test_df_to_html_table_truncates(
        self,
    ) -> None:
        """_df_to_html_table should truncate long DataFrames."""
        df = pd.DataFrame({"a": range(50)})
        html = ResearchReportGenerator._df_to_html_table(df, max_rows=10)
        assert "Showing 10 of 50 rows" in html

    def test_generate_has_external_css_and_missing_alt_text(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
    ) -> None:
        """Generated HTML should use an external stylesheet and include alt text for chart images."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        html = generator.generate()
        assert "<style>" not in html
        assert 'rel="stylesheet"' in html
        assert "report.css" in html
        assert "alt=" in html

    def test_save_creates_external_css_file(
        self,
        sample_df: pd.DataFrame,
        mock_stat_result: Any,
        mock_prob_result: Any,
        mock_risk_result: Any,
        mock_score: Any,
        mock_signals: list,
        mock_recommendations: list,
        tmp_path: Any,
    ) -> None:
        """Saving a report should also write a sibling CSS file for the external stylesheet."""
        generator = ResearchReportGenerator(
            df=sample_df,
            statistical_result=mock_stat_result,
            probability_result=mock_prob_result,
            risk_result=mock_risk_result,
            score=mock_score,
            signals=mock_signals,
            recommendations=mock_recommendations,
        )
        filepath = str(tmp_path / "test_report.html")
        result_path = generator.save(filepath)
        css_path = tmp_path / "report.css"
        assert result_path == filepath
        assert css_path.exists()
        css_text = css_path.read_text(encoding="utf-8")
        assert ".container" in css_text
        assert "body" in css_text

    def test_report_html_escapes_malicious_column_names_and_values(self) -> None:
        payload = '<script>alert("x")</script><svg/onload=alert(1)>'
        df = pd.DataFrame({payload: [payload]})
        html = ResearchReportGenerator(
            df=df,
            title=payload,
        ).generate()

        assert "<script>" not in html
        assert "<svg" not in html
        assert "&lt;script&gt;" in html
        assert "&lt;svg/onload=alert(1)&gt;" in html

    def test_report_html_escapes_malicious_metadata_and_quotes(self) -> None:
        payload = '"><img src=x onerror=alert(1)>'
        html = ResearchReportGenerator(
            title=payload,
            dataset_metadata={
                payload: payload,
                "ordinary": 'O\'Reilly & "Capital"',
            },
        ).generate()

        assert "<img" not in html
        assert "&quot;" in html
        assert "&lt;img" in html

    def test_report_html_escapes_signal_and_recommendation_text(self) -> None:
        from types import SimpleNamespace

        payload = "<svg/onload=alert(document.domain)>"
        html = ResearchReportGenerator(
            signals=[
                SimpleNamespace(
                    direction="positive",
                    name=payload,
                    strength=1.0,
                    confidence=0.9,
                    explanation=payload,
                )
            ],
            recommendations=[
                SimpleNamespace(
                    priority=1,
                    category=payload,
                    text=payload,
                )
            ],
        ).generate()

        assert "<svg" not in html
        assert "&lt;svg/onload=alert(document.domain)&gt;" in html

    def test_report_renders_predictive_risk_analytics_and_interpretation(self) -> None:
        from math_engine.risk_engine import RiskEngine
        from math_engine.statistical_engine import StatisticalEngine
        from research.predictive_validation import build_predictive_validation
        from research.risk_analytics import build_risk_analytics

        rng = np.random.default_rng(21)
        returns = rng.normal(0.0008, 0.012, size=180)
        close = 100.0 * np.cumprod(1.0 + returns)
        df = pd.DataFrame(
            {
                "date": pd.date_range("2024-01-01", periods=len(close), freq="B"),
                "close": close,
            }
        )
        returns_series = df["close"].pct_change().dropna()
        stat_result = StatisticalEngine(df, window=10, n_bootstrap=60).run()
        predictive = build_predictive_validation(df, train_window=40, rolling_window=10)
        analytics = build_risk_analytics(df, returns_series)
        risk_result = RiskEngine(returns_series).run_all()

        html = ResearchReportGenerator(
            df=df,
            statistical_result=stat_result,
            risk_result=risk_result,
            predictive_result=predictive,
            risk_analytics=analytics,
        ).generate()

        assert "Predictive Validation" in html
        assert "Out-of-Sample Forecast Error and Benchmarks" in html
        assert "Rolling Predictive Accuracy and Signal Stability" in html
        assert "Gross Signal Check Against Buy and Hold" in html
        assert "Research Interpretation" in html
        assert "Financial meaning" in html
        assert "Out-of-sample survival" in html
        assert "Additional evidence needed" in html
        assert "Statistical significance does not prove profitability" in html
        assert "Stress and Historical Scenario Analysis" in html
        assert "Monte Carlo Portfolio Simulation" in html
        assert "Correlation and Covariance of Returns" in html
        assert "Expected Shortfall (95%)" in html
        assert "Downside Deviation (annualized)" in html
        assert "Max Drawdown Recovery Time" in html
        assert "Worst Rolling Drawdown" in html
        assert "q only" in html
        assert "q + 95% interval" in html
        assert "Verdicts: supported = q" not in html

    def test_report_shows_placeholder_when_predictive_or_analytics_missing(self) -> None:
        html = ResearchReportGenerator().generate()
        assert "Predictive Validation" in html
        assert "predictive validation was not generated" in html.lower()
        assert "Research Interpretation" in html
