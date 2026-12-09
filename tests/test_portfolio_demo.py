import pandas as pd
import pytest

from src.portfolio_demo import build_paths, performance


@pytest.fixture
def prices():
    sessions = pd.DatetimeIndex(["2025-10-30", "2025-10-31", "2025-11-03"])
    rows = []
    for ticker, closes in {"AAA": [10, 12, 14], "BBB": [10, 10, 8], "SPY": [10, 11, 10]}.items():
        for i, (day, close) in enumerate(zip(sessions, closes)):
            rows.append({
                "ticker": ticker, "session_date": day, "close": close,
                "adjusted_close": close, "volume": 5, "dataset_version": "test",
                "share_basis_verified": True, "return_transition_verified": i > 0,
            })
    return pd.DataFrame(rows), sessions


def test_equal_weight_portfolio_holds_instead_of_rebalancing(prices):
    data, sessions = prices
    stocks, portfolio, benchmark = build_paths(data, ["AAA", "BBB"], sessions)
    assert stocks.iloc[0].to_dict() == {"AAA": 5000, "BBB": 5000}
    assert stocks.iloc[-1].to_dict() == {"AAA": 7000, "BBB": 4000}
    assert portfolio.tolist() == [10000, 11000, 11000]
    assert benchmark.tolist() == [10000, 11000, 10000]
    assert performance(benchmark)["max_drawdown_pct"] == pytest.approx(-100 / 11)


def test_missing_session_is_rejected(prices):
    data, sessions = prices
    with pytest.raises(ValueError, match="missing a trading session"):
        build_paths(data.drop(index=1), ["AAA", "BBB"], sessions)


def test_unverified_transition_after_entry_is_rejected(prices):
    data, sessions = prices
    data.loc[1, "return_transition_verified"] = False
    with pytest.raises(ValueError, match="Unverified return transition"):
        build_paths(data, ["AAA", "BBB"], sessions)
