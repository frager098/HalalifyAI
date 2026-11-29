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


def probe(ticker: str) -> dict:
    config = load_config(CONFIG)
    symbol = ticker.upper()
    payload = fetch_page(
        config["endpoint"], alpaca_headers(),
        {"symbols": symbol, "sort": "desc", "limit": 5, "include_content": "false"},
    )
    articles = payload["news"]
    return {
        "ticker": symbol,
        "latest_articles_returned": len(articles),
        "sample_created_at": [article.get("created_at") for article in articles],
        "interpretation": (
            "Current News access works. The empty 2024 result needs a historical-coverage investigation."
            if articles else
            "No current articles were returned. Check this Alpaca account's News entitlement and credentials before collecting again."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", default="AAPL")
    args = parser.parse_args()
    print(json.dumps(probe(args.ticker), indent=2))


if __name__ == "__main__":
    main()
