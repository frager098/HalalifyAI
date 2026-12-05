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
MD_AND_A_TITLE = r"MANAGEMENT['’]S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS"
GE_CHAPTER_START = rf"({MD_AND_A_TITLE}\s*\(MD&A\))\.?\s+(?:(?:The|Our) consolidated|See Note)"
ISSUER_CHAPTERS = {
    # The printed MD&A chapter appears separately from the numbered SEC item.
    ("MCD", "10-K"): (
        rf"Annual Report\s+\d+\s+({MD_AND_A_TITLE})",
        r"Index to consolidated financial statements\s+Page reference",
    ),
    ("DE", "10-K"): (
        r"Table of Contents\s+(MANAGEMENT['’]S DISCUSSION AND ANALYSIS)",
        r"Table of Contents\s+DEERE\s*&\s*COMPANY\s+STATEMENTS? OF CONSOLIDATED INCOM\s*E",
    ),
    ("GE", "10-K"): (GE_CHAPTER_START, r"\bRISK FACTORS\.?\s+The following discussion"),
    ("GE", "10-Q"): (GE_CHAPTER_START, r"\bCONTROLS AND PROCEDURES\s*\.?\s+Under the direction"),
    ("XOM", "10-K"): (
        rf"\b\d{{1,3}}\s+({MD_AND_A_TITLE})\s+(?:FUNCTIONAL EARNINGS|FORWARD-LOOKING STATEMENTS)(?!\s+\d{{1,3}}\s)",
        r"\b\d{1,3}\s+MANAGEMENT['’]S REPORT ON INTERNAL CONTROL OVER FINANCIAL REPORTING\s+Management",
    ),
    ("JPM", "10-K"): (
        r"\b(INTRODUCTION)\s+JPMorgan\s*Chase\s*&\s*Co\.\s*\(NYSE\s*:\s*JPM\)",
        r"MANAGEMENT['’]S REPORT ON INTERNAL CONTROL OVER FINANCIAL REPORTING\s+(?:The\s+)?Management of JPMorgan",
    ),
    ("JPM", "10-Q"): (
        r"\b(INTRODUCTION)\s+The following is Management['’]s discussion and analysis",
        r"JPMorgan\s*Chase\s*&\s*Co\.\s+Consolidated statements of income\s*\(unaudited\)\s+Three months ended",
    ),
    ("CVX", "10-K"): (
        rf"({MD_AND_A_TITLE})(?:\s+Financial Table of Contents)?\s+Key Financial Results\s+Millions",
        r"Management['’]s Responsibility for Financial Statements\s+To the Stockholders of Chevron",
    ),
    ("MS", "10-K"): (
        rf"({MD_AND_A_TITLE})\s+Introduction\s+Morgan Stanley",
        r"Quantitative and Qualitative Disclosures about Risk\s+Risk Management Overview",
    ),
    ("MS", "10-Q"): (
        rf"({MD_AND_A_TITLE})\s+Introduction\s+Morgan Stanley",
        r"Consolidated Income Statements?\s*\(unaudited\)\s+Three Months Ended",
    ),
    ("MA", "10-K"): (
        rf"(ITEM\s+7\.\s+{MD_AND_A_TITLE})\s+The following",
        r"ITEM\s+7A\.\s+QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK\s+Market risk is",
    ),
    ("MA", "10-Q"): (
        rf"(ITEM\s+2\.\s+{MD_AND_A_TITLE})\s+The following",
        r"ITEM\s+3\.\s+QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK\s+Market risk is",
    ),
}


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


def heading_words(phrase: str) -> str:
    """Allow a filing's formatting to split a heading word across HTML tags."""
    return r"\s+".join(r"\s*".join(word) for word in phrase.split())


