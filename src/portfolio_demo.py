"""Run a fixed-window, equal-weight portfolio demo from the SPUS stock list."""

import argparse
from datetime import date, datetime
import json
from pathlib import Path

import exchange_calendars as xc
import pandas as pd

from .data.price_audit import require_audited_prices
from .data.reconciliation import save_json, sha256

STARTING_VALUE = 10_000
BENCHMARK = "SPY"
DEMO_CONFIG = Path("configs/portfolio_demo_spus_20250831.json")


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


def run(repo, prices_path, out):
    list_path = repo / DEMO_CONFIG
    holdings = json.loads(list_path.read_text(encoding="utf-8"))
    pipeline = json.loads((repo / "configs/data_pipeline.json").read_text(encoding="utf-8"))
    universe = json.loads((repo / "configs/screening_universe.json").read_text(encoding="utf-8"))
    tickers = holdings["company_tickers"]
    if len(tickers) != 29 or not set(tickers) <= set(universe["company_tickers"]):
        raise ValueError("Expected the 29 registered SPUS demo stocks in the FYP universe")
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

    allocated = STARTING_VALUE / len(tickers)
    last = stocks.iloc[-1]
    report = {
        "strategy": "equal_weight_at_entry_buy_and_hold",
        "eligibility_source": holdings["screening_basis"],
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
        "daily_values": [
            {
                "date": session.date().isoformat(),
                "portfolio_usd": round(float(portfolio.loc[session]), 2),
                "spy_usd": round(float(benchmark.loc[session]), 2),
            }
            for session in sessions
        ],
    }

    out.mkdir(parents=True, exist_ok=False)
    save_json(out / "results.json", report)
    (out / "results.md").write_text(render_report(report), encoding="utf-8")
    print(f"Saved {len(tickers)} holdings and {len(sessions)} closing valuations to {out}")


def render_report(report):
    portfolio = report["portfolio_performance"]
    benchmark = report["benchmark_performance"]
    lines = [
        "# SPUS portfolio demo",
        "",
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
        "and drift with their returns. This is a single historical window using the",
        "29-stock SPUS demo list and an equal-weight rule. The ML predictions were outside this run.",
        "SPY serves only as a broad-market comparison.",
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
        "See [results.json](results.json) for all daily closing values and input hashes.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="Path to the registered audited prices")
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    options = parser.parse_args()
    run(Path.cwd(), options.prices, options.out)
