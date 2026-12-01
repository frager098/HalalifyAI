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
    recent = submissions.get("filings", {}).get("recent", {})
    fields = ("form", "filingDate", "accessionNumber", "primaryDocument")
    if any(not isinstance(recent.get(field), list) for field in fields):
        raise ValueError("SEC submissions response has no usable recent-filings list")
    selected = []
    for index, form in enumerate(recent["form"]):
        filing_date = str(recent["filingDate"][index])
        if form not in config["forms"] or not (config["filing_start"] <= filing_date <= config["filing_end"]):
            continue
        accession = str(recent["accessionNumber"][index])
        primary = str(recent["primaryDocument"][index])
        if not accession or not primary or "/" in primary or "\\" in primary:
            raise ValueError("SEC filing has an unsafe or missing primary-document name")
        selected.append({"form": str(form), "filing_date": filing_date, "accession": accession, "primary_document": primary})
    return sorted(selected, key=lambda row: row["filing_date"])


def collect_snapshot(sec_snapshot_dir: Path, output_root: Path | None = None, config_path: Path = CONFIG, user_agent: str | None = None) -> Path:
    config = load_config(config_path)
    sec_snapshot_dir = Path(sec_snapshot_dir)
    user_agent = user_agent or require_user_agent()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root = Path(output_root or RAW_ROOT)
    final, staging = output_root / stamp, output_root / f".{stamp}.staging"
    if final.exists() or staging.exists():
        raise FileExistsError(f"Output already exists: {final}")
    staging.mkdir(parents=True)
    manifest = []
    for ticker in config["tickers"]:
        submissions_path = sec_snapshot_dir / f"{ticker}_submissions.json"
        if not submissions_path.is_file():
            raise FileNotFoundError(f"Expected SEC submissions evidence: {submissions_path}")
        submissions = json.loads(submissions_path.read_text(encoding="utf-8-sig"))
        cik = str(submissions.get("cik", "")).zfill(10)
        if not cik.isdigit():
            raise ValueError(f"{ticker}: SEC submissions evidence has no valid CIK")
        filings = select_filings(submissions, config)
        if not filings:
            raise ValueError(f"{ticker}: no matching filings were found in the supplied SEC snapshot")
        for filing in filings:
            accession_digits = filing["accession"].replace("-", "")
            url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_digits}/{filing['primary_document']}"
            content = fetch_bytes(url, user_agent, float(config["request_delay_seconds"]))
            filename = f"{ticker}_{filing['filing_date']}_{filing['form']}_{accession_digits}.html"
            path = staging / filename
            path.write_bytes(content)
            manifest.append({**filing, "ticker": ticker, "cik": cik, "file": filename, "url": url, "sha256": sha256(path), "bytes": path.stat().st_size})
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
    args = parser.parse_args()
    output = collect_snapshot(args.sec_snapshot_dir, args.output_root)
    print(f"SEC filing-text snapshot complete: {output}")
    print("Next: validate this snapshot before extracting text.")


if __name__ == "__main__":
    main()
