from pathlib import Path

import pandas as pd
import pytest

from app import (
    ensure_time_ordered,
    export_outputs,
    parse_args,
    resolve_project_root,
    run_research_pipeline,
)


def test_resolve_project_root_finds_repository_root(tmp_path: Path) -> None:
    repo_root = tmp_path / "quantlab-repo"
    (repo_root / "src").mkdir(parents=True)
    (repo_root / "config.json").write_text("{}", encoding="utf-8")

    resolved = resolve_project_root(repo_root / "src" / "app.py")

    assert resolved == repo_root


def test_ensure_time_ordered_sorts_shuffled_rows() -> None:
    df = pd.DataFrame({
        "timestamp": ["2024-01-03", "2024-01-01", "2024-01-02"],
        "value": [3.0, 1.0, 2.0],
    })

    out = ensure_time_ordered(df)

    assert out["value"].tolist() == [1.0, 2.0, 3.0]
    assert out.index.tolist() == [0, 1, 2]


def test_ensure_time_ordered_leaves_ordered_data_untouched() -> None:
    df = pd.DataFrame({
        "timestamp": ["2024-01-01", "2024-01-02"],
        "value": [1.0, 2.0],
    })

    assert ensure_time_ordered(df) is df


def test_ensure_time_ordered_ignores_frames_without_datetime() -> None:
    df = pd.DataFrame({"a": [3, 1, 2]})

    assert ensure_time_ordered(df) is df


def test_run_research_pipeline_omits_deep_research_sections_by_default() -> None:
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=200, freq="min"),
            "open": 100 + pd.Series(range(200), dtype=float),
            "high": 101 + pd.Series(range(200), dtype=float),
            "low": 99 + pd.Series(range(200), dtype=float),
            "close": 100.5 + pd.Series(range(200), dtype=float),
            "volume": [100 + i for i in range(200)],
        }
    )

    research = run_research_pipeline(df, dataset_name="default_report_test")

    assert research["score"] is None
    assert research["signals"] == []
    assert research["recommendations"] == []
    assert research["ts_result"] is None
    assert "Research Signals" not in research["report_html"]
    assert "Recommendations" not in research["report_html"]
    assert "Time-Series Analysis" not in research["report_html"]


def test_run_research_pipeline_populates_deep_research_sections_in_full_mode() -> None:
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=200, freq="min"),
            "open": 100 + pd.Series(range(200), dtype=float),
            "high": 101 + pd.Series(range(200), dtype=float),
            "low": 99 + pd.Series(range(200), dtype=float),
            "close": 100.5 + pd.Series(range(200), dtype=float),
            "volume": [100 + i for i in range(200)],
        }
    )

    research = run_research_pipeline(df, dataset_name="deep_report_test", full_mode=True)

    assert research["score"] is not None
    assert research["signals"]
    assert research["recommendations"]
    assert research["ts_result"] is not None
    assert research["backtest_result"] is not None
    assert "Time-Series Analysis" in research["report_html"]
    assert "QuantLab Score" in research["report_html"]
    assert "Research Signals" in research["report_html"]
    assert "Recommendations" in research["report_html"]
    assert "Backtest" in research["report_html"]
    assert "Market Microstructure Analysis" in research["report_html"]


def test_export_outputs_creates_report_css(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=50, freq="min"),
            "open": 100 + pd.Series(range(50), dtype=float),
            "high": 101 + pd.Series(range(50), dtype=float),
            "low": 99 + pd.Series(range(50), dtype=float),
            "close": 100.5 + pd.Series(range(50), dtype=float),
            "volume": [100 + i for i in range(50)],
        }
    )
    research = run_research_pipeline(df, dataset_name="css_export_test", full_mode=False)

    output_dir = tmp_path / "report_output"
    export_outputs(df, research, output_dir, "css_export_test")

    report_html = output_dir / "css_export_test_report.html"
    report_css = output_dir / "report.css"
    predictive_json = output_dir / "css_export_test_predictive.json"
    assert report_html.exists()
    assert report_css.exists()
    assert predictive_json.exists()
    assert ".container" in report_css.read_text(encoding="utf-8")
    assert 'rel="stylesheet" href="report.css"' in report_html.read_text(encoding="utf-8")
    payload = __import__("json").loads(predictive_json.read_text(encoding="utf-8"))
    assert "models" in payload["predictive_validation"]
    assert "Predictive Validation" in report_html.read_text(encoding="utf-8")
    assert "Research Interpretation" in report_html.read_text(encoding="utf-8")


