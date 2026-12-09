"""Compare a Phase 9 probability tilt with the published equal-weight SPUS demo."""

import argparse
import json
from pathlib import Path

import exchange_calendars as xc
import numpy as np
import pandas as pd

from .data.reconciliation import save_json, sha256
from .portfolio_demo import DEMO_CONFIG, build_paths, performance

BASELINE = Path("reports/portfolio_demo_spus/results.json")
ENTRY_INPUT = Path("reports/portfolio_demo_spus_phase9/entry_predictions.json")
STRENGTH = 0.5


def tilt_weights(predictions, tickers):
    by_ticker = {row["ticker"]: row for row in predictions}
    if len(by_ticker) != len(predictions) or not set(tickers) <= by_ticker.keys():
        raise ValueError("Missing or duplicate predictions for the demo universe")

    allocation = {}
    for ticker in tickers:
        row = by_ticker[ticker]
        ret = row["return_probabilities"]
        risk = row["risk_probabilities"]
        for values, labels in ((ret, {"Lower", "Middle", "Higher"}), (risk, {"Low", "Medium", "High"})):
            p = np.array(list(values.values()), dtype=float)
            if (set(values) != labels or not np.isfinite(p).all() or (p < 0).any()
                    or (p > 1).any() or not np.isclose(p.sum(), 1, rtol=0, atol=1e-9)):
                raise ValueError(f"Invalid class probabilities for {ticker}")
        return_factor = 1 + STRENGTH * (ret["Higher"] - ret["Lower"])
        risk_factor = 1 + STRENGTH * (risk["Low"] - risk["High"])
        allocation[ticker] = return_factor * risk_factor
    scores = pd.Series(allocation, dtype=float)
    return scores / scores.sum()


def run(repo, prices_path, entry_path, out):
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")
    baseline_path = repo / BASELINE
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    pipeline = json.loads((repo / "configs/data_pipeline.json").read_text(encoding="utf-8"))
    list_path = repo / DEMO_CONFIG
    tickers = json.loads(list_path.read_text(encoding="utf-8"))["company_tickers"]
    entry = json.loads(entry_path.read_text(encoding="utf-8"))
    prices_path = prices_path or repo / pipeline["input_path"]
    if (sha256(prices_path) != baseline["price_input_sha256"]
            or sha256(list_path) != baseline["stock_list_sha256"]
            or tickers != [row["ticker"] for row in baseline["holdings"]]):
        raise ValueError("Expected the same audited prices and stock list as the original demo")

    prediction_day = pd.Timestamp(entry["session_date"])
    start, end = pd.Timestamp(baseline["start_session"]), pd.Timestamp(baseline["end_session"])
    calendar = xc.get_calendar("XNYS", start=prediction_day - pd.Timedelta(days=7), end=end)
    if (entry["decision_time"] != "after_close" or entry["horizon_trading_sessions"] != 20
            or entry["evidence_status"] != "development_only"
            or entry["audited_price_sha256"] != baseline["price_input_sha256"]
            or prediction_day != calendar.previous_session(start)):
        raise ValueError("Use the previous session's after-close Phase 9 predictions")
    for task in ("return", "risk"):
        if pd.Timestamp(entry["models"][task]["training"]["max_target_window_end"]) >= prediction_day:
            raise ValueError("A training label overlaps the prediction date")

    weights = tilt_weights(entry["predictions"], tickers)
    sessions = calendar.sessions_in_range(start, end)
    stocks, equal, spy = build_paths(pd.read_csv(prices_path), tickers, sessions)
    varied = stocks.mul(weights * len(tickers))
    predicted = varied.sum(axis=1)
    daily_values = [
        {
            "date": session.date().isoformat(),
            "prediction_weighted_usd": round(float(predicted.loc[session]), 2),
            "equal_weight_usd": round(float(equal.loc[session]), 2),
            "spy_usd": round(float(spy.loc[session]), 2),
        }
        for session in sessions
    ]
    if [
        {"date": row["date"], "portfolio_usd": row["equal_weight_usd"], "spy_usd": row["spy_usd"]}
        for row in daily_values
    ] != baseline["daily_values"]:
        raise ValueError("Recomputed benchmark paths differ from the published demo")

    result = {
        "prediction_input_sha256": sha256(entry_path),
        "baseline_sha256": sha256(baseline_path),
        "price_input_sha256": baseline["price_input_sha256"],
        "stock_list_sha256": baseline["stock_list_sha256"],
        "predictions_as_of": entry["session_date"],
        "prediction_horizon_trading_sessions": entry["horizon_trading_sessions"],
        "start_session": baseline["start_session"],
        "end_session": baseline["end_session"],
        "starting_value_usd": baseline["starting_value_usd"],
        "closing_valuations": len(sessions),
        "weight_method": "normalize((1 + 0.5*(P(Higher)-P(Lower))) * (1 + 0.5*(P(Low)-P(High))))",
        "performance": {
            "prediction_weighted": performance(predicted),
            "equal_weight": performance(equal),
            "spy": performance(spy),
        },
        "holdings": [
            {
                "ticker": ticker,
                "initial_weight_pct": round(float(weights[ticker]) * 100, 6),
                "ending_weight_pct": round(float(varied[ticker].iloc[-1] / predicted.iloc[-1]) * 100, 6),
                "period_return_pct": round(float((stocks[ticker].iloc[-1] / stocks[ticker].iloc[0] - 1) * 100), 6),
            }
            for ticker in tickers
        ],
        "daily_values": daily_values,
    }
    out.mkdir(parents=True, exist_ok=False)
    save_json(out / "results.json", result)
    print(json.dumps(result["performance"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="Path to the registered audited prices")
    parser.add_argument("--predictions", type=Path, default=ENTRY_INPUT)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    run(Path.cwd(), args.prices, args.predictions, args.out)
