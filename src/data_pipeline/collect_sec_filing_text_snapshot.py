"""Collect immutable SEC filing HTML for the SEC-text sentiment pilot.

This reads accession numbers from an existing checked SEC snapshot. It never
uses a current Company Facts value as historical text evidence.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
from typing import Any
from urllib.error import HTTPError, URLError

from src.data_pipeline.collect_sec_point_in_time_snapshot import fetch_bytes, require_user_agent
from src.data_pipeline.validate_sec_filing_text_snapshot import is_sec_html_or_inline_xbrl


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "sec_filing_text_sentiment_pilot_v1.json"
RAW_ROOT = ROOT / "data" / "raw" / "sec_filing_text"


def fetch_filing(url: str, user_agent: str, delay_seconds: float) -> bytes:
    for delay in (5, 15, None):
        try:
            return fetch_bytes(url, user_agent, delay_seconds)
        except (OSError, RuntimeError) as exc:
            cause = exc.__cause__ or exc
            retryable = (cause.code == 429 or 500 <= cause.code <= 599) if isinstance(cause, HTTPError) else isinstance(cause, (URLError, OSError))
            if delay is None or not retryable:
                raise
            print(f"Temporary SEC connection failure. Retrying in {delay} seconds: {url}", flush=True)
            time.sleep(delay)
    raise RuntimeError("SEC request ended without a response")


def load_config(path: Path = CONFIG) -> dict[str, Any]:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    tickers = config.get("tickers") or ([config["ticker"]] if config.get("ticker") else [])
    forms = set(config.get("forms", []))
    if not tickers or len(tickers) != len(set(tickers)) or forms not in ({"10-Q", "10-K"}, {"8-K", "8-K/A"}):
        raise ValueError("Use unique tickers with either periodic forms (10-Q/10-K) or event forms (8-K/8-K/A)")
    if forms == {"8-K", "8-K/A"} and set(config.get("items", [])) != {"1.05", "5.02"}:
        raise ValueError("Event collection requires SEC Items 1.05 and 5.02")
    workers = config.get("download_workers", 1)
    if workers not in (1, 2, 3) or (workers > 1 and float(config["request_delay_seconds"]) < 0.4):
        raise ValueError("Parallel SEC downloads require at most three workers and a delay of at least 0.4 seconds")
    config["tickers"] = [str(ticker).upper() for ticker in tickers]
    return config


def select_filings(submissions: dict[str, Any], config: dict[str, Any]) -> list[dict[str, str]]:
    columns = submissions["filings"]["recent"] if "filings" in submissions else submissions
    fields = ["form", "filingDate", "accessionNumber", "primaryDocument"]
    event_items = set(config.get("items", []))
    if event_items:
        fields.extend(["items", "acceptanceDateTime"])
    if any(not isinstance(columns.get(field), list) for field in fields):
        raise ValueError("SEC submissions index is missing filing columns")
    if len({len(columns[field]) for field in fields}) != 1:
        raise ValueError("SEC submissions index has mismatched filing column lengths")
    selected = []
    for index, form in enumerate(columns["form"]):
        filing_date = str(columns["filingDate"][index])
        if form not in config["forms"] or not (config["filing_start"] <= filing_date <= config["filing_end"]):
            continue
        event = {}
        if event_items:
            matched = sorted(event_items.intersection(str(columns["items"][index]).replace(" ", "").split(",")))
            if not matched:
                continue
            accepted_at = datetime.fromisoformat(columns["acceptanceDateTime"][index].replace("Z", "+00:00"))
            if accepted_at.tzinfo is None:
                raise ValueError("SEC acceptance timestamp must include its UTC offset")
            event = {"items": ",".join(matched), "accepted_at_utc": accepted_at.astimezone(timezone.utc).isoformat()}
        accession = str(columns["accessionNumber"][index])
        primary = str(columns["primaryDocument"][index])
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession) or not re.fullmatch(r"[\w.-]+\.html?", primary, re.I):
            raise ValueError("SEC filing has an unsafe or missing primary-document name")
        selected.append({"form": str(form), "filing_date": filing_date, "accession": accession,
                         "primary_document": primary, **event})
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
        if not by_accession and not config.get("items"):
            raise ValueError(f"{ticker}: no matching filings were found in the supplied SEC snapshot")
        plan.extend(sorted(by_accession.values(), key=lambda filing: (filing["filing_date"], filing["accession"])))
    return plan


def collect_snapshot(sec_snapshot_dir: Path, output_root: Path | None = None, config_path: Path = CONFIG,
                     user_agent: str | None = None, *, resume: str | None = None) -> Path:
    config = load_config(config_path)
    sec_snapshot_dir = Path(sec_snapshot_dir)
    user_agent = user_agent or require_user_agent()
    if resume is not None and not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", resume):
        raise ValueError("Resume timestamp must use YYYYMMDDTHHMMSSZ")
    stamp = resume or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root = Path(output_root or RAW_ROOT)
    final, staging = output_root / stamp, output_root / f".{stamp}.staging"
    if final.exists() or (resume is None and staging.exists()):
        raise FileExistsError(f"Output already exists: {final}")
    plan = build_filing_plan(sec_snapshot_dir, config)
    if not plan:
        raise ValueError("No matching filings were found in the SEC snapshot")
    if resume:
        if not staging.is_dir() or (staging / "metadata.json").exists():
            raise ValueError(f"Expected an unfinished staging snapshot without a final manifest: {staging}")
    else:
        staging.mkdir(parents=True)
    def save_filing(filing: dict[str, str]) -> dict:
        cik = int(filing["cik"])
        accession_digits = filing["accession"].replace("-", "")
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession_digits}/{filing['primary_document']}"
        filename_form = filing["form"].replace("/", "-")
        filename = f"{filing['ticker']}_{filing['filing_date']}_{filename_form}_{accession_digits}.html"
        path = staging / filename
        if path.is_file():
            content = path.read_bytes()
            if not is_sec_html_or_inline_xbrl(content) or not re.search(rb"</html\s*>", content[-8192:], re.I):
                raise ValueError(f"A staged file needs review before resuming: {path}")
        else:
            content = fetch_filing(url, user_agent, float(config["request_delay_seconds"]))
            partial = path.with_suffix(".html.part")
            partial.write_bytes(content)
            partial.rename(path)
        return {**filing, "file": filename, "url": url,
                "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}

    manifest = []
    with ThreadPoolExecutor(max_workers=config.get("download_workers", 1)) as executor:
        futures = [executor.submit(save_filing, filing) for filing in plan]
        try:
            for number, future in enumerate(futures, start=1):
                manifest.append(future.result())
                if len(plan) > 100 and (number % 100 == 0 or number == len(plan)):
                    print(f"Saved {number:,} of {len(plan):,} SEC filing pages", flush=True)
        finally:
            for future in futures:
                future.cancel()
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
    parser.add_argument("--resume", help="Timestamp of a staged run interrupted before finalization")
    args = parser.parse_args()
    output = collect_snapshot(args.sec_snapshot_dir, args.output_root, args.config, resume=args.resume)
    print(f"SEC filing-text snapshot complete: {output}")
    print("Next: validate this snapshot before extracting text.")


if __name__ == "__main__":
    main()