def test_status_command_reports_installed_package_checks(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    exit_code = main(["status", "--output-dir", str(tmp_path / "quantlab_output")])
    captured = capsys.readouterr().out

    assert exit_code == 0
    assert "QuantLab project status" in captured
    assert "QuantLab version:" in captured
    assert "Python version:" in captured
    assert "Dependencies:" in captured
    assert "Output directory:" in captured
    assert "Status: ready" in captured
    assert "Project root:" not in captured
    assert "Sample dataset:" not in captured


def test_status_returns_failure_when_output_directory_is_not_writable(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    output_file = tmp_path / "not_a_directory"
    output_file.write_text("block mkdir", encoding="utf-8")

    exit_code = main(["status", "--output-dir", str(output_file)])
    captured = capsys.readouterr().out

    assert exit_code != 0
    assert "Output directory:" in captured
    assert "Status: not ready" in captured
    assert "Status: ready" not in captured


def test_status_returns_failure_when_dependency_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import app

    original_version = app.metadata.version

    def missing_scipy(distribution: str) -> str:
        if distribution == "scipy":
            raise app.metadata.PackageNotFoundError(distribution)
        return original_version(distribution)

    monkeypatch.setattr(app.metadata, "version", missing_scipy)

    exit_code = app.main(["status", "--output-dir", str(tmp_path / "quantlab_output")])
    captured = capsys.readouterr().out

    assert exit_code != 0
    assert "scipy: missing" in captured
    assert "Status: not ready" in captured


@pytest.mark.parametrize(
    "arguments",
    [
        ["--csv", "prices.csv"],
        ["upload", "prices.csv"],
        ["optimize", "prices.csv"],
        ["simulate", "prices.csv", "--weights", "1.0"],
        ["stress", "prices.csv", "--weights", "1.0", "--scenario", "crash=A:-0.2"],
        ["evidence", "prices.csv"],
    ],
)
def test_analysis_commands_default_output_to_cwd(arguments: list[str]) -> None:
    assert parse_args(arguments).output_dir == "quantlab_output"


def test_upload_writes_default_output_to_current_working_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import main

    csv_path = tmp_path / "prices.csv"
    pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=30, freq="D"),
            "close": [100.0 + index for index in range(30)],
        }
    ).to_csv(csv_path, index=False)
    monkeypatch.chdir(tmp_path)

    exit_code = main(["upload", str(csv_path), "--dataset-name", "default_output"])

    output_dir = tmp_path / "quantlab_output"
    assert exit_code == 0
    assert (output_dir / "default_output_metrics.csv").is_file()
    assert (output_dir / "default_output_report.html").is_file()
    assert (output_dir / "default_output_findings.json").is_file()


def test_quickstart_command_lists_common_commands(capsys: pytest.CaptureFixture[str]) -> None:
    from app import main

    exit_code = main(["quickstart"])
    captured = capsys.readouterr().out

    assert exit_code == 0
    assert "QuantLab quick start" in captured
    assert "quantlab-app --csv" in captured
    assert "quantlab-app upload" in captured
    assert "quantlab-app status" in captured
    assert "quantlab-app demo" in captured
    assert "--open" in captured


