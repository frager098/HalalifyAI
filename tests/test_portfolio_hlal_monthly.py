import copy

import pandas as pd
import pytest

from src.portfolio_hlal_monthly import backtest


@pytest.fixture
def inputs():
    return {
        "begin": "2024-08-01",
        "end": "2024-08-02",
        "snapshots": [{
            "accepted_at_et": "2024-07-29T13:59:03-04:00", "holdings_as_of": "2024-05-31",
            "accession": "fund", "stock_tickers": ["AAA", "BBB"],
        }],
        "financial_reports": {
            "a": {"ticker": "AAA", "available_from_session": "2024-07-30",
                  "report_date": "2024-06-30", "failed_checks": ["debt"]},
        },
        "screening_by_signal": [{
            "signal_date": "2024-07-31",
            "stocks": {"AAA": {"status": "fails_initial_filters", "accession": "a"},
                       "BBB": {"status": "needs_review"}},
        }],
    }


def test_equal_weight_uses_available_screen_and_ignores_forecasts(inputs):
    prices = pd.DataFrame([
        {"ticker": ticker, "session_date": day, "close": close, "adjusted_close": close,
         "volume": 10, "dataset_version": "test", "share_basis_verified": True,
         "return_transition_verified": True}
        for ticker, closes in (("BBB", [10, 12]), ("SPY", [10, 11]))
        for day, close in zip(pd.to_datetime(["2024-08-01", "2024-08-02"]), closes, strict=True)
    ])
    result = backtest(prices, inputs, ["AAA", "BBB"])
    assert result["rebalances"][0]["included_tickers"] == ["BBB"]
    assert result["rebalances"][0]["excluded_failed_tickers"] == ["AAA"]
    assert result["daily_values"][-1] == {"date": "2024-08-02", "equal_weight": 12000, "spy": 11000}
    with_forecasts = copy.deepcopy(inputs)
    with_forecasts["stock_predictions"] = {"AAA": "higher", "BBB": "lower"}
    assert backtest(prices, with_forecasts, ["AAA", "BBB"]) == result


def test_rejects_unpublished_holdings_and_later_screening(inputs):
    future_holdings = copy.deepcopy(inputs)
    future_holdings["snapshots"][0]["accepted_at_et"] = "2024-08-02T10:00:00-04:00"
    with pytest.raises(ValueError, match="No published fund holdings"):
        backtest(pd.DataFrame(), future_holdings, ["AAA", "BBB"])

    inputs["financial_reports"]["a"]["available_from_session"] = "2024-08-01"
    with pytest.raises(ValueError, match="Later or mismatched screening evidence"):
        backtest(pd.DataFrame(), inputs, ["AAA", "BBB"])
