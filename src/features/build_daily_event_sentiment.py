"""Score SEC 8-K item text and GDELT headlines, then align to market sessions."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re

import pandas as pd

from src.data_pipeline.read_gdelt_article_list import read_archive
from src.data_pipeline.validate_sec_filing_text_snapshot import validate_snapshot
from src.features.extract_sec_filing_management_discussion import html_to_text
from src.features.score_finbert_news_sentiment import load_finbert, sha256
from src.features.score_sec_filing_text_sentiment import score_windows, tokenize_windows


ROOT = Path(__file__).resolve().parents[2]
ALIASES = ROOT / "configs/gdelt_company_aliases_v1.json"
SCORING = ROOT / "configs/sec_filing_text_finbert_scoring_v1.json"
ITEM_HEADING = re.compile(r"\bI\s*T\s*E\s*M\s+(\d\s*\.\s*\d\s*\d)\s*[.:–—-]*\s*", re.I)
END_OF_FORM = re.compile(r"\bS\s*I\s*G\s*N\s*A\s*T\s*U\s*R\s*E\s*S?\s+Pursuant to\b", re.I)
SOURCES = ("sec_8k", "gdelt")


def extract_8k_items(raw: bytes, items: set[str]) -> dict[str, str]:
    """Collect each target item's longest body, skipping table-of-contents entries."""
    text = html_to_text(raw)
    headings = list(ITEM_HEADING.finditer(text))
    sections = {}
    for index, heading in enumerate(headings):
        number = re.sub(r"\s+", "", heading.group(1))
        if number not in items:
            continue
        stop = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = END_OF_FORM.split(text[heading.end():stop], maxsplit=1)[0].strip()
        if len(body.split()) >= 20 and len(body) > len(sections.get(number, "")):
            sections[number] = body
    return sections


def read_sec(snapshot: Path) -> tuple[list[dict], list[dict]]:
    report = validate_snapshot(snapshot)
    if report["status"] != "passed":
        raise ValueError(f"SEC HTML validation failed: {report['problems'][:3]}")
    manifest = json.loads((snapshot / "metadata.json").read_text(encoding="utf-8"))
    records, exceptions = [], []
    for filing in manifest["filings"]:
        if filing["form"] not in {"8-K", "8-K/A"}:
            raise ValueError("Expected a SEC 8-K event snapshot")
        items = set(filing["items"].split(","))
        sections = extract_8k_items((snapshot / filing["file"]).read_bytes(), items)
        filing_date = date.fromisoformat(filing["filing_date"])
        row = {
            "ticker": filing["ticker"], "record_id": filing["accession"],
            "source_url": filing["url"], "source_date": filing_date.isoformat(),
            "eligible_from_date": (filing_date + timedelta(days=1)).isoformat(),
            "accepted_at_utc": filing["accepted_at_utc"], "form": filing["form"],
            "items": filing["items"],
        }
        if items - sections.keys():
            exceptions.append({**row, "missing_items": ",".join(sorted(items - sections.keys()))})
        if sections:
            records.append({**row, "text": "\n\n".join(sections.values())})
    return records, exceptions


def score_records(records: list[dict], config: dict, *, checkpoint: Path | None = None,
                  openvino_device: str | None = None) -> None:
    if not records:
        return
    model_id, revision = config["model_id"], config["model_revision"]
    torch, tokenizer, model = load_finbert(model_id, ROOT / "artifacts/huggingface", revision)
    windows = []
    text_spans = {}
    for row in records:
        text = row["text"]
        if text not in text_spans:
            first = len(windows)
            windows.extend(tokenize_windows(text, tokenizer, config["max_length"]))
            if len(windows) == first:
                raise ValueError(f"No FinBERT tokens for {row['record_id']}")
            text_spans[text] = (first, len(windows))
    # Group similar lengths for less padding, then restore each document's window order.
    order = sorted(range(len(windows)), key=lambda index: len(windows[index]))
    identity = hashlib.sha256(json.dumps(windows, separators=(",", ":")).encode()).hexdigest()
    scored = score_windows(
        [windows[index] for index in order], torch=torch, tokenizer=tokenizer, model=model,
        batch_size=config["batch_size"], max_length=config["max_length"],
        openvino_device=openvino_device, checkpoint_path=checkpoint,
        run_identity={"windows_sha256": identity, "config": config, "openvino_device": openvino_device},
    )
    probabilities = [None] * len(windows)
    for index, values in zip(order, scored, strict=True):
        probabilities[index] = values
    for row in records:
        start, end = text_spans[row["text"]]
        values = probabilities[start:end]
        row.update({key: sum(item[key] for item in values) / len(values) for key in values[0]})
        row["sentiment_score"] = row["positive"] - row["negative"]


