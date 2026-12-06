"""Prepare and read a date-complete BigQuery export of GDELT GKG headlines."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import gzip
from html import unescape
import json
from pathlib import Path
import re
import sqlite3

from src.data_pipeline.read_gdelt_article_list import MARKET_WORDS, NY, alias_matcher, normalize_url, summarize_candidates


DEFAULT_ALIASES = Path("configs/gdelt_company_aliases_v1.json")
EXPORT_COLUMNS = {
    "record_type", "ny_date", "batches", "source_rows", "gkg_record_id", "url", "title", "candidate_rows",
    "gdelt_tone",
}


def export_query(config: dict, start: date, end: date) -> str:
    """Match headlines in archived records and include one inventory row per day."""
    if start > end:
        raise ValueError("Start date must be on or before end date")
    terms = {alias for aliases in config["aliases"].values() for alias in aliases}
    ambiguous = {name.casefold() for name in config["ambiguous_aliases"]}
    if any("'''" in term for term in terms):
        raise ValueError("A GDELT alias contains an unsupported quote sequence")

    def includes(names: set[str]) -> str:
        if not names:
            return "FALSE"
        alternatives = "|".join(re.escape(term).replace(r"\ ", r"\s+") for term in sorted(names))
        pattern = rf"(?i)(?:^|[^\p{{L}}\p{{N}}_])(?:{alternatives})(?:$|[^\p{{L}}\p{{N}}_])"
        return f"REGEXP_CONTAINS(search_title, r'''{pattern}''')"

    strong = includes({term for term in terms if term.casefold() not in ambiguous})
    contextual = includes({term for term in terms if term.casefold() in ambiguous})
    return f"""WITH archived AS (
  SELECT GKGRECORDID AS gkg_record_id,
         SUBSTR(GKGRECORDID, 1, 14) AS batch_stamp,
         DATE(PARSE_TIMESTAMP('%Y%m%d%H%M%S', SUBSTR(GKGRECORDID, 1, 14), 'UTC'),
              'America/New_York') AS ny_date,
         DocumentIdentifier AS url,
         REGEXP_EXTRACT(Extras, r'<PAGE_TITLE>(.*?)</PAGE_TITLE>') AS title,
         SAFE_CAST(SPLIT(V2Tone, ',')[SAFE_OFFSET(0)] AS FLOAT64) AS gdelt_tone
  FROM `gdelt-bq.gdeltv2.gkg_partitioned`
  WHERE _PARTITIONTIME >= TIMESTAMP(DATE '{start}')
    AND _PARTITIONTIME < TIMESTAMP(DATE_ADD(DATE '{end}', INTERVAL 2 DAY))
    AND REGEXP_CONTAINS(GKGRECORDID, r'^\\d{{14}}-\\d+$')
    AND SourceCollectionIdentifier = 1
),
in_range AS (
  SELECT * FROM archived WHERE ny_date BETWEEN DATE '{start}' AND DATE '{end}'
),
inventory AS (
  SELECT ny_date, COUNT(DISTINCT batch_stamp) AS batches, COUNT(*) AS source_rows
  FROM in_range GROUP BY ny_date
),
candidates AS (
  SELECT *,
         REGEXP_REPLACE(REPLACE(title, '&amp;', '&'), r'&#(?:x2019|8217);|’', "'") AS search_title
  FROM in_range
),
export_rows AS (
  SELECT 'coverage' AS record_type, calendar AS ny_date,
       COALESCE(batches, 0) AS batches, COALESCE(source_rows, 0) AS source_rows,
       CAST(NULL AS STRING) AS gkg_record_id, CAST(NULL AS STRING) AS url,
       CAST(NULL AS STRING) AS title, CAST(NULL AS FLOAT64) AS gdelt_tone
FROM UNNEST(GENERATE_DATE_ARRAY(DATE '{start}', DATE '{end}')) AS calendar
LEFT JOIN inventory ON ny_date = calendar
UNION ALL
SELECT 'article', ny_date, NULL, NULL, gkg_record_id, url, title, gdelt_tone
FROM candidates
WHERE {strong}
   OR ({contextual} AND REGEXP_CONTAINS(search_title, r'(?i){MARKET_WORDS.pattern}'))
)
SELECT *, COUNTIF(record_type = 'article') OVER (PARTITION BY ny_date) AS candidate_rows
FROM export_rows
"""


def read_gkg_export(paths: list[Path], config: dict, start: date, end: date,
                    seen_urls: sqlite3.Connection | None = None) -> tuple[list[dict], dict]:
    """Reject missing calendar days and deduplicate using earliest archived evidence."""
    match = alias_matcher(config)
    articles = {}
    inventory = {}
    source_rows = 0
    invalid_urls = 0
    scanned = Counter()
    expected_candidates = {}

    @lru_cache(maxsize=4_096)
    def archive_time(compact: str) -> tuple[str, date, str]:
        stamp = datetime.strptime(compact, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        ny_day = stamp.astimezone(NY).date()
        return stamp.isoformat(), ny_day, (ny_day + timedelta(days=1)).isoformat()

    for path in paths:
        open_text = gzip.open if path.suffix == ".gz" else open
        with open_text(path, mode="rt", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None or set(reader.fieldnames) != EXPORT_COLUMNS:
                raise ValueError(f"GDELT export has an unexpected header: {path}")
            for row in reader:
                if not all(isinstance(row.get(key), str) for key in EXPORT_COLUMNS):
                    raise ValueError(f"Truncated GDELT export row in {path}")
                day = date.fromisoformat(row["ny_date"])
                if not start <= day <= end:
                    raise ValueError(f"GDELT export date is outside the configured period: {day}")
                if row["record_type"] == "coverage":
                    batches, source_count = int(row["batches"]), int(row["source_rows"])
                    if day in inventory or batches < 0 or source_count < batches:
                        raise ValueError(f"Invalid or duplicate GDELT inventory day: {day}")
                    inventory[day] = batches
                    expected_candidates[day] = int(row["candidate_rows"])
                    if not 0 <= expected_candidates[day] <= source_count:
                        raise ValueError(f"Invalid GDELT headline count for {day}")
                    source_rows += source_count
                    continue
                if row["record_type"] != "article" or not re.fullmatch(r"\d{14}-\d+", row["gkg_record_id"]):
                    raise ValueError(f"Invalid English GKG article identity: {row['gkg_record_id']}")
                stamp, archive_day, eligible_from = archive_time(row["gkg_record_id"][:14])
                if archive_day != day:
                    raise ValueError(f"GKG record ID disagrees with its New York date: {row['gkg_record_id']}")
                scanned[day] += 1
                title = " ".join(unescape(row["title"]).replace("’", "'").split())
                tickers = match(title, "")
                if not tickers:
                    continue
                normalized_url = normalize_url(row["url"])
                if not normalized_url:
                    invalid_urls += 1
                    continue
                for ticker in sorted(tickers):
                    key = ticker, normalized_url
                    previous = articles.get(key)
                    if previous and (previous["gkg_record_id"], previous["title"]) <= (row["gkg_record_id"], title):
                        continue
                    articles[key] = {
                        "ticker": ticker, "record_id": normalized_url, "source_url": row["url"],
                        "gkg_record_id": row["gkg_record_id"], "batch_at_utc": stamp,
                        "reported_at_utc": "", "reported_after_batch": False, "source_date": day.isoformat(),
                        "eligible_from_date": eligible_from,
                        "matched_ticker_count": len(tickers), "title": title, "text": title,
                        "gdelt_tone": float(row["gdelt_tone"]) if row["gdelt_tone"] else None,
                    }
    required = {start + timedelta(days=offset) for offset in range((end - start).days + 1)}
    gaps = sorted(required - inventory.keys())
    if gaps:
        raise ValueError(f"GDELT export is missing {len(gaps)} inventory days, starting {gaps[0]}")
    for day, expected in expected_candidates.items():
        if scanned[day] != expected:
            raise ValueError(f"Incomplete GDELT result for {day}: expected {expected}, received {scanned[day]}")
    if not scanned:
        raise ValueError("GDELT export contained no headlines")
    if seen_urls is not None:
        with seen_urls:
            seen_urls.execute("CREATE TABLE IF NOT EXISTS seen (ticker TEXT, url TEXT, PRIMARY KEY (ticker, url)) WITHOUT ROWID")
            # Yearly exports are read oldest first. Keep earlier sightings even
            # if their headline is ultimately excluded from sentiment scoring.
            for key in list(articles):
                if not seen_urls.execute("INSERT OR IGNORE INTO seen VALUES (?, ?)", key).rowcount:
                    del articles[key]
    rows, counts = summarize_candidates(dict(sorted(articles.items())), config)
    return rows, {
        "scope": "GDELT GKG English web headlines",
        "start_date": start.isoformat(), "end_date": end.isoformat(), "source_calendar_days": len(inventory),
        "days_without_archive_batches": [day.isoformat() for day in sorted(inventory) if not inventory[day]],
        "source_rows": source_rows, "records_scanned": sum(scanned.values()),
        "batch_status_by_new_york_date": {day.isoformat(): {200: count} for day, count in sorted(inventory.items())},
        "invalid_matched_records": {"url": invalid_urls}, **counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("start", type=date.fromisoformat)
    parser.add_argument("end", type=date.fromisoformat)
    parser.add_argument("--aliases", type=Path, default=DEFAULT_ALIASES)
    args = parser.parse_args()
    print(export_query(json.loads(args.aliases.read_text(encoding="utf-8")), args.start, args.end))


if __name__ == "__main__":
    main()
