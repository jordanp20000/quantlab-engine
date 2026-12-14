import numpy as np
import pandas as pd
import pytest

import quantlab


def test_monte_carlo_seed_reproducible() -> None:
    result_a = quantlab.monte_carlo_portfolio(
        [0.01, 0.02],
        [[0.04, 0.01], [0.01, 0.09]],
        [0.5, 0.5],
        initial_value=100.0,
        horizon_steps=20,
        n_scenarios=100,
        seed=123,
    )
    result_b = quantlab.monte_carlo_portfolio(
        [0.01, 0.02],
        [[0.04, 0.01], [0.01, 0.09]],
        [0.5, 0.5],
        initial_value=100.0,
        horizon_steps=20,
        n_scenarios=100,
        seed=123,
    )
    np.testing.assert_array_equal(result_a.terminal_values, result_b.terminal_values)
    assert result_a.seed == 123
    assert result_a.assumptions[-1] == "Simulation results are not forecasts or guarantees."


def test_historical_scenario_known_answer() -> None:
    returns = pd.DataFrame(
        {"A": [0.10, -0.05, 0.20], "B": [0.20, 0.10, -0.10]},
        index=pd.date_range("2024-01-01", periods=3, freq="D"),
    )
    result = quantlab.historical_scenario(returns, [0.25, 0.75])
    expected = np.array([0.10, -0.05, 0.20]) * 0.25 + np.array([0.20, 0.10, -0.10]) * 0.75
    np.testing.assert_allclose(result.portfolio_returns.to_numpy(), expected)
    assert result.cumulative_return == pytest.approx(np.prod(1.0 + expected) - 1.0)


def test_hypothetical_and_stress_scenarios() -> None:
    returns = pd.DataFrame(
        {"A": [0.01, 0.02], "B": [-0.01, 0.03]},
        index=pd.date_range("2024-01-01", periods=2, freq="D"),
    )
    shock = quantlab.hypothetical_scenario(
        returns,
        [0.5, 0.5],
        {"A": -0.10, "B": -0.20},
    )
    assert shock.metadata["shocks"] == {"A": -0.10, "B": -0.20}
    stresses = quantlab.portfolio_stress_test(
        returns,
        [0.5, 0.5],
        {"crash": {"A": -0.20, "B": -0.30}},
    )
    comparison = quantlab.scenario_comparison(stresses)
    assert "crash" in comparison.index


def test_bootstrap_seed_reproducible() -> None:
    returns = pd.DataFrame(
        {"A": [-0.01, 0.02, 0.03, -0.02], "B": [0.01, 0.01, -0.01, 0.02]}
    )
    a = quantlab.bootstrap_portfolio(
        returns, [0.5, 0.5], n_samples=100, horizon_steps=12, seed=55
    )
    b = quantlab.bootstrap_portfolio(
        returns, [0.5, 0.5], n_samples=100, horizon_steps=12, seed=55
    )
    np.testing.assert_array_equal(a.terminal_returns, b.terminal_returns)


def test_invalid_simulation_inputs() -> None:
    with pytest.raises(Exception, match="covariance dimensions"):
        quantlab.monte_carlo_portfolio(
            [0.01, 0.02],
            [[0.04, 0.01]],
            [0.5, 0.5],
        )
    with pytest.raises(Exception, match="weights must sum"):
        quantlab.historical_scenario(pd.DataFrame({"A": [0.01]}), [0.2])

    with pytest.raises(Exception, match="n_scenarios"):
        quantlab.monte_carlo_portfolio(
            [0.01],
            [[0.04]],
            [1.0],
            n_scenarios=1_000_001,
        )


def test_machine_readable_report_and_repeatability() -> None:
    report = quantlab.build_report(
        "smoke",
        input_metadata={"rows": 3, "columns": ["A", "B"]},
        assumptions=["Test assumption"],
        parameters={"seed": 123},
        results={"value": [1, 2, 3]},
        seed=123,
        provenance={"source": "deterministic fixture"},
    )
    assert report.to_dict()["schema_version"] == "1.0"
    parsed = __import__("json").loads(report.to_json())
    assert parsed["seed"] == 123

    check = quantlab.repeatability_check(
        lambda: quantlab.build_report(
            "repeat",
            parameters={"seed": 123},
            results={"value": 42},
            seed=123,
        ),
        n_runs=3,
    )
    assert check["repeatable"] is True


def test_sensitivity_and_dataframe_summary() -> None:
    returns = pd.DataFrame(
        {"A": [0.01, 0.02, -0.03], "B": [0.02, -0.01, 0.01]}
    )
    sensitivity = quantlab.sensitivity_analysis(
        returns,
        [0.5, 0.5],
        "A",
        [-0.05, -0.10],
    )
    assert list(sensitivity.index) == [-0.05, -0.10]
    summary = quantlab.summarize_dataframe(
        pd.DataFrame({"A": [1.0, None], "B": [2.0, 3.0]})
    )
    assert summary["rows"] == 2
    assert summary["missing_by_column"]["A"] == 1
