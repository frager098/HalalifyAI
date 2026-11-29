"""Validate a FinBERT sentiment output created by score_finbert_news_sentiment."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def validate_sentiment_output(output_dir: Path) -> dict:
    output_dir = Path(output_dir)
    metadata_path = output_dir / "metadata.json"
    article_path = output_dir / "article_sentiment.csv"
    daily_path = output_dir / "daily_finbert_sentiment.csv"
    problems: list[dict] = []
    if not all(path.is_file() for path in (metadata_path, article_path, daily_path)):
        missing = [path.name for path in (metadata_path, article_path, daily_path) if not path.is_file()]
        return {"status": "failed", "problems": [{"reason": "missing_files", "files": missing}]}
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    articles = pd.read_csv(article_path)
    daily = pd.read_csv(daily_path)
    required_articles = {"article_id", "ticker", "published_at_utc", "scored", "positive_probability", "negative_probability", "neutral_probability"}
    required_daily = {"ticker", "news_date_new_york", "article_count", "scored_article_count", "mean_sentiment_score"}
    if missing := sorted(required_articles.difference(articles.columns)):
        problems.append({"reason": "missing_article_columns", "columns": missing})
    if missing := sorted(required_daily.difference(daily.columns)):
        problems.append({"reason": "missing_daily_columns", "columns": missing})
    if not problems:
        scored = articles.loc[articles["scored"].astype(bool)]
        if scored.empty:
            problems.append({"reason": "no_scored_articles"})
        else:
            values = scored[["positive_probability", "negative_probability", "neutral_probability"]].apply(pd.to_numeric, errors="coerce")
            sums = values.sum(axis=1)
            if values.isna().any().any() or not sums.sub(1).abs().le(0.00001).all():
                problems.append({"reason": "invalid_probability_values"})
        if daily.duplicated(["ticker", "news_date_new_york"]).any():
            problems.append({"reason": "duplicate_daily_rows"})
        if (pd.to_numeric(daily["scored_article_count"], errors="coerce") > pd.to_numeric(daily["article_count"], errors="coerce")).any():
            problems.append({"reason": "scored_count_exceeds_article_count"})
    report = {
        "status": "passed" if not problems else "failed",
        "output": output_dir.name,
        "model_id": metadata.get("model_id"),
        "article_rows": len(articles),
        "daily_rows": len(daily),
        "problems": problems,
        "not_model_approved": True,
        "availability_rule": metadata.get("availability_rule"),
    }
    (output_dir / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    report = validate_sentiment_output(args.output_dir)
    print(json.dumps(report, indent=2))
    print(f"Saved validation report: {args.output_dir / 'validation_report.json'}")
    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
