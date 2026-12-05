"""Score a validated Alpaca News daily table with FinBERT.

The input is timestamped article text from ``build_alpaca_news_daily_table``.
The output stays in ``data/interim`` because it is a scored intermediate table,
not an approved model feature.  This command never trains FinBERT.

Example:
    python -m src.features.score_finbert_news_sentiment \
        data/interim/alpaca_news/20261129T153604Z
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "finbert_news_sentiment_pilot_v1.json"
EXPECTED_LABELS = {"positive", "negative", "neutral"}


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_text(headline: object, summary: object) -> str:
    """Combine the provider headline and summary without inventing text."""
    parts = []
    for value in (headline, summary):
        if value is None or pd.isna(value):
            continue
        clean = " ".join(str(value).split())
        if clean:
            parts.append(clean)
    return " ".join(parts)


def load_finbert(model_id: str, cache_dir: Path, revision: str | None = None):
    """Load the public model only when scoring is actually requested."""
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "FinBERT dependencies are missing. Run: "
            ".venv/Scripts/python.exe -m pip install -r requirements-sentiment.txt"
        ) from exc

    cache_dir.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(model_id, cache_dir=cache_dir, revision=revision)
    model = AutoModelForSequenceClassification.from_pretrained(model_id, cache_dir=cache_dir, revision=revision)
    model.eval()
    return torch, tokenizer, model


def score_texts(texts: list[str], *, model_id: str, cache_dir: Path, max_length: int, batch_size: int) -> list[dict[str, float]]:
    """Return a normalized positive/negative/neutral probability for each text."""
    torch, tokenizer, model = load_finbert(model_id, cache_dir)
    id_to_label = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    if set(id_to_label.values()) != EXPECTED_LABELS:
        raise RuntimeError(f"Unexpected FinBERT labels: {id_to_label}")

    scored: list[dict[str, float]] = []
    with torch.no_grad():
        for start in range(0, len(texts), batch_size):
            encoded = tokenizer(
                texts[start:start + batch_size], padding=True, truncation=True,
                max_length=max_length, return_tensors="pt",
            )
            probabilities = torch.softmax(model(**encoded).logits, dim=1).cpu().tolist()
            for values in probabilities:
                row = {id_to_label[index]: float(value) for index, value in enumerate(values)}
                scored.append({label: row[label] for label in sorted(EXPECTED_LABELS)})
    return scored


def build_daily_sentiment(article_scores: pd.DataFrame) -> pd.DataFrame:
    """Create one transparent sentiment summary per ticker and New York day."""
    usable = article_scores.loc[article_scores["scored"]].copy()
    all_days = (article_scores.groupby(["ticker", "news_date_new_york"], as_index=False)
                .agg(article_count=("article_id", "size")))
    if usable.empty:
        result = all_days.copy()
        result["scored_article_count"] = 0
        for column in ("mean_positive_probability", "mean_negative_probability", "mean_neutral_probability", "mean_sentiment_score"):
            result[column] = pd.NA
        return result
    scored = (usable.groupby(["ticker", "news_date_new_york"], as_index=False)
              .agg(
                  scored_article_count=("article_id", "size"),
                  mean_positive_probability=("positive_probability", "mean"),
                  mean_negative_probability=("negative_probability", "mean"),
                  mean_neutral_probability=("neutral_probability", "mean"),
              ))
    result = all_days.merge(scored, how="left", on=["ticker", "news_date_new_york"])
    result["scored_article_count"] = result["scored_article_count"].fillna(0).astype(int)
    result["mean_sentiment_score"] = result["mean_positive_probability"] - result["mean_negative_probability"]
    return result.sort_values(["ticker", "news_date_new_york"])


def score_news_table(input_dir: Path, output_dir: Path | None = None, config_path: Path = DEFAULT_CONFIG) -> Path:
    input_dir = Path(input_dir)
    config = load_config(config_path)
    metadata_path = input_dir / "metadata.json"
    articles_path = input_dir / "news_articles.csv"
    if not metadata_path.is_file() or not articles_path.is_file():
        raise FileNotFoundError("Expected news_articles.csv and metadata.json from build_alpaca_news_daily_table")
    source_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if source_metadata.get("source_validation") != "passed":
        raise ValueError("The source news table is not from a passed snapshot")

    articles = pd.read_csv(articles_path, dtype={"ticker": "string"})
    required = {"article_id", "ticker", "published_at_utc", "news_date_new_york", "headline", "summary"}
    missing = sorted(required.difference(articles.columns))
    if missing:
        raise ValueError(f"News article table is missing columns: {missing}")
    articles["ticker"] = articles["ticker"].str.upper()
    unexpected = sorted(set(articles["ticker"].dropna()).difference(config["tickers"]))
    if unexpected:
        raise ValueError(f"Input contains tickers outside this pilot config: {unexpected}")

    articles["scoring_text"] = [prepare_text(headline, summary) for headline, summary in zip(articles["headline"], articles["summary"])]
    articles["scored"] = articles["scoring_text"].ne("")
    for label in EXPECTED_LABELS:
        articles[f"{label}_probability"] = pd.NA

    unique = articles.loc[articles["scored"], ["article_id", "scoring_text"]].drop_duplicates("article_id")
    if not unique.empty:
        scores = score_texts(
            unique["scoring_text"].tolist(), model_id=config["model_id"],
            cache_dir=ROOT / "artifacts" / "huggingface", max_length=config["max_length"], batch_size=config["batch_size"],
        )
        lookup = dict(zip(unique["article_id"], scores))
        for index, article_id in articles.loc[articles["scored"], "article_id"].items():
            score = lookup[article_id]
            for label in EXPECTED_LABELS:
                articles.loc[index, f"{label}_probability"] = score[label]

    output_dir = Path(output_dir or input_dir / "finbert_sentiment")
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_dir}")
    output_dir.mkdir(parents=True)
    output_columns = [
        "article_id", "ticker", "published_at_utc", "published_at_new_york", "news_date_new_york", "source", "headline", "summary", "url", "snapshot",
        "scored", "positive_probability", "negative_probability", "neutral_probability",
    ]
    articles.loc[:, output_columns].to_csv(output_dir / "article_sentiment.csv", index=False)
    daily = build_daily_sentiment(articles)
    daily.to_csv(output_dir / "daily_finbert_sentiment.csv", index=False)
    output_metadata = {
        "schema_version": 1,
        "status": "complete_not_approved_as_model_feature",
        "source_news_table": str(input_dir),
        "source_snapshot": source_metadata["source_snapshot"],
        "source_article_sha256": sha256(articles_path),
        "scoring_config": str(config_path),
        "scoring_config_sha256": sha256(config_path),
        "model_id": config["model_id"],
        "article_rows": len(articles),
        "unique_texts_scored": len(unique),
        "unscored_blank_text_rows": int((~articles["scored"]).sum()),
        "availability_rule": config["availability_rule"],
        "excluded_from_current_model": True,
        "limitations": config["limitations"],
    }
    (output_dir / "metadata.json").write_text(json.dumps(output_metadata, indent=2) + "\n", encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Interim folder created by build_alpaca_news_daily_table")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()
    output = score_news_table(args.input_dir, args.output_dir, args.config)
    print(f"FinBERT sentiment table created: {output}")
    print("Next: validate this sentiment output before reviewing it or considering a model experiment.")


if __name__ == "__main__":
    main()
