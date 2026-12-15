"""Run a fixed-window equal-weight portfolio from dated fund holdings."""

import argparse
from datetime import date, datetime
import json
from math import isclose, isfinite
from pathlib import Path

import exchange_calendars as xc
import pandas as pd

from .data.price_audit import require_audited_prices
from .data.reconciliation import save_json, sha256
from .screening.export_review_inputs import WAHED

STARTING_VALUE = 10_000
BENCHMARK = "SPY"
DEMO_CONFIG = Path("configs/portfolio_demo_spus_20250831.json")
ENTRY_PREDICTIONS = Path("reports/portfolio_demo_spus_phase9/entry_predictions.json")
HLAL_HOLDINGS = Path("reports/screening/ftse_yasaar_2025_v13/screening_inputs.json")
HLAL_PREDICTIONS = Path("reports/portfolio_demo_hlal/entry_predictions.json")
PREDICTION_CLASSES = {"return": ("Lower", "Middle", "Higher"), "risk": ("Low", "Medium", "High")}


def build_paths(prices, tickers, sessions):
    """Build gross buy-and-hold values from a complete, verified price panel."""
    symbols = [*tickers, BENCHMARK]
    if not tickers or len(set(symbols)) != len(symbols) or len(sessions) < 2:
        raise ValueError("Expected unique stocks, a separate benchmark and at least two sessions")
    prices = require_audited_prices(prices[prices["ticker"].isin(symbols)])
    window = prices[prices["session_date"].isin(sessions)]
    expected = pd.MultiIndex.from_product([sessions, symbols], names=["session_date", "ticker"])
    panel = window.set_index(["session_date", "ticker"]).reindex(expected)
    if panel["adjusted_close"].isna().any():
        raise ValueError("A demo stock or benchmark is missing a trading session")
    if not panel["share_basis_verified"].all():
        raise ValueError("Unverified share basis in the demo window")
    after_entry = panel.index.get_level_values("session_date") > sessions[0]
    if not panel.loc[after_entry, "return_transition_verified"].all():
        raise ValueError("Unverified return transition after the entry close")

    closes = panel["adjusted_close"].unstack("ticker").loc[:, symbols]
    growth = closes.div(closes.iloc[0])
    stocks = growth[tickers] * (STARTING_VALUE / len(tickers))
    portfolio = stocks.sum(axis=1)
    benchmark = growth[BENCHMARK] * STARTING_VALUE
    return stocks, portfolio, benchmark


def performance(values):
    return {
        "ending_value_usd": round(float(values.iloc[-1]), 2),
        "return_pct": round(float((values.iloc[-1] / values.iloc[0] - 1) * 100), 6),
        "max_drawdown_pct": round(float((values / values.cummax() - 1).min() * 100), 6),
    }


def class_probabilities(row, task):
    labels = PREDICTION_CLASSES[task]
    probabilities = row[f"{task}_probabilities"]
    values = probabilities.values()
    if (set(probabilities) != set(labels) or not all(isfinite(p) and 0 <= p <= 1 for p in values)
            or not isclose(sum(values), 1.0, rel_tol=0, abs_tol=1e-9)):
        raise ValueError(f'Invalid class probabilities for {row["ticker"]}')
    return {label: probabilities[label] for label in labels}


def display_predictions(source, tickers, expected_session, price_hash):
    """Present the frozen entry forecasts independently of the portfolio allocation."""
    if (source["session_date"] != expected_session or source["decision_time"] != "after_close"
            or source["horizon_trading_sessions"] != 20
            or source["evidence_status"] != "development_only"
            or source["audited_price_sha256"] != price_hash):
        raise ValueError("Expected the prior-session Phase 9 predictions for this demo")
    rows = {row["ticker"]: row for row in source["predictions"]}
    if len(rows) != len(source["predictions"]) or set(rows) != set(tickers):
        raise ValueError("Expected one prediction for every demo stock")
    result = []
    for ticker in tickers:
        ret = class_probabilities(rows[ticker], "return")
        risk = class_probabilities(rows[ticker], "risk")
        result.append({
            "ticker": ticker,
            "return_class": max(ret, key=ret.__getitem__),
            "risk_class": max(risk, key=risk.__getitem__),
            "return_probabilities": ret,
            "risk_probabilities": risk,
        })
    return result


