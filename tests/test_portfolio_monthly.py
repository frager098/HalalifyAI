import exchange_calendars as xc
import pandas as pd
import pytest

from src.portfolio_monthly import backtest, latest_snapshot, one_way_turnover


def test_holdings_are_available_before_the_signal():
    old = {"accepted_at_et": "2025-01-25T12:30:00-05:00", "holdings_as_of": "2024-11-30"}
    new = {"accepted_at_et": "2025-04-29T12:30:00-04:00", "holdings_as_of": "2025-02-28"}
    assert latest_snapshot([old, new], pd.Timestamp("2025-04-29")) == old
    assert latest_snapshot([old, new], pd.Timestamp("2025-04-30")) == new


def test_turnover_includes_stocks_added_and_removed():
    previous = pd.Series({"A": 0.6, "B": 0.4})
    target = pd.Series({"A": 0.5, "C": 0.5})
    assert one_way_turnover(previous, target) == pytest.approx(0.5)


def test_rebalance_changes_holdings_at_close_without_breaking_the_value_path():
    snapshot_a = {"accepted_at_et": "2024-07-26T12:00:00-04:00", "holdings_as_of": "2024-05-31",
                  "accession": "a", "stock_tickers": ["AAA"]}
    snapshot_b = {"accepted_at_et": "2024-08-27T12:00:00-04:00", "holdings_as_of": "2024-08-25",
                  "accession": "b", "stock_tickers": ["BBB"]}

    def forecasts(ticker):
        return [{"ticker": ticker, "return_probabilities": {"Lower": .2, "Middle": .3, "Higher": .5},
                 "risk_probabilities": {"Low": .2, "Medium": .3, "High": .5}}]

    source = {"begin": "2024-08-01", "end": "2024-09-04",
              "models": {"return": {"training": {"max_target_window_end": "2024-06-28"}}},
              "snapshots": [snapshot_a, snapshot_b],
              "rebalances": [
                  {"rebalance_date": "2024-08-01", "signal_date": "2024-07-31", "sec_accession": "a",
                   "predictions": forecasts("AAA")},
                  {"rebalance_date": "2024-09-03", "signal_date": "2024-08-30", "sec_accession": "b",
                   "predictions": forecasts("BBB")},
              ]}
    days = xc.get_calendar("XNYS").sessions_in_range(source["begin"], source["end"])
    rows = []
    for day in days:
        for ticker in ("AAA", "BBB", "SPY"):
            close = 10
            if ticker == "AAA" and day == pd.Timestamp("2024-09-03"):
                close = 20
            if ticker == "BBB" and day == pd.Timestamp("2024-09-04"):
                close = 15
            rows.append({"ticker": ticker, "session_date": day, "close": close,
                         "adjusted_close": close, "volume": 10, "dataset_version": "test",
                         "share_basis_verified": True, "return_transition_verified": True})
    result = backtest(pd.DataFrame(rows), source, {"AAA", "BBB"})
    assert result["daily_values"][-2]["prediction_weighted"] == 20_000
    assert result["daily_values"][-1]["prediction_weighted"] == 30_000
    assert result["daily_values"][-1]["equal_weight"] == 30_000
    assert result["daily_values"][-1]["spy"] == 10_000
    assert result["rebalances"][1]["one_way_turnover_pct"]["prediction_weighted"] == 100
