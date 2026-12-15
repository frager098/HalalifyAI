from fastapi.testclient import TestClient

from src.api.main import app


client = TestClient(app)


def test_portfolio_summary_keeps_the_published_screening_counts():
    response = client.get("/fyp/portfolio")

    assert response.status_code == 200
    data = response.json()
    assert data["period"] == {"start": "2024-08-01", "end": "2025-12-31", "closing_valuations": 356}
    assert len(data["daily_values"]) == 356
    assert len(data["rebalances"]) == 17
    assert data["performance"]["equal_weight"]["ending_value_usd"] == 11825.27
    assert data["performance"]["spy"]["ending_value_usd"] == 12787.51
    assert data["independent_screening"] == {
        "as_of": "2025-12-31",
        "counts": {"fails_initial_filters": 22, "needs_review": 28, "passes_research_filters": 0},
    }


def test_rebalance_exposes_separate_forecasts_for_every_holding():
    response = client.get("/fyp/portfolio/rebalances/2025-12-01")
    assert response.status_code == 200
    data = response.json()
    assert data["rebalance"]["signal_date"] == "2025-11-28"
    assert data["rebalance"]["excluded_failed_tickers"] == ["AAPL", "TMO", "UPS"]
    assert data["horizon_trading_sessions"] == 20
    assert len(data["holdings"]) == 20
    assert all(row["target_weight_pct"] == 5 for row in data["holdings"])
    assert [row["ticker"] for row in data["return_predictions"]] == data["rebalance"]["included_tickers"]
    assert [row["ticker"] for row in data["risk_predictions"]] == data["rebalance"]["included_tickers"]
    assert {"Lower", "Middle", "Higher"} == data["return_predictions"][0]["probabilities"].keys()
    assert {"Low", "Medium", "High"} == data["risk_predictions"][0]["probabilities"].keys()


def test_invalid_and_missing_rebalance_dates():
    assert client.get("/fyp/portfolio/rebalances/invalid").status_code == 422
    assert client.get("/fyp/portfolio/rebalances/2025-12-02").status_code == 404