def hlal_holdings(snapshot, registered_tickers, *, exclude_failed=True):
    """Select holdings from the previously verified SEC snapshot."""
    filing = snapshot["external_holdings_source"]
    companies = snapshot["companies"]
    if filing != WAHED or [row["ticker"] for row in companies] != registered_tickers:
        raise ValueError("HLAL holdings must match the registered filing and research universe")
    held = [row for row in companies if row["wahed_holding"] is not None]
    excluded = [
        row["ticker"] for row in held
        if exclude_failed and row["research_status"] == "fails_initial_filters"
    ]
    return {
        "fund_ticker": filing["ticker"],
        "screening_basis": "Wahed HLAL holdings reported in SEC Form N-PORT",
        "holdings_as_of": filing["holdings_as_of"],
        "filing_accepted_at_et": filing["sec_accepted_at_et"],
        "filing_url": filing["filing_index_url"],
        "demo_cutoff": snapshot["information_cutoff"],
        "company_tickers": [row["ticker"] for row in held if row["ticker"] not in excluded],
        "forecast_tickers": [row["ticker"] for row in held],
        "excluded_failed_tickers": excluded,
    }


def run(repo, prices_path, out, fund="hlal"):
    pipeline = json.loads((repo / "configs/data_pipeline.json").read_text(encoding="utf-8"))
    universe = json.loads((repo / "configs/screening_universe.json").read_text(encoding="utf-8"))
    if fund in ("hlal", "hlal-unfiltered"):
        list_path, prediction_path = repo / HLAL_HOLDINGS, repo / HLAL_PREDICTIONS
        holdings = hlal_holdings(
            json.loads(list_path.read_text(encoding="utf-8")),
            universe["company_tickers"],
            exclude_failed=fund == "hlal",
        )
    elif fund == "spus":
        list_path, prediction_path = repo / DEMO_CONFIG, repo / ENTRY_PREDICTIONS
        holdings = json.loads(list_path.read_text(encoding="utf-8"))
        if (len(holdings["company_tickers"]) != 29
                or not set(holdings["company_tickers"]) <= set(universe["company_tickers"])):
            raise ValueError("Expected the 29 registered SPUS demo stocks in the FYP universe")
        holdings["filing_url"] = holdings["source"]["filing_url"]
    else:
        raise ValueError("Expected 'hlal', 'hlal-unfiltered', or 'spus'")
    tickers = holdings["company_tickers"]
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")

    prices_path = prices_path or (repo / pipeline["input_path"])
    input_hash = sha256(prices_path)
    if input_hash != pipeline["input_sha256"]:
        raise ValueError("Price file differs from the registered audited snapshot")

    filed_day = pd.Timestamp(datetime.fromisoformat(holdings["filing_accepted_at_et"]).date())
    end = pd.Timestamp(date.fromisoformat(holdings["demo_cutoff"]))
    if not pd.Timestamp(holdings["holdings_as_of"]) <= filed_day < end <= pd.Timestamp(pipeline["end"]):
        raise ValueError("Holdings, filing and price cutoff dates are inconsistent")
    calendar = xc.get_calendar("XNYS", start=filed_day, end=end)
    sessions = calendar.sessions_in_range(filed_day, end)
    sessions = sessions[sessions > filed_day]
    prices = pd.read_csv(prices_path)
    stocks, portfolio, benchmark = build_paths(prices, tickers, sessions)

    source = json.loads(prediction_path.read_text(encoding="utf-8"))
    signal = calendar.previous_session(sessions[0]).date().isoformat()
    predictions = [
        row for row in display_predictions(source, holdings.get("forecast_tickers", tickers), signal, input_hash)
        if row["ticker"] in tickers
    ]

    allocated = STARTING_VALUE / len(tickers)
    last = stocks.iloc[-1]
    report = {
        "strategy": "equal_weight_at_entry_buy_and_hold",
        "fund_ticker": holdings["fund_ticker"],
        "eligibility_source": holdings["screening_basis"],
        "filing_url": holdings["filing_url"],
        "holdings_as_of": holdings["holdings_as_of"],
        "filing_accepted_at_et": holdings["filing_accepted_at_et"],
        "stock_list_sha256": sha256(list_path),
        "price_input_sha256": input_hash,
        "start_session": sessions[0].date().isoformat(),
        "end_session": sessions[-1].date().isoformat(),
        "closing_valuations": len(sessions),
        "starting_value_usd": STARTING_VALUE,
        "benchmark": BENCHMARK,
        "portfolio_performance": performance(portfolio),
        "benchmark_performance": performance(benchmark),
        "holdings": [
            {
                "ticker": ticker,
                "initial_weight_pct": round(100 / len(tickers), 6),
                "ending_weight_pct": round(float(last[ticker] / last.sum()) * 100, 6),
                "return_pct": round(float((last[ticker] / allocated - 1) * 100), 6),
            }
            for ticker in tickers
        ],
        "prediction_as_of": signal,
        "prediction_horizon_trading_sessions": source["horizon_trading_sessions"],
        "prediction_input_sha256": sha256(prediction_path),
        "stock_predictions": predictions,
        "daily_values": [
            {
                "date": session.date().isoformat(),
                "portfolio_usd": round(float(portfolio.loc[session]), 2),
                "spy_usd": round(float(benchmark.loc[session]), 2),
            }
            for session in sessions
        ],
    }

    if holdings.get("excluded_failed_tickers"):
        report["screening_exclusions"] = {
            "research_screen_as_of": holdings["demo_cutoff"],
            "tickers": holdings["excluded_failed_tickers"],
            "point_in_time_at_entry": holdings["demo_cutoff"] < report["start_session"],
        }

    out.mkdir(parents=True, exist_ok=False)
    save_json(out / "results.json", report)
    (out / "results.md").write_text(render_report(report), encoding="utf-8")
    print(f"Saved {len(tickers)} holdings and {len(sessions)} closing valuations to {out}")


