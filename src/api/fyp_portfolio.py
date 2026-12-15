"""Serve the published historical FYP portfolio and its saved forecasts."""

from collections import defaultdict
from datetime import date
from functools import lru_cache
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/fyp/portfolio", tags=["FYP portfolio"])

REPORTS = Path(__file__).resolve().parents[2] / "reports"
PORTFOLIO = REPORTS / "portfolio_hlal_monthly"
SCREENING = REPORTS / "screening/ftse_yasaar_2025_v13/screening_inputs.json"


@lru_cache(maxsize=1)
def study():
    try:
        results = json.loads((PORTFOLIO / "results.json").read_bytes())
        forecast_data = json.loads((PORTFOLIO / "forecasts.json").read_bytes())
        screen = json.loads(SCREENING.read_bytes())
    except (OSError, ValueError) as error:
        raise HTTPException(503, "The published portfolio data is unavailable") from error

    forecast_rows = defaultdict(dict)
    for row in forecast_data["forecasts"]:
        key = (row["rebalance_date"], row["signal_date"])
        if row["ticker"] in forecast_rows[key]:
            raise HTTPException(503, "The published portfolio forecasts have duplicate records")
        forecast_rows[key][row["ticker"]] = row

    details = {}
    for month in results["rebalances"]:
        month_date = month["rebalance_date"]
        tickers = month["included_tickers"]
        forecasts = forecast_rows.pop((month_date, month["signal_date"]), {})
        if set(tickers) != set(forecasts):
            raise HTTPException(503, "The published forecasts do not match the portfolio holdings")
        details[month_date] = {
            "rebalance": month,
            "horizon_trading_sessions": forecast_data["horizon_trading_sessions"],
            "holdings": [
                {"ticker": ticker, "target_weight_pct": month["equal_weight_pct"]}
                for ticker in tickers
            ],
            "return_predictions": [
                {"ticker": ticker, "classification": forecasts[ticker]["return_class"],
                 "probabilities": forecasts[ticker]["return_probabilities"]}
                for ticker in tickers
            ],
            "risk_predictions": [
                {"ticker": ticker, "classification": forecasts[ticker]["risk_class"],
                 "probabilities": forecasts[ticker]["risk_probabilities"]}
                for ticker in tickers
            ],
        }
    if forecast_rows:
        raise HTTPException(503, "The published forecasts contain unexpected rebalance dates")

    summary = {
        "source": "Wahed HLAL",
        "benchmark": "SPY",
        "allocation": "monthly_equal_weight",
        "period": {
            "start": results["start_session"],
            "end": results["end_session"],
            "closing_valuations": results["closing_valuations"],
        },
        "starting_value_usd": results["starting_value_usd"],
        "performance": results["performance"],
        "daily_values": results["daily_values"],
        "rebalances": [
            {"date": month["rebalance_date"], "stock_count": month["stock_count"]}
            for month in results["rebalances"]
        ],
        "independent_screening": {
            "as_of": screen["information_cutoff"],
            "counts": {"passes_research_filters": 0, **screen["counts"]["research_statuses"]},
        },
    }
    return summary, details


@router.get("")
def portfolio_summary():
    summary, _ = study()
    return summary


@router.get("/rebalances/{rebalance_date}")
def portfolio_rebalance(rebalance_date: date):
    _, details = study()
    detail = details.get(rebalance_date.isoformat())
    if detail is None:
        raise HTTPException(404, "No portfolio rebalance on this date")
    return detail
