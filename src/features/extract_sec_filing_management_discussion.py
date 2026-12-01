"""Extract a reviewable Management Discussion section from a passed SEC-text snapshot.

This produces intermediate text for research. It does not score text or create
a prediction-model feature.
"""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re

import pandas as pd

from src.data_pipeline.validate_sec_filing_text_snapshot import validate_snapshot


ROOT = Path(__file__).resolve().parents[2]


class TextOnlyHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def html_to_text(raw: bytes) -> str:
    parser = TextOnlyHTML()
    parser.feed(raw.decode("utf-8", errors="replace"))
    return parser.text()


def section_patterns(form: str) -> tuple[re.Pattern[str], re.Pattern[str], str]:
    if form == "10-Q":
        return (
            re.compile(r"ITEM\s+2\.?\s+MANAGEMENT.{0,180}?DISCUSSION.{0,180}?ANALYSIS", re.I),
            re.compile(r"ITEM\s+3\.?(?:\s|$)", re.I),
            "Item 2 MD&A",
        )
    if form == "10-K":
        return (
            re.compile(r"ITEM\s+7\.?\s+MANAGEMENT.{0,180}?DISCUSSION.{0,180}?ANALYSIS", re.I),
            # Do not stop at a sentence that merely mentions "Item 8". SEC
            # reports commonly cite that item inside MD&A. Match the actual
            # following heading wording instead.
            re.compile(
                r"ITEM\s+(?:7A\.?\s+QUANTITATIVE\s+AND\s+QUALITATIVE\s+DISCLOSURES\s+ABOUT\s+MARKET\s+RISK|8\.?\s+FINANCIAL\s+STATEMENTS\s+AND\s+SUPPLEMENTARY\s+DATA)",
                re.I,
            ),
            "Item 7 MD&A",
        )
    raise ValueError(f"Unsupported form: {form}")


def extract_management_discussion(text: str, form: str) -> tuple[str, str]:
    start_pattern, end_pattern, section_name = section_patterns(form)
    starts = list(start_pattern.finditer(text))
    if not starts:
        raise ValueError(f"Could not find {section_name} heading")
    # A table of contents can contain an earlier copy of the heading. The last
    # matching heading before a following Item boundary is normally the report body.
    for start in reversed(starts):
        end = end_pattern.search(text, start.end())
        if end and end.start() - start.start() >= 500:
            return text[start.start():end.start()].strip(), section_name
    raise ValueError(f"Could not find a usable end heading for {section_name}")


def remove_scoring_boilerplate(section_text: str) -> tuple[str, int]:
    """Remove only repeated legal/website paragraphs from the *scoring* copy."""
    patterns = [
        r"This Item and other sections of this Quarterly Report.*?except as required by law\. ",
        r"Available Information The Company periodically provides.*?inactive textual references only\. ",
    ]
    cleaned = section_text
    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned, flags=re.I | re.S)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, len(section_text) - len(cleaned)


def extract_sections(snapshot_dir: Path, output_dir: Path | None = None) -> Path:
    snapshot_dir = Path(snapshot_dir)
    validation = validate_snapshot(snapshot_dir)
    if validation["status"] != "passed":
        raise ValueError("SEC filing-text snapshot did not pass validation")
    metadata = json.loads((snapshot_dir / "metadata.json").read_text(encoding="utf-8"))
    rows = []
    for filing in metadata["filings"]:
        text = html_to_text((snapshot_dir / filing["file"]).read_bytes())
        section_text, section_name = extract_management_discussion(text, filing["form"])
        scoring_text, removed_characters = remove_scoring_boilerplate(section_text)
        rows.append({
            # Older one-ticker pilot snapshots stored ticker at metadata level;
            # new universe snapshots store it per filing.
            "ticker": filing.get("ticker", metadata.get("ticker")), "form": filing["form"], "filing_date": filing["filing_date"],
            "accession": filing["accession"], "source_url": filing["url"], "section": section_name,
            "section_text": section_text, "scoring_text": scoring_text,
            "section_characters": len(section_text), "boilerplate_characters_removed": removed_characters,
        })
    output_dir = Path(output_dir or ROOT / "data" / "interim" / "sec_filing_text" / snapshot_dir.name)
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_dir}")
    output_dir.mkdir(parents=True)
    frame = pd.DataFrame(rows).sort_values("filing_date")
    frame.to_csv(output_dir / "management_discussion_sections.csv", index=False)
    (output_dir / "metadata.json").write_text(json.dumps({
        "schema_version": 1, "status": "complete_not_approved_as_model_feature", "source_snapshot": snapshot_dir.name,
        "source_validation": "passed", "filing_rows": len(frame), "tickers": sorted(frame["ticker"].unique().tolist()),
        "availability_rule": metadata["config"]["availability_rule"],
        "extraction_method": "HTML text followed by Item 2 or Item 7 heading extraction; original text retained. The scoring copy removes only documented repeated legal/website boilerplate.",
        "limitations": metadata["config"]["limitations"],
    }, indent=2) + "\n", encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    output = extract_sections(args.snapshot_dir, args.output_dir)
    print(f"Management-discussion table created: {output}")
    print("Next: manually review the small pilot sections before FinBERT scoring.")


if __name__ == "__main__":
    main()