def render_report(report):
    portfolio = report["portfolio_performance"]
    benchmark = report["benchmark_performance"]
    selection_notes = []
    if exclusions := report.get("screening_exclusions"):
        excluded = ", ".join(exclusions["tickers"])
        selection_notes = [
            f'The **{exclusions["research_screen_as_of"]}** Shariah screen excludes **{excluded}**.',
        ]
        if not exclusions["point_in_time_at_entry"]:
            selection_notes.append("This is a hindsight comparison because the screen is dated after the portfolio entry.")
        selection_notes.append("")
    lines = [
        f'# {report["fund_ticker"]} equal-weight portfolio',
        "",
        *selection_notes,
        f'At the close on **{report["start_session"]}**, the demo split **${report["starting_value_usd"]:,}**',
        f'equally across **{len(report["holdings"])} stocks** and held them through **{report["end_session"]}**.',
        f'The comparison put the same amount into **{report["benchmark"]}**, an S&P 500 fund.',
        "",
        "| | Demo portfolio | SPY comparison |",
        "| --- | ---: | ---: |",
        f'| Ending value | ${portfolio["ending_value_usd"]:,.2f} | ${benchmark["ending_value_usd"]:,.2f} |',
        f'| Period return | {portfolio["return_pct"]:+.2f}% | {benchmark["return_pct"]:+.2f}% |',
        f'| Largest drop from a previous close peak | {abs(portfolio["max_drawdown_pct"]):.2f}% | {abs(benchmark["max_drawdown_pct"]):.2f}% |',
        "",
        "The simulation uses adjusted closes and assumes fractional allocations. Trading costs,",
        "taxes and purification are outside its scope. All holdings start at the same weight",
        "and drift with their returns. SPY serves only as a broad-market comparison.",
        f'The stock list comes from **{report["fund_ticker"]}** holdings dated **{report["holdings_as_of"]}**.',
        f'The filing was public before entry. [SEC holdings filing]({report["filing_url"]})',
        "HalalifyAI reports its own Shariah screening results separately.",
        "",
        "## Holdings",
        "",
        "| Ticker | Starting weight | Ending weight | Period return |",
        "| --- | ---: | ---: | ---: |",
        *[
            f'| {row["ticker"]} | {row["initial_weight_pct"]:.2f}% | {row["ending_weight_pct"]:.2f}% | {row["return_pct"]:+.2f}% |'
            for row in report["holdings"]
        ],
        "",
        "## Return and risk predictions",
        "",
        f'Phase 9 predictions as of **{report["prediction_as_of"]}** cover the next '
        f'{report["prediction_horizon_trading_sessions"]} trading sessions.',
        "The demo shows the most likely class for each forecast. Allocation follows the equal-weight rule.",
        "These forecasts are for research. The return class describes expected performance relative to peers.",
        "",
        "| Ticker | Return prediction | Risk prediction |",
        "| --- | --- | --- |",
        *[
            f'| {row["ticker"]} | {row["return_class"]} | {row["risk_class"]} |'
            for row in report["stock_predictions"]
        ],
        "",
        "See [results.json](results.json) for daily closing values, class probabilities and input hashes.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="Path to the registered audited prices")
    parser.add_argument("--fund", choices=("hlal", "hlal-unfiltered", "spus"), default="hlal",
                        help="Use HLAL with screening exclusions, the full HLAL list, or SPUS")
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    options = parser.parse_args()
    run(Path.cwd(), options.prices, options.out, options.fund)
