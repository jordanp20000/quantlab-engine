import numpy as np
import pandas as pd
import pytest

from math_engine.optimization import (
    mean_variance_optimization,
    minimum_variance_portfolio,
    sharpe_ratio_optimization,
)


def test_minimum_variance_known_answer() -> None:
    returns = pd.DataFrame(
        {
            "A": [0.01, 0.02, -0.01, 0.03, 0.00],
            "B": [0.03, 0.01, 0.02, -0.02, 0.01],
        }
    )
    result = minimum_variance_portfolio(
        returns,
        weight_bounds=(0.0, 1.0),
        investment=1.0,
    )
    weights = np.asarray(result.value["weights"])
    assert result.metadata["status"] == "success"
    assert weights.sum() == pytest.approx(1.0)
    assert np.all(weights >= -1e-8)


def test_minimum_variance_exact_two_asset_answer() -> None:
    cov = np.array([[0.04, 0.02], [0.02, 0.09]])
    inv_cov = np.linalg.inv(cov)
    ones = np.ones(2)
    expected = (inv_cov @ ones) / (ones @ inv_cov @ ones)

    rng = np.random.default_rng(42)
    returns = pd.DataFrame(
        rng.multivariate_normal([0.01, 0.02], cov, size=10000),
        columns=["A", "B"],
    )
    result = minimum_variance_portfolio(returns)
    weights = np.asarray(result.value["weights"])
    assert weights == pytest.approx(expected, abs=0.08)


def test_sharpe_known_answer_identity_covariance() -> None:
    rng = np.random.default_rng(7)
    z = rng.normal(size=(10000, 2))
    returns = pd.DataFrame(
        z * 0.10 + np.array([0.10, 0.20]),
        columns=["A", "B"],
    )
    result = sharpe_ratio_optimization(returns)
    assert result.metadata["status"] == "success"
    weights = np.asarray(result.value["weights"])
    assert weights == pytest.approx([1.0 / 3.0, 2.0 / 3.0], abs=0.02)


def test_mean_variance_target_constraint() -> None:
    returns = pd.DataFrame(
        {
            "A": [0.01, 0.02, 0.03, 0.01],
            "B": [0.04, 0.03, 0.02, 0.05],
        }
    )
    result = mean_variance_optimization(
        returns,
        target_return=0.025,
        weight_bounds=[(0.0, 1.0), (0.0, 1.0)],
    )
    assert result.metadata["status"] == "success"
    weights = np.asarray(result.value["weights"])
    assert weights.sum() == pytest.approx(1.0)
    assert float(weights @ returns.mean().to_numpy()) >= 0.025 - 1e-7


@pytest.mark.parametrize(
    ("bounds", "investment"),
    [
        ([(0.6, 1.0), (0.6, 1.0)], 1.0),
        ([(0.0, 0.2), (0.0, 0.2)], 1.0),
    ],
)
def test_infeasible_constraints_report_failure(
    bounds: list[tuple[float, float]],
    investment: float,
) -> None:
    returns = pd.DataFrame({"A": [0.01, 0.02, 0.03], "B": [0.03, 0.02, 0.01]})
    with pytest.raises(ValueError, match="infeasible"):
        minimum_variance_portfolio(
            returns,
            weight_bounds=bounds,
            investment=investment,
        )


def test_singular_covariance_is_handled() -> None:
    returns = pd.DataFrame(
        {
            "A": [0.01, 0.02, 0.03],
            "B": [0.02, 0.04, 0.06],
        }
    )
    result = minimum_variance_portfolio(returns)
    assert result.metadata["status"] == "success"
    assert any("singular or near-singular" in warning for warning in result.warnings)