def section_patterns(form: str) -> tuple[re.Pattern[str], re.Pattern[str], str]:
    item = r"\bI\s*T\s*E\s*M\s+"
    separator = r"\s*(?:[.:–—-]\s*)*"
    management = heading_words("MANAGEMENT") + r".{0,30}?" + heading_words("DISCUSSION AND ANALYSIS")
    market_risk = heading_words("QUANTITATIVE AND QUALITATIVE DISCLOSURE") + r"\s*S?\s+" + heading_words("ABOUT MARKET RISK")
    financial_statements = heading_words("FINANCIAL STATEMENTS AND SUPPLEMENTARY DATA")
    if form == "10-Q":
        controls = heading_words("CONTROLS AND PROCEDURES")
        return (
            re.compile(rf"{item}2{separator}{management}", re.I),
            # Some quarterly filings place market-risk discussion within MD&A
            # and proceed directly to Item 4.
            re.compile(rf"{item}(?:3{separator}{market_risk}|4{separator}{controls})", re.I),
            "Item 2 MD&A",
        )
    if form == "10-K":
        return (
            re.compile(rf"{item}7{separator}{management}", re.I),
            # Do not stop at a sentence that merely mentions "Item 8". SEC
            # reports commonly cite that item inside MD&A. Match the actual
            # following heading wording instead.
            re.compile(
                rf"{item}(?:7\s*A{separator}{market_risk}|8{separator}{financial_statements})",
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
        for end in end_pattern.finditer(text, start.end()):
            # Some issuers quote the next item's full title inside MD&A.
            if re.match(r"[.\s]*[”’\"]", text[end.end():]):
                continue
            if re.search(r"\b(?:in|under|see|to|of|titled)\s+$", text[max(0, end.start() - 35):end.start()], re.I):
                continue
            if end.start() - start.start() >= 500:
                return text[start.start():end.start()].strip(), section_name
            # A compact first pair is typically the table of contents.
            break
    raise ValueError(f"Could not find a usable end heading for {section_name}")


def extract_filing_section(raw: bytes, form: str, ticker: str) -> tuple[str, str]:
    if ticker == "INTC":
        # Intel uses standalone chapter banners in the report body and places
        # the numbered SEC item references in an index near the end.
        html = raw.decode("utf-8-sig")
        banner = re.compile(
            r"<span\b[^>]*#ffffff[^>]*>\s*"
            r"(management['’]s discussion and analysis|(?:risk factors and )?other key information)"
            r"\s*</span>",
            re.I,
        )
        headings = list(banner.finditer(html))
        if (len(headings) == 2 and headings[0].group(1).lower().startswith("management")
                and headings[1].group(1).lower().endswith("other key information")):
            section = html_to_text(html[headings[0].start():headings[1].start()].encode("utf-8"))
            if len(section) >= 500:
                return section, "Intel MD&A chapter"
    text = html_to_text(raw)
    if (ticker, form) in ISSUER_CHAPTERS:
        begin_pattern, end_pattern = ISSUER_CHAPTERS[(ticker, form)]
        start = re.search(begin_pattern, text, re.I)
        if start:
            end = re.compile(end_pattern, re.I).search(text, start.end())
            if end and end.start() - start.end() >= 500:
                return text[start.start(1):end.start()].strip(), f"{ticker} MD&A chapter"
    if ticker == "HON" and form == "10-K":
        # Recent Honeywell reports place the standalone risk sections
        # between the performance and liquidity portions of Item 7.
        start = re.search(rf"{MD_AND_A_TITLE}\s+\(Dollars", text, re.I)
        if start:
            risk = re.compile(r"RISK FACTORS\s+Our business", re.I).search(text, start.end())
            if risk:
                liquidity = re.compile(r"LIQUIDITY AND CAPITAL RESOURCES\s*\(Dollars", re.I).search(text, risk.end())
                if liquidity:
                    end = re.compile(r"INFORMATION ABOUT OUR EXECUTIVE OFFICERS\s+The executive officers", re.I).search(
                        text, liquidity.end(),
                    )
                    if end:
                        part_one = text[start.start():risk.start()].strip()
                        part_two = text[liquidity.start():end.start()].strip()
                        return f"{part_one} {part_two}", "HON MD&A chapters"
    return extract_management_discussion(text, form)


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
    failures = []
    filings = metadata["filings"]
    for number, filing in enumerate(filings, start=1):
        ticker = filing.get("ticker", metadata.get("ticker"))
        try:
            section_text, section_name = extract_filing_section(
                (snapshot_dir / filing["file"]).read_bytes(), filing["form"], ticker,
            )
        except ValueError as exc:
            failures.append(f"{filing['file']}: {exc}")
            continue
        scoring_text, removed_characters = remove_scoring_boilerplate(section_text)
        rows.append({
            # Older one-ticker pilot snapshots stored ticker at metadata level;
            # new universe snapshots store it per filing.
            "ticker": ticker, "form": filing["form"], "filing_date": filing["filing_date"],
            "accession": filing["accession"], "source_url": filing["url"], "section": section_name,
            "section_text": section_text, "scoring_text": scoring_text,
            "section_characters": len(section_text), "boilerplate_characters_removed": removed_characters,
        })
        if len(filings) > 100 and number % 100 == 0:
            print(f"Checked MD&A boundaries in {number:,} of {len(filings):,} filings", flush=True)
    if failures:
        details = "\n".join(failures)
        raise ValueError(f"MD&A extraction failed for {len(failures)} of {len(filings)} filings:\n{details}")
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
        "extraction_method": "HTML text between SEC item headings or verified issuer-specific MD&A chapter boundaries. The scoring copy removes only documented repeated legal/website boilerplate.",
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
