"""Expose the verified independent Shariah screening snapshot."""

from functools import lru_cache
import json
from pathlib import Path
import sqlite3

from fastapi import APIRouter, HTTPException

from ..screening import akinda

router = APIRouter(prefix="/fyp/screening", tags=["Shariah screening"])
REPORT = Path(__file__).resolve().parents[2] / "reports/screening/ftse_yasaar_2025_v13"

CHECKS = {
    "debt": "Interest-bearing debt",
    "cash_and_interest_items": "Cash and interest-bearing items",
    "receivables_and_cash": "Receivables and cash",
    "income": "Interest and non-compliant income",
    "business_revenue_exposure": "Prohibited business revenue",
}


@router.get("")
@lru_cache(maxsize=1)
def published_screening():
    """Serve the saved research verdicts and research tasks without recalculating them."""
    try:
        result = json.loads((REPORT / "results.json").read_bytes())
        review = json.loads((REPORT / "remaining_review.json").read_bytes())
    except (OSError, ValueError) as error:
        raise HTTPException(503, "The published Shariah screening data is unavailable") from error

    tasks_by_ticker = {item["ticker"]: item["next_actions"] for item in review["companies"]}
    summary = result["summary"]
    profile = summary["profile"]
    companies = []
    for company in result["companies"]:
        ticker = company["ticker"]
        checks = {key: company["checks"][key] for key in CHECKS if key != "business_revenue_exposure"}
        checks["business_revenue_exposure"] = company["business"]
        companies.append({
            "ticker": ticker,
            "research_status": company["research_status"],
            "portfolio_eligible": company["portfolio_eligible"],
            "failed_checks": [
                "business_revenue_exposure" if key == "business" else key for key in company["failed_checks"]
            ],
            "missing_or_incomplete_checks": company["missing_or_incomplete_checks"],
            "checks": [
                {
                    "key": key,
                    "label": label,
                    "status": checks[key]["status"],
                    "reason": checks[key].get("reason"),
                }
                for key, label in CHECKS.items()
            ],
            "filing_url": company["source_url"],
            "business_filing_url": company["business"].get("source_url"),
            "financial_period_end": company["reporting_date"],
            "has_separate_gross_interest_observation": company["source_coverage"]["gross_interest_observation_found"],
            "next_actions": tasks_by_ticker[ticker],
        })

    return {
        "as_of": summary["evidence_as_of"],
        "current_market_screen": not summary["not_current_market_screen"],
        "methodology": profile["reference"],
        "methodology_url": profile["source_url"],
        "counts": summary["counts"],
        "companies": companies,
    }

@router.get("/akinda/{ticker}")
def akinda_verdict(ticker: str):
    """Serve one stored third-party verdict without applying it to the FTSE screen."""
    if ticker not in akinda.project_tickers():
        raise HTTPException(404, "Stock is outside the screening universe")
    try:
        result = akinda.lookup(ticker)
    except sqlite3.Error as error:
        raise HTTPException(503, "Akinda screening cache is temporarily unavailable") from error
    return {"ticker": ticker, "provider": "Akinda", "methodology": "AAOIFI", "result": result}
