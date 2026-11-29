import json

import pandas as pd

from src.features.score_finbert_news_sentiment import build_daily_sentiment, prepare_text
from src.features.validate_finbert_news_sentiment import validate_sentiment_output


def test_prepare_text_keeps_only_provider_text():
    assert prepare_text("  Good  results ", None) == "Good results"
    assert prepare_text(None, "  Growth ahead ") == "Growth ahead"
    assert prepare_text(None, None) == ""


def test_daily_sentiment_is_positive_minus_negative():
    rows = pd.DataFrame([
        {"article_id": 1, "ticker": "AAPL", "news_date_new_york": "2024-01-02", "scored": True, "positive_probability": 0.7, "negative_probability": 0.1, "neutral_probability": 0.2},
        {"article_id": 2, "ticker": "AAPL", "news_date_new_york": "2024-01-02", "scored": True, "positive_probability": 0.3, "negative_probability": 0.5, "neutral_probability": 0.2},
    ])
    daily = build_daily_sentiment(rows)
    assert daily.loc[0, "article_count"] == 2
    assert daily.loc[0, "scored_article_count"] == 2
    assert daily.loc[0, "mean_sentiment_score"] == 0.2


def test_validator_accepts_valid_output(tmp_path):
    output = tmp_path / "finbert_sentiment"
    output.mkdir()
    (output / "metadata.json").write_text(json.dumps({"model_id": "ProsusAI/finbert", "availability_rule": "after publication"}))
    pd.DataFrame([{
        "article_id": 1, "ticker": "AAPL", "published_at_utc": "2024-01-02T20:30:00+00:00", "scored": True,
        "positive_probability": 0.6, "negative_probability": 0.1, "neutral_probability": 0.3,
    }]).to_csv(output / "article_sentiment.csv", index=False)
    pd.DataFrame([{
        "ticker": "AAPL", "news_date_new_york": "2024-01-02", "article_count": 1, "scored_article_count": 1, "mean_sentiment_score": 0.5,
    }]).to_csv(output / "daily_finbert_sentiment.csv", index=False)
    assert validate_sentiment_output(output)["status"] == "passed"