def build_daily(market: pd.DataFrame, records: list[dict], batch_status_by_date: dict | None = None) -> pd.DataFrame:
    """Map each document once to the first calendar session on or after eligibility."""
    keys = ["ticker", "session_date"]
    result = market[keys].copy()
    if result[keys].isna().any().any() or result.duplicated(keys).any():
        raise ValueError("Market input must contain one row per ticker and date")
    result["session_date"] = pd.to_datetime(result["session_date"], format="%Y-%m-%d", errors="raise")
    result = result.sort_values(keys).reset_index(drop=True)
    # Using the common market calendar prevents a late-listing ticker from
    # inheriting old news on its first observed price date.
    sessions = pd.DatetimeIndex(result["session_date"].unique()).sort_values()

    def next_session(eligible: pd.Timestamp):
        if sessions[0] <= eligible <= sessions[-1]:
            return sessions[sessions.searchsorted(eligible)]
        return None

    mapped = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    eligibility = {}
    for row in records:
        if row.get("news_exclusion_reason"):
            continue
        eligible = row["eligible_from_date"]
        if eligible not in eligibility:
            eligibility[eligible] = next_session(pd.Timestamp(eligible))
        session = eligibility[eligible]
        if session is not None:
            totals = mapped[row["source"]][row["ticker"], session]
            totals[0] += row["sentiment_score"]
            totals[1] += 1
    for source in SOURCES:
        mean, count = f"{source}_sentiment", f"{source}_document_count"
        if mapped[source]:
            summary = pd.DataFrame(
                ((ticker, session, total / size, size) for (ticker, session), (total, size) in mapped[source].items()),
                columns=[*keys, mean, count],
            )
            result = result.merge(summary, how="left", on=keys, validate="one_to_one")
        else:
            result[mean], result[count] = float("nan"), 0
        result[count] = result[count].fillna(0).astype(int)
    batches = defaultdict(int)
    for day, statuses in (batch_status_by_date or {}).items():
        session = next_session(pd.Timestamp(day) + pd.Timedelta(days=1))
        if session is not None:
            batches[session] += statuses.get(200, 0)
    result["gdelt_archive_batches"] = result["session_date"].map(batches).fillna(0).astype(int)
    return result


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gdelt", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sec", type=Path)
    parser.add_argument("--market", type=Path)
    parser.add_argument("--coverage-only", action="store_true")
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--openvino-device")
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"Output already exists: {args.out}")
    if not args.coverage_only and (args.sec is None or args.market is None):
        parser.error("Scoring requires --sec and --market")
    aliases = json.loads(ALIASES.read_text(encoding="utf-8"))
    universe = json.loads((ROOT / "configs/sec_8k_event_sentiment_v1.json").read_text(encoding="utf-8"))
    if set(universe["tickers"]) != aliases["aliases"].keys():
        raise ValueError("SEC and GDELT configurations must have the same stock universe")
    news, coverage = read_archive(args.gdelt, aliases)
    if args.coverage_only:
        args.out.mkdir(parents=True)
        report_path = args.out / "gdelt_coverage.json"
        write_json(report_path, coverage)
        print(f"Checked coverage for {len(coverage['tickers'])} stocks: {report_path}")
        return
    market = pd.read_csv(args.market, usecols=["ticker", "session_date"], dtype=str)
    market = market.loc[
        market["ticker"].isin(universe["tickers"])
        & market["session_date"].between(universe["filing_start"], universe["filing_end"])
    ]
    if market.empty or set(market["ticker"]) != aliases["aliases"].keys():
        raise ValueError("Market input must cover the configured 50 stocks")
    sec, exceptions = read_sec(args.sec)
    if not sec:
        raise ValueError("No SEC target item text was extracted")
    records = [{**row, "source": source} for source, rows in zip(SOURCES, (sec, news)) for row in rows]
    config = json.loads(SCORING.read_text(encoding="utf-8"))
    score_records(records, config, checkpoint=args.checkpoint, openvino_device=args.openvino_device)
    daily = build_daily(market, records, coverage["batch_status_by_new_york_date"])
    staging = args.out.with_name(f".{args.out.name}.staging")
    staging.mkdir(parents=True)
    daily.to_csv(staging / "daily_event_sentiment.csv", index=False)
    pd.DataFrame(records).drop(columns="text").to_csv(staging / "document_sentiment.csv", index=False)
    write_json(staging / "gdelt_coverage.json", coverage)
    write_json(staging / "sec_extraction_exceptions.json", {"filings": exceptions})
    write_json(staging / "metadata.json", {
        "model": config["model_id"], "model_revision": config["model_revision"],
        "backend": f"OpenVINO {args.openvino_device} f32" if args.openvino_device else "PyTorch",
        "market_sha256": sha256(args.market), "sec_manifest_sha256": sha256(args.sec / "metadata.json"),
        "gdelt_inventory_sha256": sha256(args.gdelt / "requests.json"), "aliases_sha256": sha256(ALIASES),
        "daily_rows": len(daily), "sec_records": len(sec), "news_records": len(news),
        "news_excluded_from_daily_scores": sum(bool(row["news_exclusion_reason"]) for row in news),
        "tickers": int(daily["ticker"].nunique()),
        "sec_scored_sessions": int(daily["sec_8k_document_count"].gt(0).sum()),
        "gdelt_scored_sessions": int(daily["gdelt_document_count"].gt(0).sum()),
        "sec_extraction_exceptions": len(exceptions), "source_scope": "local archive inventory only",
        "status": "research_candidate_requires_coverage_review_and_chronological_evaluation",
    })
    staging.rename(args.out)
    print(f"Created {len(daily):,} market rows from {len(sec):,} SEC filings and {len(news):,} GDELT records: {args.out}")


if __name__ == "__main__":
    main()
