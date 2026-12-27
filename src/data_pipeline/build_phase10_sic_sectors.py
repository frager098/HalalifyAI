"""Build the Phase 10 historical sector panel from SEC quarterly SUB archives."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

import exchange_calendars as xc

from src.data_pipeline.download_phase8_market_data import sha256, write_json


METHOD = "sec_sic_divisions_v1"
QUARTERS = tuple(f"{year}q{quarter}" for year in (2024, 2025) for quarter in range(1, 5))
ARCHIVES = Path("data/raw/phase10_sec_sic")
SNAPSHOT = Path("data/raw/sec_snapshots/20261009T110657727507Z/company_tickers.json")
MARKET = Path("data/raw/alpaca/alpaca_sip_20261009T110617242394Z/metadata.json")
FORMS = {"10-K", "10-K/A", "10-Q", "10-Q/A"}
# XOM kept its ticker after the July 2026 redomiciliation.
# https://www.sec.gov/Archives/edgar/data/2115436/000119312526291990/d71068d8k12b.htm
PREDECESSOR_CIK = {"XOM": ("2026-07-01", 34088)}
DIVISIONS = (
    ("A", "Agriculture, Forestry, and Fishing", (1, 2, 7, 8, 9)),
    ("B", "Mining", (10, 12, 13, 14)),
    ("C", "Construction", range(15, 18)),
    ("D", "Manufacturing", range(20, 40)),
    ("E", "Transportation, Communications, Electric, Gas, and Sanitary Services", range(40, 50)),
    ("F", "Wholesale Trade", (50, 51)),
    ("G", "Retail Trade", range(52, 60)),
    ("H", "Finance, Insurance, and Real Estate", (60, 61, 62, 63, 64, 65, 67)),
    ("I", "Services", (70, 72, 73, 75, 76, 78, 79, 80, 81, 82, 83, 84, 86, 87, 88, 89)),
    ("J", "Public Administration", (91, 92, 93, 94, 95, 96, 97)),
)
BY_MAJOR_GROUP = {
    major: (division, label)
    for division, label, groups in DIVISIONS
    for major in groups
}


def filing_rows(paths, universe_ciks):
    records = {}
    for path in paths:
        with ZipFile(path) as archive, TextIOWrapper(
            archive.open("sub.txt"), encoding="utf-8-sig"
        ) as sub:
            reader = csv.DictReader(sub, delimiter="\t")
            fields = {"adsh", "cik", "sic", "filed", "accepted", "form"}
            if not fields.issubset(reader.fieldnames or []):
                raise ValueError(f"Missing SUB fields in {path}")
            for row in reader:
                if not row["cik"].isdigit() or row["form"] not in FORMS:
                    continue
                cik = int(row["cik"])
                if cik not in universe_ciks:
                    continue
                item = {key: row[key] for key in sorted(fields)}
                item["filing_date"] = datetime.strptime(row["filed"], "%Y%m%d").date().isoformat()
                accession = row["adsh"]
                if not accession:
                    raise ValueError(f"Missing accession for CIK {cik} in {path}")
                previous = records.setdefault(accession, {**item, "archive": path.name})
                if any(previous[key] != value for key, value in item.items()):
                    raise ValueError(f"Conflicting SUB records for {accession}")
    by_cik = defaultdict(list)
    for item in records.values():
        by_cik[int(item["cik"])].append(item)
    for items in by_cik.values():
        items.sort(key=lambda row: (row["filing_date"], row["accepted"], row["adsh"]))
    return by_cik


def classify(ticker, cik, decision_date, filings):
    # Use strictly earlier filing dates so this panel needs no assumption
    # about intraday publication or the cutoff on an early market close.
    eligible = [row for row in filings if row["filing_date"] < decision_date]
    source = eligible[-1] if eligible else {}
    sic = source.get("sic", "")
    valid_code = sic.isascii() and sic.isdigit() and len(sic) <= 4 and int(sic) > 0
    code = sic.zfill(4) if valid_code else ""
    sector_id, sector = BY_MAJOR_GROUP.get(int(code[:2]), ("", "")) if code else ("", "")
    reason = ""
    if not source:
        reason = "no_prior_filing"
    elif not sector_id:
        reason = "missing_or_unmapped_sic"
    return {
        "decision_date": decision_date,
        "ticker": ticker,
        "cik": cik,
        "sic": code,
        "sector_id": sector_id,
        "sector": sector,
        "exclusion_reason": reason,
        "filing_date": source.get("filing_date", ""),
        "accession": source.get("adsh", ""),
        "form": source.get("form", ""),
        "source_archive": source.get("archive", ""),
        "method": METHOD,
    }


def issuer_at(ticker, snapshot_cik, decision_date):
    predecessor = PREDECESSOR_CIK.get(ticker)
    if predecessor and decision_date < predecessor[0]:
        return predecessor[1]
    return snapshot_cik


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, default=ARCHIVES)
    args = parser.parse_args()
    paths = [args.archive_dir / f"{quarter}.zip" for quarter in QUARTERS]
    missing = [str(path) for path in [*paths, SNAPSHOT, MARKET] if not path.is_file()]
    if missing:
        parser.error("Missing inputs:\n" + "\n".join(missing))

    market = json.loads(MARKET.read_text(encoding="utf-8"))
    roster = sorted(set(market["requested_symbols"]) - {"SPY"})
    mapping = {
        item["ticker"]: int(item["cik_str"])
        for item in json.loads(SNAPSHOT.read_text(encoding="utf-8")).values()
    }
    ciks = {ticker: mapping[ticker] for ticker in roster}
    if len(roster) != 50 or len(set(ciks.values())) != 50:
        raise ValueError("Expected the frozen 50-stock roster with distinct SEC CIKs")
    # Read the bounded session index directly. The last calendar day is a Sunday.
    calendar = xc.get_calendar("XNYS", start="2024-07-01", end="2025-11-30")
    sessions = calendar.sessions.strftime("%Y-%m-%d")
    decision_dates = list({session[:7]: session for session in sessions}.values())
    issuer_dates = [
        (date, ticker, issuer_at(ticker, cik, date))
        for date in decision_dates
        for ticker, cik in ciks.items()
    ]
    filings = filing_rows(paths, {cik for _, _, cik in issuer_dates})
    rows = [
        classify(ticker, cik, date, filings[cik])
        for date, ticker, cik in issuer_dates
    ]
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = Path("data/interim/phase10_sectors") / run
    output.mkdir(parents=True, exist_ok=False)
    panel = output / "sector_panel.csv"
    with panel.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    coverage = {date: Counter() for date in decision_dates}
    for row in rows:
        coverage[row["decision_date"]][row["sector_id"] or "unknown"] += 1
    write_json(output / "manifest.json", {
        "method": METHOD,
        "panel_sha256": sha256(panel),
        "inputs": {path.as_posix(): sha256(path) for path in [*paths, SNAPSHOT, MARKET]},
        "coverage_by_date_and_division": coverage,
    })
    classified = sum(bool(row["sector_id"]) for row in rows)
    print(f"Classified {classified}/{len(rows)} ticker-decision pairs across {len(decision_dates)} dates.")
    print(f"Sector evidence: {output}")


if __name__ == "__main__":
    main()
