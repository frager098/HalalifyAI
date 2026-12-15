import pandas as pd
import pytest

from src.portfolio_demo import build_paths, display_predictions, hlal_holdings, performance
from src.screening.export_review_inputs import WAHED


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


def test_demo_displays_classes_and_rejects_stale_or_missing_forecasts():
    source = {
        "session_date": "2025-10-29", "decision_time": "after_close",
        "horizon_trading_sessions": 20, "evidence_status": "development_only",
        "audited_price_sha256": "snapshot",
        "predictions": [{
            "ticker": "AAA",
            "return_probabilities": {"Middle": 0.4, "Higher": 0.2, "Lower": 0.4},
            "risk_probabilities": {"Low": 0.1, "Medium": 0.3, "High": 0.6},
        }],
    }
    row, = display_predictions(source, ["AAA"], "2025-10-29", "snapshot")
    assert row["return_class"] == "Lower"
    assert row["risk_class"] == "High"
    assert row["risk_probabilities"]["High"] == 0.6
    with pytest.raises(ValueError, match="prior-session"):
        display_predictions(source, ["AAA"], "2025-10-30", "snapshot")
    with pytest.raises(ValueError, match="one prediction"):
        display_predictions(source, ["AAA", "BBB"], "2025-10-29", "snapshot")


def test_hlal_only_excludes_failed_holdings_from_the_filtered_portfolio():
    companies = [
        {"ticker": "AAA", "wahed_holding": {"reported_name": "Company A"},
         "research_status": "fails_initial_filters"},
        {"ticker": "BBB", "wahed_holding": {"reported_name": "Company B"},
         "research_status": "needs_review"},
        {"ticker": "CCC", "wahed_holding": None,
         "research_status": "passes_research_filters"},
    ]
    snapshot = {
        "external_holdings_source": WAHED.copy(),
        "information_cutoff": "2025-12-31",
        "companies": companies,
    }
    holdings = hlal_holdings(snapshot, ["AAA", "BBB", "CCC"])
    assert holdings["company_tickers"] == ["BBB"]
    assert holdings["forecast_tickers"] == ["AAA", "BBB"]
    assert holdings["excluded_failed_tickers"] == ["AAA"]

    unfiltered = hlal_holdings(snapshot, ["AAA", "BBB", "CCC"], exclude_failed=False)
    assert unfiltered["company_tickers"] == ["AAA", "BBB"]
    assert unfiltered["excluded_failed_tickers"] == []
    assert holdings["holdings_as_of"] == "2025-08-31"
    assert holdings["filing_accepted_at_et"] == "2025-10-29T11:12:41-04:00"
    assert companies[0]["research_status"] == "fails_initial_filters"
    with pytest.raises(ValueError, match="registered filing and research universe"):
        hlal_holdings(snapshot, ["AAA", "CCC"])
    snapshot["external_holdings_source"]["holdings_as_of"] = "2025-11-30"
    with pytest.raises(ValueError, match="registered filing and research universe"):
        hlal_holdings(snapshot, ["AAA", "BBB", "CCC"])