def test_standalone_optimize_workflow_exports_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    csv_path = tmp_path / "prices.csv"
    pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=30, freq="D"),
            "A": [0.01 + i * 0.0001 for i in range(30)],
            "B": [0.02 - i * 0.0001 for i in range(30)],
        }
    ).to_csv(csv_path, index=False)

    exit_code = main(
        [
            "optimize",
            str(csv_path),
            "--method",
            "minimum_variance",
            "--output-dir",
            str(tmp_path),
            "--dataset-name",
            "standalone",
        ]
    )
    captured = capsys.readouterr().out

    assert exit_code == 0
    assert "QuantLab optimization" in captured
    assert (tmp_path / "standalone_optimization.json").exists()


def test_standalone_monte_carlo_workflow_is_reproducible(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    csv_path = tmp_path / "prices.csv"
    pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=30, freq="D"),
            "close": [100.0 + i * 0.2 for i in range(30)],
        }
    ).to_csv(csv_path, index=False)

    args = [
        "simulate",
        str(csv_path),
        "--method",
        "monte_carlo",
        "--weights",
        "1.0",
        "--horizon",
        "12",
        "--scenarios",
        "20",
        "--seed",
        "42",
        "--output-dir",
        str(tmp_path),
        "--dataset-name",
        "standalone",
    ]
    assert main(args) == 0
    first_output = (tmp_path / "standalone_simulation.json").read_text(encoding="utf-8")
    assert main(args) == 0
    second_output = (tmp_path / "standalone_simulation.json").read_text(encoding="utf-8")

    assert first_output == second_output
    assert "Mean return" in capsys.readouterr().out


def test_standalone_stress_workflow_exports_json(
    tmp_path: Path,
) -> None:
    from app import main

    csv_path = tmp_path / "returns.csv"
    pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=30, freq="D"),
            "A": [0.01 + i * 0.0001 for i in range(30)],
            "B": [0.02 - i * 0.0001 for i in range(30)],
        }
    ).to_csv(csv_path, index=False)

    exit_code = main(
        [
            "stress",
            str(csv_path),
            "--weights",
            "0.5",
            "0.5",
            "--scenario",
            "crash=A:-0.20,B:-0.30",
            "--output-dir",
            str(tmp_path),
            "--dataset-name",
            "standalone",
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "standalone_stress.json").exists()


def test_evidence_command_writes_findings_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    csv_path = tmp_path / "prices.csv"
    pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=60, freq="D"),
            "close": [100.0 + i * 0.2 for i in range(60)],
        }
    ).to_csv(csv_path, index=False)

    exit_code = main(
        [
            "evidence",
            str(csv_path),
            "--column",
            "close",
            "--window",
            "10",
            "--bootstrap",
            "40",
            "--alpha",
            "0.05",
            "--seed",
            "7",
            "--output-dir",
            str(tmp_path),
            "--dataset-name",
            "evidence_test",
        ]
    )
    captured = capsys.readouterr().out
    json_path = tmp_path / "evidence_test_evidence.json"

    assert exit_code == 0
    assert "QuantLab evidence findings" in captured
    assert json_path.exists()
    payload = __import__("json").loads(json_path.read_text(encoding="utf-8"))
    assert payload["count"] == 3
    assert len(payload["findings"]) == 3
    assert payload["settings"]["bootstrap"] == 40
    assert payload["settings"]["seed"] == 7
    assert "evidence" in payload["analyses_run"]
    assert "Summary: 3 findings" in captured
    assert "Verdicts: mean and serial-correlation findings are supported" in captured
    assert "Normality (Jarque-Bera) findings have no interval" in captured


def test_evidence_command_rejects_unknown_column(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    csv_path = tmp_path / "prices.csv"
    pd.DataFrame({"close": [100.0 + i for i in range(20)]}).to_csv(
        csv_path, index=False
    )

    exit_code = main(
        ["evidence", str(csv_path), "--column", "missing", "--output-dir", str(tmp_path)]
    )

    assert exit_code == 1
    assert "Unknown column" in capsys.readouterr().out


def test_main_workflow_reports_missing_csv_without_traceback(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from app import main

    exit_code = main(["--csv", str(tmp_path / "missing.csv")])
    captured = capsys.readouterr().out

    assert exit_code == 1
    assert "file not found" in captured
    assert "quickstart" in captured
