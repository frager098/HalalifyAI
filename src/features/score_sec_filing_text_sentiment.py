"""Score reviewed SEC management-discussion text with FinBERT.

This is a research-only intermediate output. It never trains or changes the
return/risk model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from src.features.score_finbert_news_sentiment import EXPECTED_LABELS, load_config, load_finbert, sha256


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "sec_filing_text_finbert_scoring_v1.json"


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


def compile_openvino_model(torch, model, example_inputs, device: str):
    """Compile the same FinBERT weights and logits for optional GPU inference."""
    import openvino as ov

    class FinBertLogits(torch.nn.Module):
        def __init__(self, classifier):
            super().__init__()
            self.classifier = classifier

        def forward(self, input_ids, attention_mask):
            return self.classifier(input_ids=input_ids, attention_mask=attention_mask).logits

    model.set_attn_implementation("eager")
    core = ov.Core()
    if device not in core.available_devices:
        raise RuntimeError(f"OpenVINO device {device} unavailable. Detected: {core.available_devices}")
    graph = ov.convert_model(
        FinBertLogits(model).eval(), example_input=example_inputs,
        input=[tuple(tensor.shape) for tensor in example_inputs],
    )
    return core.compile_model(graph, device, {"INFERENCE_PRECISION_HINT": ov.Type.f32, "PERFORMANCE_HINT": "LATENCY"})


def write_checkpoint(path: Path, identity: dict, scores: list[dict[str, float]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
        json.dump({"identity": identity, "scores": scores}, temporary, allow_nan=False)
    Path(temporary.name).replace(path)


def score_windows(windows: list[list[int]], *, torch, tokenizer, model, batch_size: int,
                  max_length: int, openvino_device: str | None = None,
                  checkpoint_path: Path | None = None, run_identity: dict | None = None) -> list[dict[str, float]]:
    id_to_label = {int(key): str(value).lower() for key, value in model.config.id2label.items()}
    if len(id_to_label) != len(EXPECTED_LABELS) or set(id_to_label.values()) != EXPECTED_LABELS:
        raise RuntimeError(f"Unexpected FinBERT labels: {id_to_label}")

    scores = []
    identity = {**(run_identity or {}), "window_count": len(windows)}
    if checkpoint_path and checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if checkpoint["identity"] != identity:
            raise ValueError(f"Scoring checkpoint has different inputs or settings: {checkpoint_path}")
        scores = checkpoint["scores"]
        if len(scores) > len(windows) or (len(scores) != len(windows) and len(scores) % batch_size):
            raise ValueError(f"Invalid score count in checkpoint: {checkpoint_path}")
        print(f"Resuming from {len(scores):,} of {len(windows):,} saved windows", flush=True)
    compiled = None
    with torch.no_grad():
        for start in range(len(scores), len(windows), batch_size):
            batch = windows[start:start + batch_size]
            if openvino_device:
                # Keep one compiled shape. Repeat an input to fill the last
                # batch, then discard scores for those repeated rows.
                padded_batch = batch + [batch[0]] * (batch_size - len(batch))
                encoded = tokenizer.pad({"input_ids": padded_batch}, padding="max_length",
                                        max_length=max_length, return_attention_mask=True, return_tensors="pt")
                inputs = (encoded["input_ids"], encoded["attention_mask"])
                if compiled is None:
                    print(f"Compiling FinBERT on OpenVINO {openvino_device}", flush=True)
                    compiled = compile_openvino_model(torch, model, inputs, openvino_device)
                logits = torch.from_numpy(compiled([tensor.numpy() for tensor in inputs])[0])[:len(batch)]
            else:
                encoded = tokenizer.pad({"input_ids": batch}, padding=True,
                                        return_attention_mask=True, return_tensors="pt")
                logits = model(**encoded).logits
            probabilities = torch.softmax(logits, dim=1).cpu().tolist()
            scores.extend({id_to_label[index]: value for index, value in enumerate(row)} for row in probabilities)
            completed = start + len(batch)
            if completed == len(windows) or (start // batch_size + 1) % 25 == 0:
                if checkpoint_path:
                    write_checkpoint(checkpoint_path, identity, scores)
                if len(windows) > 500:
                    print(f"Scored {completed:,} of {len(windows):,} FinBERT windows", flush=True)
    return scores


def score_sections(input_dir: Path, output_dir: Path | None = None, config_path: Path = CONFIG,
                   *, openvino_device: str | None = None, checkpoint_path: Path | None = None) -> Path:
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
    revision = config.get("model_revision")
    if checkpoint_path and not revision:
        raise ValueError("Checkpointing requires a pinned FinBERT model revision")
    source_hash = sha256(table_path)
    inference_backend = f"OpenVINO {openvino_device} f32" if openvino_device else "PyTorch"
    torch, tokenizer, model = load_finbert(config["model_id"], ROOT / "artifacts" / "huggingface", revision)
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
                                  batch_size=config["batch_size"], max_length=max_length,
                                  openvino_device=openvino_device, checkpoint_path=checkpoint_path,
                                  run_identity={"sections_sha256": source_hash, "config_sha256": sha256(config_path),
                                                "backend": inference_backend, "windowing_version": 1})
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
        "model_revision": revision or getattr(model.config, "_commit_hash", None),
        "inference_backend": inference_backend,
        "source_sections": str(input_dir), "source_sections_sha256": source_hash,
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
    parser.add_argument("--openvino-device", choices=["GPU"], help="Optional local Intel GPU acceleration")
    parser.add_argument("--checkpoint", type=Path, help="Save progress here and resume with the same command")
    args = parser.parse_args()
    output = score_sections(args.input_dir, args.output_dir, openvino_device=args.openvino_device,
                            checkpoint_path=args.checkpoint)
    print(f"SEC filing-text FinBERT results created: {output}")
    print("These are research scores only; no prediction model was trained or changed.")


if __name__ == "__main__":
    main()
