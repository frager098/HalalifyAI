"""Build daily GDELT article tone features and reuse the validated SEC scores."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3

import pandas as pd

from src.data_pipeline.read_gdelt_gkg import read_gkg_export
from src.features.build_daily_event_sentiment import ALIASES, ROOT, build_daily, write_json


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def load_market_and_sec(market_path: Path, prior_run: Path, start: date, end: date, tickers: set[str]):
    market = pd.read_csv(market_path, usecols=["ticker", "session_date"], dtype=str)
    market = market.loc[
        market["ticker"].isin(tickers) & market["session_date"].between(start.isoformat(), end.isoformat())
    ]
    if set(market["ticker"]) != tickers:
        raise ValueError("The market dataset must contain all configured stocks")
    prior = json.loads((prior_run / "metadata.json").read_text(encoding="utf-8"))
    validation = json.loads((prior_run / "validation_report.json").read_text(encoding="utf-8"))
    market_hash = digest(market_path)
    if prior["market_sha256"] != market_hash or validation["status"] != "passed":
        raise ValueError("The SEC scores must come from a validated run on the same market data")
    daily = pd.read_csv(prior_run / "daily_event_sentiment.csv", dtype={"session_date": str})
    keys = ["ticker", "session_date"]
    sec = market.merge(
        daily[[*keys, "sec_8k_sentiment", "sec_8k_document_count"]],
        how="outer", on=keys, validate="one_to_one", indicator=True,
    )
    if not sec["_merge"].eq("both").all():
        raise ValueError("The prior SEC scores have different ticker/session keys")
    return market, sec.drop(columns="_merge").sort_values(keys).reset_index(drop=True), market_hash, prior


def apply_gkg_tone(rows: list[dict]) -> Counter:
    """Use the archived article-wide tone, normalized from [-100, 100] to [-1, 1]."""
    usable = Counter()
    for row in rows:
        row["source"] = "gdelt"
        if row["news_exclusion_reason"]:
            continue
        tone = row["gdelt_tone"]
        if tone is None or not -100 <= tone <= 100:
            row["news_exclusion_reason"] = "missing_or_invalid_gkg_tone"
            continue
        row["sentiment_score"] = tone / 100
        usable[row["ticker"]] += 1
    return usable


def combine_news(result: pd.DataFrame, yearly: pd.DataFrame) -> None:
    count = yearly["gdelt_document_count"]
    result["gdelt_tone_sum"] += yearly["gdelt_sentiment"].fillna(0) * count
    result["gdelt_document_count"] += count
    result["gdelt_archive_batches"] += yearly["gdelt_archive_batches"]


def run_backfill(news_dir: Path, market_path: Path, prior_run: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    aliases = json.loads(ALIASES.read_text(encoding="utf-8"))
    universe = json.loads((ROOT / "configs/sec_8k_event_sentiment_v1.json").read_text(encoding="utf-8"))
    tickers = set(universe["tickers"])
    if tickers != aliases["aliases"].keys():
        raise ValueError("The SEC and GDELT stock universes differ")
    start, end = (date.fromisoformat(universe[key]) for key in ("filing_start", "filing_end"))
    annual = {year: news_dir / f"{year}.csv" for year in range(start.year, end.year + 1)}
    if absent := [path for path in annual.values() if not path.is_file()]:
        raise FileNotFoundError(f"Missing annual GDELT exports: {absent}")
    market, daily, market_hash, sec = load_market_and_sec(market_path, prior_run, start, end, tickers)
    daily["gdelt_tone_sum"] = 0.0
    daily["gdelt_document_count"] = 0
    daily["gdelt_archive_batches"] = 0
    staging = output.with_name(f".{output.name}.staging")
    staging.mkdir(parents=True)
    index_path = staging / "article_urls.sqlite"
    reports = {}
    hashes = {}
    combined = {ticker: Counter() for ticker in sorted(tickers)}
    with closing(sqlite3.connect(index_path)) as seen:
        for year, path in annual.items():
            rows, coverage = read_gkg_export(
                [path], aliases, max(start, date(year, 1, 1)), min(end, date(year, 12, 31)), seen,
            )
            usable = apply_gkg_tone(rows)
            scores = build_daily(market, rows, coverage["batch_status_by_new_york_date"])
            if not (
                scores["ticker"].equals(daily["ticker"])
                and scores["session_date"].dt.strftime("%Y-%m-%d").equals(daily["session_date"])
            ):
                raise ValueError("Unexpected order of daily keys")
            combine_news(daily, scores)
            coverage["daily_score_exclusions"] = dict(Counter(
                row["news_exclusion_reason"] for row in rows if row["news_exclusion_reason"]
            ))
            for ticker, summary in coverage["tickers"].items():
                summary["articles_kept_for_daily_scores"] = usable[ticker]
                combined[ticker].update({
                    "matched_articles": summary["matched_articles"],
                    "matched_dates": summary["matched_dates"],
                    "articles_kept_for_daily_scores": usable[ticker],
                })
            reports[str(year)] = coverage
            hashes[path.name] = digest(path)
            print(f"{year}: verified {coverage['source_calendar_days']} days, kept {sum(usable.values()):,} articles", flush=True)
            del rows, scores
    index_path.unlink()
    count = daily["gdelt_document_count"]
    daily["gdelt_sentiment"] = daily.pop("gdelt_tone_sum").div(count.where(count.gt(0)))
    daily.to_csv(staging / "daily_event_sentiment.csv", index=False)
    write_json(staging / "gdelt_coverage.json", {"years": reports, "tickers": combined})
    write_json(staging / "metadata.json", {
        "status": "validated_source_coverage_requires_chronological_model_evaluation",
        "gdelt_source": "GDELT 2.1 GKG English web headlines",
        "gdelt_scoring_method": "GKG V2Tone article tone divided by 100",
        "start": start.isoformat(), "end": end.isoformat(), "market_sha256": market_hash,
        "gdelt_inputs_sha256": hashes, "aliases_sha256": digest(ALIASES),
        "sec_model": sec["model"], "sec_model_revision": sec["model_revision"],
        "sec_manifest_sha256": sec["sec_manifest_sha256"],
        "ticker_sessions": len(daily), "tickers": int(daily["ticker"].nunique()),
        "gdelt_scored_ticker_sessions": int(count.gt(0).sum()),
        "gdelt_scored_session_dates": int(daily.loc[count.gt(0), "session_date"].nunique()),
        "gdelt_documents_used_in_market_sessions": int(count.sum()),
    })
    staging.rename(output)
    print(f"Created {len(daily):,} market rows in {output}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("news_dir", type=Path, help="Directory with 2020.csv through 2025.csv")
    parser.add_argument("--market", type=Path, required=True)
    parser.add_argument("--prior-run", type=Path, required=True, help="Validated daily run containing SEC scores")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run_backfill(args.news_dir, args.market, args.prior_run, args.out)


if __name__ == "__main__":
    main()
