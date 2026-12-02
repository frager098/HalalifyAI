"""Check whether the configured Alpaca account currently returns news.

This diagnostic does not save data, train a model, or modify a snapshot. It
only requests up to five of the newest articles for one symbol, so we can
distinguish an unavailable historical range from unavailable News access.

Run:
    python -m src.data_pipeline.probe_alpaca_news_access --ticker AAPL
"""

from __future__ import annotations

import argparse
import json

from src.data_pipeline.collect_alpaca_news_snapshot import CONFIG, alpaca_headers, fetch_page, load_config


def probe(ticker: str, start: str | None = None, end: str | None = None) -> dict:
    config = load_config(CONFIG)
    symbol = ticker.upper()
    params = {"symbols": symbol, "sort": "desc", "limit": 5, "include_content": "false"}
    if start:
        params["start"] = start
    if end:
        params["end"] = end
    if bool(start) != bool(end):
        raise ValueError("Provide both --start and --end, or neither one")
    payload = fetch_page(config["endpoint"], alpaca_headers(), params)
    articles = payload["news"]
    return {
        "ticker": symbol,
        "requested_start": start,
        "requested_end": end,
        "latest_articles_returned": len(articles),
        "sample_created_at": [article.get("created_at") for article in articles],
        "interpretation": (
            "News articles were returned for this request."
            if articles else
            "No articles were returned for this request."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", default="AAPL")
    parser.add_argument("--start", help="UTC timestamp, for example 2025-01-01T00:00:00Z")
    parser.add_argument("--end", help="UTC timestamp, for example 2025-12-31T23:59:59Z")
    args = parser.parse_args()
    print(json.dumps(probe(args.ticker, args.start, args.end), indent=2))


if __name__ == "__main__":
    main()
