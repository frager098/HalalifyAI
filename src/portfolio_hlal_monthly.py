"""Run the FYP monthly equal-weight HLAL backtest against SPY."""

import argparse
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import exchange_calendars as xc
from lxml import html
import pandas as pd

from .data.reconciliation import save_json, sha256
from .portfolio_demo import class_probabilities
from .portfolio_monthly import latest_snapshot, monthly_schedule, simulate_monthly
from .screening.export_review_inputs import NS, WAHED
from .screening.historical_financial import replay

REPORTS = Path("reports/portfolio_hlal_monthly")
DEFAULT_INPUTS = REPORTS / "inputs.json"
DEFAULT_OUT = Path("reports/generated/fyp_portfolio")
UNIVERSE = Path("configs/screening_universe.json")
PRICE_CONFIG = Path("configs/data_pipeline.json")
SCREEN_CONFIG = Path("configs/yasaar_research.json")
SCREEN_MAPPINGS = Path("configs/screening_recovery_mappings.json")
PERIODS = ("2024-05-31", "2024-08-31", "2024-11-30", "2025-02-28", "2025-05-31", "2025-08-31")
BEGIN, END = "2024-08-01", "2025-12-31"


def read_snapshot(path, universe):
    accession = path.name[:20]
    xml = path.with_name(f"{accession}-primary_doc.xml")
    index = html.fromstring(path.read_bytes())
    fields = {node.text_content().strip(): node.getnext().text_content().strip()
              for node in index.xpath("//div[@class='infoHead']") if node.getnext() is not None}
    root = ElementTree.parse(xml)
    period = root.findtext(".//n:repPdDate", namespaces=NS)
    if (root.findtext(".//n:seriesId", namespaces=NS) != WAHED["series_id"]
            or fields["Period of Report"] != period):
        raise ValueError(f"Filing identity or reporting period differs for {accession}")
    accepted = datetime.fromisoformat(fields["Accepted"]).replace(tzinfo=ZoneInfo("America/New_York"))
    if accepted.date() <= date.fromisoformat(period):
        raise ValueError(f"Unexpected publication date for {accession}")
    held = []
    for row in root.findall(".//n:invstOrSec", NS):
        ticker = row.find("n:identifiers/n:ticker", NS)
        if (ticker is not None and row.findtext("n:assetCat", namespaces=NS) == "EC"
                and row.findtext("n:payoffProfile", namespaces=NS) == "Long"
                and Decimal(row.findtext("n:valUSD", namespaces=NS)) > 0):
            held.append(ticker.attrib["value"])
    if len(held) != len(set(held)):
        raise ValueError(f"Duplicate positions in {accession}")
    base = f"https://www.sec.gov/Archives/edgar/data/1683471/{accession.replace('-', '')}/"
    return {
        "holdings_as_of": period, "accepted_at_et": accepted.isoformat(),
        "accession": accession, "filing_url": f"{base}{accession}-index.htm",
        "xml_sha256": sha256(xml), "index_sha256": sha256(path),
        "stock_tickers": [ticker for ticker in universe if ticker in held],
    }


def prepare(repo, archive, filings, universe):
    inputs = {"begin": BEGIN, "end": END}
    calendar, _, boundaries = monthly_schedule(inputs)
    signal_dates = [calendar.previous_session(day).date().isoformat() for day in boundaries]
    snapshots = sorted((read_snapshot(path, universe) for path in filings.glob("*-index.htm")),
                       key=lambda row: row["holdings_as_of"])
    snapshots = [row for row in snapshots if row["holdings_as_of"] in PERIODS]
    if tuple(row["holdings_as_of"] for row in snapshots) != PERIODS:
        raise ValueError("Expected the six registered public quarterly HLAL filings")
    config = json.loads((repo / SCREEN_CONFIG).read_bytes())
    mappings = json.loads((repo / SCREEN_MAPPINGS).read_bytes())
    hashes = {
        "archive": sha256(archive), "screen_config": sha256(repo / SCREEN_CONFIG),
        "screen_mappings": sha256(repo / SCREEN_MAPPINGS),
        "universe": sha256(repo / UNIVERSE),
        "prices": json.loads((repo / PRICE_CONFIG).read_bytes())["input_sha256"],
    }
    if (hashes["archive"] != config["expected_input_sha256"]["archive"]
            or hashes["screen_mappings"] != config["supplemental_source_hashes"]["mappings"]):
        raise ValueError("Historical SEC archive or reviewed mappings changed")
    print("Replaying SEC screening by monthly signal date", flush=True)
    filing_calendar = xc.get_calendar("XNYS", start="2015-01-01", end=END).sessions
    reports, decisions = replay(archive, signal_dates, filing_calendar, universe, config, mappings)
    return {
        **inputs, "snapshots": snapshots, "financial_reports": reports,
        "screening_by_signal": decisions, "input_sha256": hashes,
        "screening_method": "Retrospective initial financial failure checks, limited to original filings available at signal",
    }


