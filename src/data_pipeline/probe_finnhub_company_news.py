"""Read-only check for dated Finnhub Company News access.

This performs one small request and writes no data.  Put an existing Finnhub
key in the local ``.env`` as ``FINNHUB_API_KEY`` (or ``FINNHUB_TOKEN``).
Never paste the key into a terminal command, notebook, Git commit, or chat.

Example:
    python -m src.data_pipeline.probe_finnhub_company_news \
        --ticker AAPL --from-date 2024-01-01 --to-date 2024-12-31
"""

from __future__ import annotations

import argparse
from datetime import date
import gzip
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "https://finnhub.io/api/v1/company-news"


def finnhub_key() -> str:
    load_dotenv(ROOT / ".env")
    key = os.getenv("FINNHUB_API_KEY") or os.getenv("FINNHUB_TOKEN")
    if not key:
        raise ValueError(
            "Finnhub key is missing. Add FINNHUB_API_KEY=... to the local .env file. "
            "Do not paste the secret into this command or commit it."
        )
    return key


def parse_articles(raw: bytes) -> list[dict]:
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Finnhub returned unreadable JSON") from exc
    if isinstance(payload, dict) and payload.get("error"):
        raise RuntimeError(f"Finnhub returned an error: {payload['error']}")
    if not isinstance(payload, list):
        raise RuntimeError("Finnhub returned an unexpected Company News response")
    return payload


def request_articles(ticker: str, from_date: str, to_date: str, key: str) -> list[dict]:
    # Validate dates before making a request, so typoed ranges fail clearly.
    start, end = date.fromisoformat(from_date), date.fromisoformat(to_date)
    if start > end:
        raise ValueError("--from-date must be on or before --to-date")
    query = urlencode({"symbol": ticker.upper(), "from": from_date, "to": to_date, "token": key})
    request = Request(f"{ENDPOINT}?{query}", headers={"Accept-Encoding": "gzip", "User-Agent": "HalalifyAI FYP"})
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read()
    except HTTPError as exc:
        raise RuntimeError(f"Finnhub returned HTTP {exc.code}. Check the key and Company News access.") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach Finnhub: {exc.reason}") from exc
    return parse_articles(raw)


def probe(ticker: str, from_date: str, to_date: str, key: str | None = None) -> dict:
    articles = request_articles(ticker, from_date, to_date, key or finnhub_key())
    return {
        "provider": "finnhub_company_news",
        "ticker": ticker.upper(),
        "requested_from": from_date,
        "requested_to": to_date,
        "articles_returned": len(articles),
        "sample_datetimes": [article.get("datetime") for article in articles[:3]],
        "interpretation": (
            "Historical Company News access works for this requested range. Review a sample before downloading a pilot."
            if articles else
            "No articles were returned for this range. Do not build a sentiment dataset from this result."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", default="AAPL")
    parser.add_argument("--from-date", default="2024-01-01")
    parser.add_argument("--to-date", default="2024-12-31")
    args = parser.parse_args()
    print(json.dumps(probe(args.ticker, args.from_date, args.to_date), indent=2))


if __name__ == "__main__":
    main()
