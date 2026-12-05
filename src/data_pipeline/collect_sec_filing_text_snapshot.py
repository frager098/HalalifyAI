"""Collect immutable SEC filing HTML for the SEC-text sentiment pilot.

This reads accession numbers from an existing checked SEC snapshot. It never
uses a current Company Facts value as historical text evidence.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from src.data_pipeline.collect_sec_point_in_time_snapshot import fetch_bytes, require_user_agent


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "sec_filing_text_sentiment_pilot_v1.json"
RAW_ROOT = ROOT / "data" / "raw" / "sec_filing_text"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_config(path: Path = CONFIG) -> dict[str, Any]:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    tickers = config.get("tickers") or ([config["ticker"]] if config.get("ticker") else [])
    if not tickers or len(tickers) != len(set(tickers)) or set(config.get("forms", [])) != {"10-Q", "10-K"}:
        raise ValueError("Configuration must have unique tickers and 10-Q/10-K forms")
    config["tickers"] = [str(ticker).upper() for ticker in tickers]
    return config


def select_filings(submissions: dict[str, Any], config: dict[str, Any]) -> list[dict[str, str]]:
    columns = submissions["filings"]["recent"] if "filings" in submissions else submissions
    fields = ("form", "filingDate", "accessionNumber", "primaryDocument")
    if any(not isinstance(columns.get(field), list) for field in fields):
        raise ValueError("SEC submissions index is missing filing columns")
    if len({len(columns[field]) for field in fields}) != 1:
        raise ValueError("SEC submissions index has mismatched filing column lengths")
    selected = []
    for index, form in enumerate(columns["form"]):
        filing_date = str(columns["filingDate"][index])
        if form not in config["forms"] or not (config["filing_start"] <= filing_date <= config["filing_end"]):
            continue
        accession = str(columns["accessionNumber"][index])
        primary = str(columns["primaryDocument"][index])
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) or not re.fullmatch(r"[\w.-]+\.html?", primary, re.I):
            raise ValueError("SEC filing has an unsafe or missing primary-document name")
        selected.append({"form": str(form), "filing_date": filing_date, "accession": accession, "primary_document": primary})
    return sorted(selected, key=lambda row: row["filing_date"])


def build_filing_plan(sec_snapshot_dir: Path, config: dict[str, Any]) -> list[dict[str, str]]:
    """Read the saved SEC indexes and check all issuers before downloading HTML."""
    plan = []
    for ticker in config["tickers"]:
        index_path = sec_snapshot_dir / f"{ticker}_submissions.json"
        submissions = json.loads(index_path.read_text(encoding="utf-8-sig"))
        cik = str(submissions.get("cik", "")).zfill(10)
        if not re.fullmatch(r"[0-9]{10}", cik) or int(cik) == 0:
            raise ValueError(f"{ticker}: SEC submissions evidence has no valid CIK")

        indexes = [(index_path, submissions)]
        for history in submissions.get("filings", {}).get("files", []):
            if history["filingTo"] < config["filing_start"] or history["filingFrom"] > config["filing_end"]:
                continue
            history_name = history["name"]
            if not re.fullmatch(rf"CIK{cik}-submissions-[0-9]+\.json", history_name):
                raise ValueError(f"{ticker}: invalid SEC archive index name: {history_name}")
            history_path = sec_snapshot_dir / "submissions_history" / f"{ticker}_{history_name}"
            history_index = json.loads(history_path.read_text(encoding="utf-8-sig"))
            indexes.append((history_path, history_index))

        by_accession = {}
        for path, index in indexes:
            for filing in select_filings(index, config):
                accession = filing["accession"]
                previous = by_accession.get(accession)
                if previous is not None:
                    if any(previous[key] != value for key, value in filing.items()):
                        raise ValueError(f"{ticker}: conflicting SEC index entries for {accession}")
                    continue
                by_accession[accession] = {
                    **filing, "ticker": ticker, "cik": cik,
                    "source_index": path.relative_to(sec_snapshot_dir).as_posix(),
                }
        if not by_accession:
            raise ValueError(f"{ticker}: no matching filings were found in the supplied SEC snapshot")
        plan.extend(sorted(by_accession.values(), key=lambda filing: (filing["filing_date"], filing["accession"])))
    return plan


def collect_snapshot(sec_snapshot_dir: Path, output_root: Path | None = None, config_path: Path = CONFIG, user_agent: str | None = None) -> Path:
    config = load_config(config_path)
    sec_snapshot_dir = Path(sec_snapshot_dir)
    user_agent = user_agent or require_user_agent()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root = Path(output_root or RAW_ROOT)
    final, staging = output_root / stamp, output_root / f".{stamp}.staging"
    if final.exists() or staging.exists():
        raise FileExistsError(f"Output already exists: {final}")
    plan = build_filing_plan(sec_snapshot_dir, config)
    staging.mkdir(parents=True)
    manifest = []
    for filing in plan:
        cik = int(filing["cik"])
        accession_digits = filing["accession"].replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession_digits}/{filing['primary_document']}"
        content = fetch_bytes(url, user_agent, float(config["request_delay_seconds"]))
        filename = f"{filing['ticker']}_{filing['filing_date']}_{filing['form']}_{accession_digits}.html"
        path = staging / filename
        path.write_bytes(content)
        manifest.append({**filing, "file": filename, "url": url, "sha256": sha256(path), "bytes": path.stat().st_size})
    metadata = {
        "schema_version": 1, "status": "complete", "provider": "SEC EDGAR",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "source_sec_snapshot": sec_snapshot_dir.name,
        "tickers": config["tickers"], "filings": manifest, "config": config,
    }
    (staging / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    staging.rename(final)
    return final


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sec_snapshot_dir", type=Path)
    parser.add_argument("--output-root", type=Path, default=RAW_ROOT)
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args()
    output = collect_snapshot(args.sec_snapshot_dir, args.output_root, args.config)
    print(f"SEC filing-text snapshot complete: {output}")
    print("Next: validate this snapshot before extracting text.")


if __name__ == "__main__":
    main()