def backtest(prices, source, universe):
    calendar, sessions, boundaries = monthly_schedule(source)
    allocations = []
    universe_set = set(universe)
    for day, screen in zip(boundaries, source["screening_by_signal"], strict=True):
        signal = calendar.previous_session(day)
        signal_text = signal.date().isoformat()
        if screen["signal_date"] != signal_text or set(screen["stocks"]) != universe_set:
            raise ValueError(f"Wrong date or screening universe for {day.date()}")
        snapshot = latest_snapshot(source["snapshots"], signal)
        tickers = snapshot["stock_tickers"]
        if (snapshot["holdings_as_of"] >= snapshot["accepted_at_et"][:10]
                or len(tickers) != len(set(tickers)) or not set(tickers) <= universe_set):
            raise ValueError(f"Invalid fund holdings for {day.date()}")
        included, excluded = [], []
        for ticker in tickers:
            row = screen["stocks"][ticker]
            status = row["status"]
            if accession := row.get("accession"):
                evidence = source["financial_reports"][accession]
                if (evidence["ticker"] != ticker or evidence["available_from_session"] > signal_text
                        or evidence["report_date"] > signal_text):
                    raise ValueError(f"Later or mismatched screening evidence for {ticker} on {signal_text}")
            elif status == "fails_initial_filters":
                raise ValueError(f"Unsupported screening failure for {ticker} on {signal_text}")
            if status == "fails_initial_filters":
                if not evidence["failed_checks"]:
                    raise ValueError(f"Unsupported screening failure for {ticker} on {signal_text}")
                excluded.append(ticker)
            elif status == "needs_review":
                included.append(ticker)
            else:
                raise ValueError(f"Unexpected screening status for {ticker}")
        if not included:
            raise ValueError(f"No eligible fund holdings left on {day.date()}")
        weights = pd.Series(1 / len(included), index=included)
        allocations.append(({"equal_weight": weights}, {
            "rebalance_date": day.date().isoformat(), "signal_date": signal_text,
            "holdings_as_of": snapshot["holdings_as_of"], "sec_accession": snapshot["accession"],
            "holdings_public_at_et": snapshot["accepted_at_et"], "stock_count": len(included),
            "included_tickers": included, "excluded_failed_tickers": excluded,
            "equal_weight_pct": round(100 / len(included), 6),
        }))
    return simulate_monthly(prices, sessions, boundaries, allocations)


def render_forecasts(result, forecast_report):
    """Present the saved forecasts for exactly the tickers in each allocation."""
    rebalance_rows = result["rebalances"]
    expected = {(row["rebalance_date"], row["signal_date"], ticker)
                for row in rebalance_rows for ticker in row["included_tickers"]}
    rows = forecast_report["forecasts"]
    by_stock = {(row["rebalance_date"], row["signal_date"], row["ticker"]): row for row in rows}
    if len(by_stock) != len(rows) or set(by_stock) != expected:
        raise ValueError("Forecast dates and tickers must match the portfolio rebalances")
    horizon = forecast_report["horizon_trading_sessions"]
    lines = [
        "# Monthly return and risk forecasts",
        "",
        f"The saved forecasts cover the next {horizon} trading sessions.",
        "The portfolio uses equal weights at each rebalance.",
        "",
    ]
    for rebalance in reversed(rebalance_rows):
        rebalance_date, signal_date = rebalance["rebalance_date"], rebalance["signal_date"]
        lines.extend([
            f"## {rebalance_date} rebalance",
            "",
            f"Forecasts as of the {signal_date} close.",
            "",
            "| Stock | Return forecast | Risk forecast |",
            "| --- | --- | --- |",
        ])
        for ticker in rebalance["included_tickers"]:
            row = by_stock[rebalance_date, signal_date, ticker]
            for task in ("return", "risk"):
                probabilities = class_probabilities(row, task)
                if row[f"{task}_class"] != max(probabilities, key=probabilities.get):
                    raise ValueError(f"Forecast class and probabilities disagree for {ticker} on {signal_date}")
            lines.append(f'| {ticker} | {row["return_class"]} | {row["risk_class"]} |')
        lines.append("")
    return "\n".join(lines)


def run(repo, prices_path, inputs_path, out, archive=None, filings=None, forecasts_path=None):
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")
    universe = json.loads((repo / UNIVERSE).read_bytes())["company_tickers"]
    pipeline = json.loads((repo / PRICE_CONFIG).read_bytes())
    input_source = prepare(repo, archive, filings, universe) if archive else json.loads(inputs_path.read_bytes())
    hashes = input_source["input_sha256"]
    price_path = prices_path or repo / pipeline["input_path"]
    if (sha256(price_path) != hashes["prices"] or hashes["prices"] != pipeline["input_sha256"]
            or sha256(repo / UNIVERSE) != hashes["universe"]):
        raise ValueError("Expected the registered audited prices and research universe")
    result = backtest(pd.read_csv(price_path), input_source, universe)
    result["price_input_sha256"] = hashes["prices"]
    result["screening_method"] = input_source["screening_method"]
    forecast_markdown = None
    if forecasts_path is not None:
        forecast_markdown = render_forecasts(result, json.loads(forecasts_path.read_bytes()))

    out.mkdir(parents=True, exist_ok=False)
    if archive:
        inputs_path = out / "inputs.json"
        save_json(inputs_path, input_source)
    result["backtest_inputs_sha256"] = sha256(inputs_path)
    save_json(out / "results.json", result)
    if forecast_markdown is not None:
        (out / "forecasts.md").write_text(forecast_markdown, encoding="utf-8", newline="\n")
    print(json.dumps(result["performance"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="Path to the registered audited prices")
    parser.add_argument("--inputs", type=Path, default=DEFAULT_INPUTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="New output directory")
    parser.add_argument("--forecasts", type=Path, help="Saved forecasts matching the rebalance dates and stocks")
    parser.add_argument("--archive", type=Path, help="Rebuild monthly screens from the retained SEC archive")
    parser.add_argument("--filings", type=Path, help="Folder with the original HLAL SEC index and XML files")
    args = parser.parse_args()
    if bool(args.archive) != bool(args.filings):
        parser.error("--archive and --filings must be supplied together")
    forecasts_path = args.forecasts
    if forecasts_path is None and not args.archive and args.inputs.resolve() == DEFAULT_INPUTS.resolve():
        forecasts_path = REPORTS / "forecasts.json"
    run(Path.cwd(), args.prices, args.inputs, args.out, args.archive, args.filings, forecasts_path)
