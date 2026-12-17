import json

from fastapi.testclient import TestClient

from src.api.fyp_screening import REPORT
from src.api.main import app

client = TestClient(app)


def test_screening_api_preserves_all_published_verdicts_and_eligibility():
    saved = json.loads((REPORT / "results.json").read_bytes())
    response = client.get("/fyp/screening")

    assert response.status_code == 200
    data = response.json()
    assert data["as_of"] == "2025-12-31"
    assert data["current_market_screen"] is False
    assert data["counts"] == {"passes_research_filters": 0, "fails_initial_filters": 22, "needs_review": 28}
    assert len(data["companies"]) == 50
    for row, original in zip(data["companies"], saved["companies"], strict=True):
        assert row["ticker"] == original["ticker"]
        assert row["research_status"] == original["research_status"]
        assert row["portfolio_eligible"] is original["portfolio_eligible"]
        assert row["missing_or_incomplete_checks"] == original["missing_or_incomplete_checks"]
    rows = {row["ticker"]: row for row in data["companies"]}
    assert rows["JPM"]["failed_checks"] == ["business_revenue_exposure"]
    assert "business_revenue_exposure" in rows["AMD"]["missing_or_incomplete_checks"]
    assert rows["MSFT"]["has_separate_gross_interest_observation"] is False
    assert rows["MSFT"]["next_actions"]
    assert rows["AAPL"]["filing_url"].startswith("https://www.sec.gov/")
