import pandas as pd
import pytest

import quantlab
from quantlab.exceptions import QuantLabDataError


def test_risk_cvar_uses_return_tail() -> None:
    returns = pd.Series([-0.10, -0.05, 0.01, 0.02, 0.03])

    result = quantlab.risk(returns)

    assert result.cvar == pytest.approx(-0.10)


def test_portfolio_weights_must_sum_to_one() -> None:
    holdings = pd.DataFrame(
        {
            "ticker": ["AAA", "BBB"],
            "weight": [0.3, 0.3],
        }
    )

    with pytest.raises(QuantLabDataError, match=r"must sum to 1\.0"):
        quantlab.load_and_normalize(holdings, data_type="portfolio_holdings")


def test_invalid_timestamp_is_not_silently_discarded() -> None:
    frame = pd.DataFrame(
        {
            "date": ["2024-01-01", "not-a-date"],
            "close": [100.0, 101.0],
        }
    )

    with pytest.raises(QuantLabDataError, match="unparseable observation"):
        quantlab.load_portfolio(
            frame,
            datetime_column="date",
            price_column="close",
        )


def test_performance_calmar_is_nan_when_no_drawdown() -> None:
    frame = pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=253, freq="D"),
            "close": [100.0 * (1.001 ** i) for i in range(253)],
        }
    )
    data = quantlab.load_portfolio(frame, datetime_column="date", price_column="close")

    result = quantlab.performance(data)

    assert result.annualized_volatility > 0
    assert pd.isna(result.calmar_ratio)
