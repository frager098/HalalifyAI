"""Create a timestamp-preserving daily news-coverage table from a passed snapshot.

This is not a sentiment scorer and is not a model feature builder.
Run only after validation:
    python -m src.data_pipeline.build_alpaca_news_daily_table <snapshot-folder>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from src.data_pipeline.validate_alpaca_news_snapshot import validate_snapshot


ROOT = Path(__file__).resolve().parents[2]


def build_daily_table(snapshot_dir: Path, output_dir: Path | None = None) -> Path:
    snapshot_dir = Path(snapshot_dir)
    validation = validate_snapshot(snapshot_dir)
    if validation["status"] != "passed":
        raise ValueError("News snapshot did not pass validation")
    metadata = json.loads((snapshot_dir / "metadata.json").read_text(encoding="utf-8"))
    requested = set(metadata["requested_tickers"])
    rows = []
    for page in metadata["pages"]:
        payload = json.loads((snapshot_dir / page["file"]).read_text(encoding="utf-8"))
        for article in payload["news"]:
            published_utc = pd.Timestamp(article["created_at"], tz="UTC")
            published_ny = published_utc.tz_convert(ZoneInfo("America/New_York"))
            for ticker in sorted(requested.intersection({str(item).upper() for item in article.get("symbols", [])})):
                rows.append({
                    "article_id": article["id"], "ticker": ticker,
                    "published_at_utc": published_utc.isoformat(),
                    "published_at_new_york": published_ny.isoformat(),
                    "news_date_new_york": published_ny.date().isoformat(),
                    "source": article.get("source"), "headline": article.get("headline"),
                    "summary": article.get("summary"), "url": article.get("url"),
                    "snapshot": snapshot_dir.name,
                })
    article_table = pd.DataFrame(rows)
    if article_table.empty:
        article_table = pd.DataFrame(columns=["article_id", "ticker", "published_at_utc", "published_at_new_york", "news_date_new_york", "source", "headline", "summary", "url", "snapshot"])
    else:
        article_table = article_table.drop_duplicates(["article_id", "ticker"]).sort_values(["ticker", "published_at_utc"])
    daily = (article_table.groupby(["ticker", "news_date_new_york"], as_index=False)
             .agg(article_count=("article_id", "size"), source_count=("source", "nunique")))
    output_dir = Path(output_dir or ROOT / "data" / "interim" / "alpaca_news" / snapshot_dir.name)
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_dir}")
    output_dir.mkdir(parents=True)
    article_table.to_csv(output_dir / "news_articles.csv", index=False)
    daily.to_csv(output_dir / "daily_news_coverage.csv", index=False)
    (output_dir / "metadata.json").write_text(json.dumps({
        "schema_version": 1, "source_snapshot": snapshot_dir.name,
        "source_validation": "passed", "article_rows": len(article_table),
        "daily_rows": len(daily), "is_sentiment_score": False,
        "availability_rule": "Every row retains its original published_at_utc timestamp. No model join is performed.",
        "limitations": ["article_count and source_count are news-coverage measures, not sentiment scores"]
    }, indent=2) + "\n", encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    output = build_daily_table(args.snapshot_dir, args.output_dir)
    print(f"News daily table created: {output}")


if __name__ == "__main__":
    main()
