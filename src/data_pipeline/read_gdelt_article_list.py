"""Read locally archived GDELT Article List batches and measure issuer coverage."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo


NY = ZoneInfo("America/New_York")
MARKET_WORDS = re.compile(
    r"\b(?:stock|stocks|shares|investors?|earnings|revenue|quarterly|"
    r"wall street|nasdaq|nyse|ceo|cfo|company|corporation|dividend)\b", re.I
)
INTEL_COMPANY_WORDS = re.compile(
    r"\b(?:intel corp|intel co|chip(?:s|maker)?|processor|semiconductor|foundry|"
    r"dividend|shares|stock|nasdaq|earnings|ceo|cfo)\b", re.I
)


def alias_matcher(config: dict):
    """Use headline mentions. Ambiguous names require nearby finance context."""
    ambiguous = {name.casefold() for name in config["ambiguous_aliases"]}
    terms = {
        term.casefold(): ticker for ticker, names in config["aliases"].items() for term in names
    }
    pattern = re.compile(
        r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(terms, key=len, reverse=True))) + r")(?!\w)", re.I
    )

    def match(title: str, description: str) -> set[str]:
        result = set()
        for found in pattern.finditer(title):
            name = found.group().casefold()
            if name not in ambiguous or MARKET_WORDS.search(title + " " + description):
                result.add(terms[name])
        return result

    return match


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("Timestamp lacks a UTC offset")
    return parsed.astimezone(timezone.utc)


def normalize_url(raw: str) -> str:
    try:
        url = urlsplit(raw)
    except ValueError:
        return ""
    if url.scheme not in {"https", "http"} or not url.hostname:
        return ""
    query = urlencode(sorted(
        (key, value) for key, value in parse_qsl(url.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"}
    ))
    return urlunsplit(("https", url.netloc.lower().removeprefix("www."), url.path, query, ""))


def flag_news_candidates(articles: list[dict]) -> None:
    """Mark obvious non-news pages and repeated headlines, preserving the audit trail."""
    seen = set()
    for row in sorted(articles, key=lambda item: (item["batch_at_utc"], item["record_id"])):
        url = urlsplit(row["record_id"])
        text = row["title"]
        core_title = " ".join(re.findall(r"\w+", text.split(" | ", 1)[0].casefold()))
        key = row["ticker"], row["source_date"], core_title
        reason = ""
        if (
            url.path.startswith(("/quote/", "/investing/stock/", "/dp/", "/gp/product/"))
            or re.search(r"\b(?:stock quote|portfolio on gurufocus)\b", text, re.I)
            or (url.hostname == "amazon.com" and re.search(r"\bAmazon(?:\.com)?\s+Music\b", text, re.I))
        ):
            reason = "quote_or_catalog_page"
        elif row["ticker"] == "INTC" and not INTEL_COMPANY_WORDS.search(row["text"]):
            reason = "ambiguous_intel_reference"
        elif row["ticker"] == "CVX" and re.search(r"\b(?:lpga|chevron championship)\b", text, re.I):
            reason = "sponsored_sports_story"
        elif key in seen:
            reason = "repeated_headline"
        row["news_exclusion_reason"] = reason
        if not reason:
            seen.add(key)


def read_archive(archive: Path, config: dict) -> tuple[list[dict], dict]:
    """Read the explicit request inventory so unavailable minutes stay visible."""
    requests = json.loads((archive / "requests.json").read_text(encoding="utf-8-sig"))
    if not requests or len({row["minute"] for row in requests}) != len(requests):
        raise ValueError("Expected a nonempty inventory with one entry per archive minute")
    match = alias_matcher(config)
    articles = {}
    statuses = Counter()
    dates = defaultdict(Counter)
    invalid_records = Counter()
    scanned = 0
    for request in sorted(requests, key=lambda row: row["minute"]):
        minute, status = request["minute"], int(request["status"])
        if not re.fullmatch(r"\d{12}00", minute):
            raise ValueError(f"Invalid GDELT archive minute: {minute}")
        batch = datetime.strptime(minute, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        statuses[status] += 1
        dates[batch.astimezone(NY).date().isoformat()][status] += 1
        if status != 200:
            continue
        with gzip.open(archive / f"{minute}.gal.json.gz", "rt", encoding="utf-8") as stream:
            for line in stream:
                item = json.loads(line)
                scanned += 1
                if item.get("lang") != "en":
                    continue
                title, description = (str(item.get(key) or "").strip() for key in ("title", "desc"))
                tickers = match(title, description)
                if not tickers:
                    continue
                url = normalize_url(str(item.get("url") or ""))
                if not url:
                    invalid_records["url"] += 1
                    continue
                date = item.get("date")
                try:
                    reported = parse_timestamp(str(date)) if date else batch
                except ValueError:
                    invalid_records["timestamp"] += 1
                    continue
                available = max(batch, reported)
                available_date = available.astimezone(NY).date()
                for ticker in sorted(tickers):
                    key = ticker, url
                    if key in articles:
                        continue
                    articles[key] = {
                        "ticker": ticker, "record_id": url, "source_url": item["url"],
                        "batch_at_utc": batch.isoformat(), "reported_at_utc": reported.isoformat() if date else "",
                        "reported_after_batch": reported > batch, "source_date": available_date.isoformat(),
                        "eligible_from_date": (available_date + timedelta(days=1)).isoformat(),
                        "matched_ticker_count": len(tickers),
                        "title": title, "text": " ".join(part for part in (title, description) if part),
                    }
    if not statuses[200]:
        raise ValueError("No GDELT batches were successfully downloaded")
    rows, counts = summarize_candidates(articles, config)
    coverage = {
        "scope": archive.name,
        "batch_status_counts": dict(sorted(statuses.items())),
        "batch_status_by_new_york_date": dict(sorted(dates.items())),
        "records_scanned": scanned,
        "invalid_matched_records": dict(invalid_records),
        **counts,
    }
    return rows, coverage


def summarize_candidates(articles: dict, config: dict) -> tuple[list[dict], dict]:
    # Keep one exact normalized headline per ticker and date across publishers.
    unique = {}
    for row in sorted(articles.values(), key=lambda row: row["batch_at_utc"]):
        headline = " ".join(re.findall(r"\w+", row["title"].casefold()))
        unique.setdefault((row["ticker"], row["source_date"], headline), row)
    rows = list(unique.values())
    flag_news_candidates(rows)
    by_ticker = defaultdict(list)
    usable = Counter()
    for row in rows:
        by_ticker[row["ticker"]].append(row["source_date"])
        if not row["news_exclusion_reason"]:
            usable[row["ticker"]] += 1
    coverage = {
        "timestamp_flags": sum(row["reported_after_batch"] for row in rows),
        "daily_score_exclusions": dict(Counter(
            row["news_exclusion_reason"] for row in rows if row["news_exclusion_reason"]
        )),
        "tickers": {
            ticker: {"matched_articles": len(days), "matched_dates": len(set(days)),
                     "articles_kept_for_daily_scores": usable[ticker],
                     "first_date": min(days, default=None), "last_date": max(days, default=None)}
            for ticker in sorted(config["aliases"]) for days in [by_ticker[ticker]]
        },
    }
    return rows, coverage
