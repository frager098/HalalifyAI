"""Score reviewed SEC management-discussion text with FinBERT.

This is a research-only intermediate output. It never trains or changes the
return/risk model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.features.score_finbert_news_sentiment import EXPECTED_LABELS, load_config, score_texts, sha256


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "finbert_news_sentiment_pilot_v1.json"


def chunk_text(text: str, size: int = 1600) -> list[str]:
    """Split a long report section into manageable, readable word chunks."""
    words = str(text).split()
    return [" ".join(words[index:index + size]) for index in range(0, len(words), size) if words[index:index + size]]


def score_sections(input_dir: Path, output_dir: Path | None = None, config_path: Path = CONFIG) -> Path:
    input_dir = Path(input_dir)
    source_metadata = json.loads((input_dir / "metadata.json").read_text(encoding="utf-8"))
    if source_metadata.get("status") != "complete_not_approved_as_model_feature":
        raise ValueError("Input is not a completed SEC-text extraction")
    table_path = input_dir / "management_discussion_sections.csv"
    sections = pd.read_csv(table_path)
    required = {"ticker", "form", "filing_date", "accession", "source_url", "section", "section_text", "scoring_text"}
    if missing := sorted(required.difference(sections.columns)):
        raise ValueError(f"Missing section columns: {missing}")
    config = load_config(config_path)
    chunks = []
    for row in sections.itertuples(index=False):
        for number, text in enumerate(chunk_text(row.scoring_text), start=1):
            chunks.append({"ticker": row.ticker, "form": row.form, "filing_date": row.filing_date, "accession": row.accession,
                           "source_url": row.source_url, "section": row.section, "chunk_number": number, "text": text})
    if not chunks:
        raise ValueError("No text chunks were available for FinBERT")
    probabilities = score_texts([row["text"] for row in chunks], model_id=config["model_id"],
                                cache_dir=ROOT / "artifacts" / "huggingface", max_length=config["max_length"], batch_size=config["batch_size"])
    for row, values in zip(chunks, probabilities):
        for label in EXPECTED_LABELS:
            row[f"{label}_probability"] = values[label]
    chunk_frame = pd.DataFrame(chunks)
    filing_frame = (chunk_frame.groupby(["ticker", "form", "filing_date", "accession", "source_url", "section"], as_index=False)
                    .agg(chunk_count=("chunk_number", "size"),
                         mean_positive_probability=("positive_probability", "mean"),
                         mean_negative_probability=("negative_probability", "mean"),
                         mean_neutral_probability=("neutral_probability", "mean")))
    filing_frame["mean_sentiment_score"] = filing_frame["mean_positive_probability"] - filing_frame["mean_negative_probability"]
    filing_frame["eligible_from_date"] = (pd.to_datetime(filing_frame["filing_date"]) + pd.Timedelta(days=1)).dt.date.astype(str)
    output_dir = Path(output_dir or input_dir / "finbert_sentiment")
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_dir}")
    output_dir.mkdir(parents=True)
    chunk_frame.drop(columns="text").to_csv(output_dir / "filing_text_chunk_sentiment.csv", index=False)
    filing_frame.to_csv(output_dir / "filing_text_sentiment.csv", index=False)
    (output_dir / "metadata.json").write_text(json.dumps({
        "schema_version": 1, "status": "complete_not_approved_as_model_feature", "model_id": config["model_id"],
        "source_sections": str(input_dir), "source_sections_sha256": sha256(table_path),
        "filing_rows": len(filing_frame), "text_chunks_scored": len(chunk_frame),
        "availability_rule": "A filing-text score is usable only from the next calendar day after the SEC filing date.",
        "limitations": ["Scores are FinBERT's reading of management disclosure, not a price forecast or newspaper-news sentiment.", "This AAPL-only pilot is not approved for the 50-stock model."],
    }, indent=2) + "\n", encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    output = score_sections(args.input_dir, args.output_dir)
    print(f"SEC filing-text FinBERT results created: {output}")
    print("These are research scores only; no prediction model was trained or changed.")


if __name__ == "__main__":
    main()
