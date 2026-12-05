"""Score reviewed SEC management-discussion text with FinBERT.

This is a research-only intermediate output. It never trains or changes the
return/risk model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.features.score_finbert_news_sentiment import EXPECTED_LABELS, load_config, load_finbert, sha256


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "finbert_news_sentiment_pilot_v1.json"


FILING_KEYS = ["ticker", "form", "filing_date", "accession", "source_url", "section"]


def tokenize_windows(text: str, tokenizer, max_length: int) -> list[list[int]]:
    """Keep every input token and reserve room for FinBERT's special tokens."""
    cls_id, sep_id = tokenizer.cls_token_id, tokenizer.sep_token_id
    if cls_id is None or sep_id is None:
        raise ValueError("Expected FinBERT's BERT classification and separator tokens")
    # FinBERT single sequences use [CLS] text [SEP].
    capacity = max_length - 2
    if capacity <= 0:
        raise ValueError("FinBERT input length leaves no room for filing text")
    token_ids = tokenizer(text, add_special_tokens=False, truncation=False, verbose=False)["input_ids"]
    return [
        [cls_id, *token_ids[start:start + capacity], sep_id]
        for start in range(0, len(token_ids), capacity)
    ]


def score_windows(windows: list[list[int]], *, torch, tokenizer, model, batch_size: int) -> list[dict[str, float]]:
    id_to_label = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    if len(id_to_label) != len(EXPECTED_LABELS) or set(id_to_label.values()) != EXPECTED_LABELS:
        raise RuntimeError(f"Unexpected FinBERT labels: {id_to_label}")

    scores = []
    with torch.no_grad():
        for start in range(0, len(windows), batch_size):
            batch = windows[start:start + batch_size]
            encoded = tokenizer.pad({"input_ids": batch}, padding=True,
                                    return_attention_mask=True, return_tensors="pt")
            probabilities = torch.softmax(model(**encoded).logits, dim=1).cpu().tolist()
            scores.extend({id_to_label[index]: value for index, value in enumerate(row)} for row in probabilities)
    return scores


def score_sections(input_dir: Path, output_dir: Path | None = None, config_path: Path = CONFIG) -> Path:
    input_dir = Path(input_dir)
    output_dir = Path(output_dir or input_dir / "finbert_sentiment")
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_dir}")
    source_metadata = json.loads((input_dir / "metadata.json").read_text(encoding="utf-8"))
    if (source_metadata.get("status") != "complete_not_approved_as_model_feature"
            or source_metadata.get("source_validation") != "passed"):
        raise ValueError("Input is not a completed SEC-text extraction")
    table_path = input_dir / "management_discussion_sections.csv"
    sections = pd.read_csv(table_path, dtype=str, keep_default_na=False)
    required = set(FILING_KEYS) | {"section_text"}
    if missing := sorted(required.difference(sections.columns)):
        raise ValueError(f"Missing section columns: {missing}")
    text_column = "scoring_text" if "scoring_text" in sections else "section_text"
    if sections.empty or len(sections) != source_metadata.get("filing_rows"):
        raise ValueError("The section count does not match the extraction metadata")
    if sections.duplicated(["ticker", "accession"]).any():
        raise ValueError("Expected one section per ticker and accession")
    if any(sections[column].str.strip().eq("").any() for column in [*FILING_KEYS, text_column]):
        raise ValueError("Filing identifiers, provenance and scoring text must be present on every row")
    if not sections["filing_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all():
        raise ValueError("Filing dates must use YYYY-MM-DD")
    pd.to_datetime(sections["filing_date"], format="%Y-%m-%d", errors="raise")

    config = load_config(config_path)
    torch, tokenizer, model = load_finbert(config["model_id"], ROOT / "artifacts" / "huggingface")
    max_length = config["max_length"]
    if max_length > min(tokenizer.model_max_length, model.config.max_position_embeddings):
        raise ValueError("Configured input length exceeds the FinBERT context window")
    chunks = []
    windows = []
    for row in sections.to_dict("records"):
        filing_windows = tokenize_windows(row[text_column], tokenizer, max_length)
        if not filing_windows:
            raise ValueError(f"No scoreable tokens for filing {row['accession']}")
        for number, window in enumerate(filing_windows, start=1):
            chunks.append({**{key: row[key] for key in FILING_KEYS}, "chunk_number": number})
            windows.append(window)
    probabilities = score_windows(windows, torch=torch, tokenizer=tokenizer, model=model,
                                  batch_size=config["batch_size"])
    for row, values in zip(chunks, probabilities, strict=True):
        for label in EXPECTED_LABELS:
            row[f"{label}_probability"] = values[label]
    chunk_frame = pd.DataFrame(chunks)
    filing_frame = (chunk_frame.groupby(FILING_KEYS, as_index=False)
                    .agg(chunk_count=("chunk_number", "size"),
                         mean_positive_probability=("positive_probability", "mean"),
                         mean_negative_probability=("negative_probability", "mean"),
                         mean_neutral_probability=("neutral_probability", "mean")))
    filing_frame["mean_sentiment_score"] = filing_frame["mean_positive_probability"] - filing_frame["mean_negative_probability"]
    filing_frame["eligible_from_date"] = (pd.to_datetime(filing_frame["filing_date"]) + pd.Timedelta(days=1)).dt.date.astype(str)
    output_dir.mkdir(parents=True)
    chunk_frame.to_csv(output_dir / "filing_text_chunk_sentiment.csv", index=False)
    filing_frame.to_csv(output_dir / "filing_text_sentiment.csv", index=False)
    (output_dir / "metadata.json").write_text(json.dumps({
        "schema_version": 2, "status": "complete_not_approved_as_model_feature", "model_id": config["model_id"],
        "source_sections": str(input_dir), "source_sections_sha256": sha256(table_path),
        "filing_rows": len(filing_frame), "text_chunks_scored": len(chunk_frame),
        "scoring_text_column": text_column, "max_input_tokens": max_length,
        "scoring_method": "Non-overlapping tokenizer windows with no truncation; equal-weight mean of window probabilities.",
        "availability_rule": "A filing-text score is usable only from the next calendar day after the SEC filing date.",
        "limitations": ["Scores reflect the language in management disclosures.", "SEC sentiment is research-only and excluded from the current predictors."],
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
