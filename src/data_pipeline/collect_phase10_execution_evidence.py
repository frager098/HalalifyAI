"""Collect raw SIP bars and corporate actions for student review."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from dotenv import load_dotenv
import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests

from src.data_pipeline.download_phase8_market_data import (
    ENDPOINT as BARS_URL,
    _request_pages,
    sha256,
    write_json,
)


START = "2024-07-31"
END = "2025-12-31"
SOLSTICE_START = "2025-10-30"
ACTIONS_URL = "https://data.alpaca.markets/v1/corporate-actions"
SOURCE = Path("data/raw/alpaca/alpaca_sip_20261009T110617242394Z/metadata.json")
REFERENCE = Path(
    "data/processed/cleaned_market_data/selected_market_data_2026-10-22T060940Z/prices_clean.csv"
)
ACTION_SYMBOL_FIELDS = (
    "symbol", "old_symbol", "new_symbol", "source_symbol",
    "acquirer_symbol", "acquiree_symbol", "alternate_symbol",
)


def collect_actions(client, headers, params, output):
    pages = []
    events = {}
    seen_tokens = set()
    request_params = dict(params)
    while True:
        response = client.get(ACTIONS_URL, headers=headers, params=request_params, timeout=90)
        response.raise_for_status()
        payload = response.json()
        groups = payload.get("corporate_actions")
        if not isinstance(groups, dict):
            raise ValueError("Corporate-action response lacks the corporate_actions object")
        path = output / f"actions_{len(pages) + 1:04d}.json"
        path.write_bytes(response.content)
        pages.append({"file": path.name, "sha256": sha256(path)})
        for kind, items in groups.items():
            if not isinstance(items, list):
                raise ValueError(f"Expected a list for action type {kind}")
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError(f"Invalid action record in {path.name}")
                event = {"action_group": kind, **item}
                # Keep conflicting versions visible. Collapse exact repeats only.
                key = json.dumps(event, sort_keys=True)
                events.setdefault(key, {**event, "source_page": path.name})
        token = payload.get("next_page_token")
        if not token:
            break
        if not isinstance(token, str) or token in seen_tokens:
            raise ValueError("Corporate-action pagination returned an invalid or repeated token")
        seen_tokens.add(token)
        request_params["page_token"] = token
    return pages, list(events.values())


def compare_prices(bars, reference, symbols, sessions):
    """Keep missing prices visible and display adjustment-factor transitions."""
    expected = pd.MultiIndex.from_product(
        [sorted(symbols), sessions], names=["ticker", "session_date"]
    )
    raw = pd.DataFrame(bars, columns=["ticker", "t", "o", "c"])
    raw["session_date"] = (
        pd.to_datetime(raw.pop("t"), utc=True)
        .dt.tz_convert("America/New_York")
        .dt.strftime("%Y-%m-%d")
    )
    raw = raw.rename(columns={"o": "raw_open", "c": "raw_close"})
    raw = raw.set_index(expected.names)
    if not raw.index.is_unique:
        raise ValueError("Raw SIP response contains duplicate ticker/session rows")
    if not raw.index.difference(expected).empty:
        raise ValueError("Raw SIP response includes unexpected tickers or sessions")
    retained = (
        reference.rename(columns={"open": "split_open", "close": "split_close"})
        .set_index(expected.names)
    )
    if not retained.index.is_unique:
        raise ValueError("Retained prices contain duplicate ticker/session rows")
    comparison = raw.reindex(expected).join(retained)
    prices = ["raw_open", "raw_close", "split_open", "split_close", "adjusted_close"]
    comparison[prices] = comparison[prices].apply(pd.to_numeric, errors="coerce")
    comparison["prices_present"] = (
        np.isfinite(comparison[prices]) & comparison[prices].gt(0)
    ).all(axis=1)
    valid = comparison["prices_present"]
    for factor, numerator, denominator in (
        ("split_open_factor", "split_open", "raw_open"),
        ("split_close_factor", "split_close", "raw_close"),
        ("all_to_split_close_factor", "adjusted_close", "split_close"),
    ):
        comparison[factor] = comparison[numerator].where(valid) / comparison[denominator].where(valid)
    for factor in ("split_close_factor", "all_to_split_close_factor"):
        values = comparison[factor]
        comparison[f"{factor}_change"] = values / values.groupby(level="ticker").shift()
    return comparison.reset_index()


def alpaca_headers():
    load_dotenv()
    key = os.getenv("ALPACA_API_KEY")
    secret = os.getenv("ALPACA_SECRET_KEY")
    if not key or not secret:
        raise ValueError("Set ALPACA_API_KEY and ALPACA_SECRET_KEY in the local .env")
    return {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}


def collect_solstice():
    headers = alpaca_headers()
    now = datetime.now(timezone.utc)
    version = now.strftime("%Y%m%dT%H%M%S%fZ")
    output = Path("data/raw/phase10_execution") / f"solstice_{version}"
    output.mkdir(parents=True, exist_ok=False)
    config = {
        "symbols": ["SOLS"],
        "collection_period": {"start": SOLSTICE_START, "end": END},
        "feed": "sip",
        "timeframe": "1Day",
        "currency": "USD",
        "asof": END,
    }
    actions = {
        "symbols": "SOLS", "start": SOLSTICE_START, "end": now.date().isoformat(),
        "limit": 1000, "data_quality": "all",
    }
    with requests.Session() as client:
        pages, bars = _request_pages(
            session=client, headers=headers, config=config, adjustment="raw", output=output
        )
        action_pages, events = collect_actions(client, headers, actions, output)
    expected = xc.get_calendar("XNYS", start=SOLSTICE_START, end=END).sessions
    sessions = pd.to_datetime([bar["t"] for bar in bars], utc=True).tz_convert(
        "America/New_York"
    ).strftime("%Y-%m-%d")
    prices = pd.DataFrame(bars, columns=["o", "c"]).apply(pd.to_numeric, errors="coerce")
    complete = (
        sessions.is_unique
        and set(sessions) == set(expected.strftime("%Y-%m-%d"))
        and all(bar["ticker"] == "SOLS" for bar in bars)
        and bool((np.isfinite(prices) & prices.gt(0)).all().all())
    )
    write_json(output / "manifest.json", {
        "collected_at_utc": now.isoformat(),
        "bars_request": {"url": BARS_URL, "adjustment": "raw", **config},
        "actions_request": {"url": ACTIONS_URL, **actions},
        "bars_pages": pages,
        "actions_pages": action_pages,
        "expected_sessions": len(expected),
        "observed_bars": len(bars),
        "action_records": len(events),
        "price_coverage_passed": complete,
    })
    print(f"Solstice evidence: {output}")
    if not complete:
        raise ValueError("SOLS raw bars are missing, duplicated, or invalid. See the manifest.")
    print(f"SOLS: {len(bars)}/{len(expected)} sessions with valid raw opens and closes")


def collect():
    metadata = json.loads(SOURCE.read_text(encoding="utf-8"))
    retained_request = next(
        record["parameters"] for record in metadata["source_requests"]
        if record["parameters"]["adjustment"] == "split"
    )
    symbols = [symbol for symbol in retained_request["symbols"].split(",") if symbol != "SPY"]
    if len(symbols) != 50 or len(set(symbols)) != 50:
        raise ValueError("Expected the frozen 50-stock research universe")
    reference = pd.read_csv(
        REFERENCE, usecols=["ticker", "session_date", "open", "close", "adjusted_close"]
    )
    # The calendar is already bounded. Read its session index directly to
    # avoid the date parser's bounds check on pandas 3.
    calendar = xc.get_calendar("XNYS", start=START, end=END)
    sessions = calendar.sessions.strftime("%Y-%m-%d")

    headers = alpaca_headers()
    now = datetime.now(timezone.utc)
    version = now.strftime("%Y%m%dT%H%M%S%fZ")
    raw_output = Path("data/raw/phase10_execution") / version
    report_output = Path("reports/generated/phase10_execution") / version
    raw_output.mkdir(parents=True, exist_ok=False)

    bars_config = {
        "symbols": symbols,
        "collection_period": {"start": START, "end": END},
        "feed": "sip",
        "timeframe": "1Day",
        "currency": "USD",
        "asof": retained_request["asof"],
    }
    action_params = {
        "symbols": ",".join(symbols),
        # The action API filters by processing date, so collect surrounding
        # records and retain the actual ex/effective/payment dates for review.
        "start": "2024-01-01",
        "end": now.date().isoformat(),
        "limit": 1000,
        "data_quality": "all",
    }
    with requests.Session() as client:
        bar_pages, bars = _request_pages(
            session=client, headers=headers, config=bars_config, adjustment="raw", output=raw_output
        )
        action_pages, events = collect_actions(client, headers, action_params, raw_output)

    comparison = compare_prices(bars, reference, symbols, sessions)
    report_output.mkdir(parents=True, exist_ok=False)
    comparison.to_csv(report_output / "price_basis_comparison.csv", index=False)
    event_rows = []
    for event in events:
        matches = sorted({event.get(field) for field in ACTION_SYMBOL_FIELDS} & set(symbols))
        event_rows.append({
            "affected_universe_symbols": ",".join(matches),
            **event,
        })
    event_table = pd.DataFrame(event_rows) if event_rows else pd.DataFrame(
        columns=["affected_universe_symbols", "action_group", "source_page"]
    )
    event_table.to_csv(report_output / "corporate_actions_for_review.csv", index=False)
    write_json(raw_output / "manifest.json", {
        "collected_at_utc": now.isoformat(),
        "bars_request": {"url": BARS_URL, "adjustment": "raw", **bars_config},
        "actions_request": {"url": ACTIONS_URL, **action_params},
        "reference_inputs": {str(path): sha256(path) for path in (SOURCE, REFERENCE)},
        "bars_pages": bar_pages,
        "actions_pages": action_pages,
    })
    complete = int(comparison["prices_present"].sum())
    write_json(report_output / "coverage.json", {
        "raw_snapshot": raw_output.as_posix(),
        "complete_price_rows": complete,
        "expected_price_rows": len(comparison),
        "corporate_action_records": len(event_rows),
        "backtest_ready": False,
        "remaining_review": ["event accounting", "security identity", "historical sectors"],
    })
    print(f"Price rows with all price fields: {complete}/{len(comparison)}")
    print(f"Corporate-action records for review: {len(event_rows)}")
    print(f"Evidence snapshot: {raw_output}")
    print(f"Review files: {report_output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solstice", action="store_true", help="Collect SOLS spin-off evidence only")
    if parser.parse_args().solstice:
        collect_solstice()
    else:
        collect()


if __name__ == "__main__":
    main()
