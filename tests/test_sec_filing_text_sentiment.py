import json
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from src.data_pipeline import collect_sec_filing_text_snapshot as sec_collection
from src.data_pipeline.collect_sec_filing_text_snapshot import build_filing_plan, select_filings
from src.data_pipeline.validate_sec_filing_text_snapshot import is_sec_html_or_inline_xbrl
from src.features.extract_sec_filing_management_discussion import (
    extract_filing_section,
    extract_management_discussion,
    remove_scoring_boilerplate,
)
from src.features import score_sec_filing_text_sentiment as sec_sentiment


def test_select_filings_uses_filing_date_and_forms():
    submissions = {"filings": {"recent": {
        "form": ["10-Q", "8-K", "10-K"], "filingDate": ["2024-02-02", "2024-03-01", "2024-11-01"],
        "accessionNumber": ["0000320193-24-000006", "0000320193-24-000041", "0000320193-24-000123"],
        "primaryDocument": ["q.htm", "eight.htm", "k.htm"],
    }}}
    config = {"forms": ["10-Q", "10-K"], "filing_start": "2024-01-01", "filing_end": "2024-12-31"}
    assert [row["form"] for row in select_filings(submissions, config)] == ["10-Q", "10-K"]


def test_filing_plan_reads_overlapping_saved_archive_and_deduplicates(tmp_path):
    archive_name = "CIK0000320193-submissions-001.json"
    recent = {
        "form": ["10-K"], "filingDate": ["2024-11-01"],
        "accessionNumber": ["0000320193-24-000123"], "primaryDocument": ["k.htm"],
    }
    archived = {**recent,
        "form": ["10-Q", "10-K"], "filingDate": ["2024-02-02", "2024-11-01"],
        "accessionNumber": ["0000320193-24-000006", "0000320193-24-000123"],
        "primaryDocument": ["q.htm", "k.htm"],
    }
    (tmp_path / "AAPL_submissions.json").write_text(json.dumps({
        "cik": 320193, "filings": {"recent": recent, "files": [
            {"name": archive_name, "filingFrom": "2023-01-01", "filingTo": "2024-11-01"},
            {"name": "unused.json", "filingFrom": "2010-01-01", "filingTo": "2023-12-31"},
        ]},
    }))
    history = tmp_path / "submissions_history"
    history.mkdir()
    (history / f"AAPL_{archive_name}").write_text(json.dumps(archived))

    config = {"tickers": ["AAPL"], "forms": ["10-Q", "10-K"],
              "filing_start": "2024-01-01", "filing_end": "2024-12-31"}
    filings = build_filing_plan(tmp_path, config)
    assert [row["form"] for row in filings] == ["10-Q", "10-K"]
    assert [row["source_index"] for row in filings] == [
        f"submissions_history/AAPL_{archive_name}", "AAPL_submissions.json",
    ]


def test_resume_downloads_only_missing_filing(tmp_path, monkeypatch):
    stamp = "20261205T182109Z"
    staging = tmp_path / f".{stamp}.staging"
    staging.mkdir()
    html = b"<!doctype html><html>SEC filing</html>"
    (staging / "AAPL_2024-02-02_10-Q_000032019324000006.html").write_bytes(html)
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"ticker": "AAPL", "forms": ["10-Q", "10-K"], "request_delay_seconds": 0.25}))
    plan = [
        {"ticker": "AAPL", "cik": "0000320193", "form": "10-Q", "filing_date": "2024-02-02",
         "accession": "0000320193-24-000006", "primary_document": "first.htm"},
        {"ticker": "AAPL", "cik": "0000320193", "form": "10-K", "filing_date": "2024-11-01",
         "accession": "0000320193-24-000123", "primary_document": "second.htm"},
    ]
    monkeypatch.setattr(sec_collection, "build_filing_plan", lambda *args: plan)
    fetched = []

    def fetch(url, *args):
        fetched.append(url)
        return html

    monkeypatch.setattr(sec_collection, "fetch_filing", fetch)
    output = sec_collection.collect_snapshot(tmp_path, tmp_path, config, "test@example.com", resume=stamp)
    assert len(fetched) == 1 and fetched[0].endswith("/second.htm")
    assert len(json.loads((output / "metadata.json").read_text())["filings"]) == 2


def test_extract_10q_item_2_body_not_table_of_contents():
    boundary = " ITEM 3. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK "
    text = ("ITEM 2. MANAGEMENT DISCUSSION AND ANALYSIS contents" + boundary
            + "x" * 600 + " ITEM 2. MANAGEMENT DISCUSSION AND ANALYSIS " + "body " * 150
            + "See Item 3 of this Form 10-Q. Important later text." + boundary)
    extracted, section = extract_management_discussion(text, "10-Q")
    assert section == "Item 2 MD&A"
    assert extracted.startswith("ITEM 2") and "Important later text" in extracted


def test_extract_quarter_with_split_item_heading_and_no_item_3():
    text = ("I TEM 2 . - MANAGEMENT'S DISCUSSION AND ANALYSIS "
            + "Management describes operations. " * 30 + " ITEM 4. Controls and Procedures")
    extracted, label = extract_management_discussion(text, "10-Q")
    assert label == "Item 2 MD&A"
    assert extracted.endswith("Management describes operations.")


def test_extract_10k_item_7_body():
    text = ("ITEM 7. MANAGEMENT DISCUSSION AND ANALYSIS " + "body " * 100
            + ' See “Part II, Item 8: Financial Statements and Supplementary Data.” '
            + "Continued management discussion. " + "body " * 100
            + " ITEM 7A. QUANTITATIVE AND QUALITAT IVE DISCLOSURE ABOUT MARKET RISK")
    extracted, section = extract_management_discussion(text, "10-K")
    assert section == "Item 7 MD&A"
    assert "Continued management discussion" in extracted


def test_intel_extracts_actual_chapter_before_item_cross_reference():
    raw = (
        '<span style="color:#0068b5">Management\'s Discussion and Analysis</span>'
        '<span style="color:#ffffff">Management\'s Discussion and Analysis</span>'
        '<p>' + "Management discusses operations. " * 25 + '</p>'
        '<span style="color:#ffffff">Risk Factors and Other Key Information</span>'
        '<p>Item 7. Management\'s Discussion and Analysis. Index only.</p>'
    ).encode()
    extracted, label = extract_filing_section(raw, "10-K", "INTC")
    assert label == "Intel MD&A chapter"
    assert "Management discusses operations" in extracted
    assert "Risk Factors" not in extracted


def test_honeywell_keeps_both_management_discussion_parts():
    raw = (
        "MANAGEMENT'S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION AND RESULTS OF OPERATIONS (Dollars) "
        + "Business results and operating performance. " * 20
        + "RISK FACTORS Our business has risks. The separate risk chapter ends here. "
        + "LIQUIDITY AND CAPITAL RESOURCES (Dollars) " + "Funding and capital plans. " * 20
        + "INFORMATION ABOUT OUR EXECUTIVE OFFICERS The executive officers are listed below."
    ).encode()
    extracted, label = extract_filing_section(raw, "10-K", "HON")
    assert label == "HON MD&A chapters"
    assert "Business results" in extracted and "Funding and capital plans" in extracted
    assert "separate risk chapter" not in extracted


def test_mastercard_keeps_discussion_before_repeated_page_heading():
    title = "Item 2. Management’s Discussion and Analysis of Financial Condition and Results of Operations"
    raw = (
        f"{title} 20 Item 3. Quantitative and Qualitative Disclosures About Market Risk 40 "
        f"{title} The following discussion starts the body. "
        + "Early discussion of operating results. " * 20
        + f"{title} Later discussion of debt. " + "Details. " * 100
        + "Item 3. Quantitative and Qualitative Disclosures About Market Risk Market risk is a separate topic."
    ).encode()
    extracted, label = extract_filing_section(raw, "10-Q", "MA")
    assert label == "MA MD&A chapter"
    assert "Early discussion" in extracted and "Later discussion" in extracted
    assert "separate topic" not in extracted


class FakeTokenizer:
    model_max_length = 5
    cls_token_id = 101
    sep_token_id = 102

    def __call__(self, text, *, add_special_tokens, truncation, verbose):
        assert not add_special_tokens and not truncation
        return {"input_ids": [int(token) for token in text.split()]}


def test_token_windows_preserve_all_tokens_and_fit_model_limit():
    assert sec_sentiment.tokenize_windows("1 2 3 4 5 6 7", FakeTokenizer(), 5) == [
        [101, 1, 2, 3, 102], [101, 4, 5, 6, 102], [101, 7, 102],
    ]


def test_completed_checkpoint_reuses_scores_only_when_identity_matches(tmp_path):
    checkpoint = tmp_path / "checkpoint.json"
    scores = [{"positive": 0.5, "negative": 0.25, "neutral": 0.25}]
    sec_sentiment.write_checkpoint(checkpoint, {"input": "original", "window_count": 1}, scores)
    model = SimpleNamespace(config=SimpleNamespace(id2label={0: "positive", 1: "negative", 2: "neutral"}))
    args = {
        "torch": SimpleNamespace(no_grad=nullcontext), "tokenizer": None, "model": model,
        "batch_size": 2, "max_length": 5, "checkpoint_path": checkpoint,
    }
    assert sec_sentiment.score_windows([[101, 1, 102]], run_identity={"input": "original"}, **args) == scores
    with pytest.raises(ValueError, match="different inputs or settings"):
        sec_sentiment.score_windows([[101, 1, 102]], run_identity={"input": "changed"}, **args)


def test_score_sections_accepts_original_apple_export_schema(tmp_path, monkeypatch):
    (tmp_path / "metadata.json").write_text(json.dumps({
        "status": "complete_not_approved_as_model_feature", "source_validation": "passed", "filing_rows": 1,
    }))
    (tmp_path / "management_discussion_sections.csv").write_text(
        "ticker,form,filing_date,accession,source_url,section,section_text\n"
        "AAPL,10-Q,2024-02-02,0000320193-24-000006,https://example.com/filing,Item 2 MD&A,1 2 3 4\n"
    )
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"model_id": "fixture", "max_length": 5, "batch_size": 2}))
    model = SimpleNamespace(config=SimpleNamespace(max_position_embeddings=5))
    monkeypatch.setattr(sec_sentiment, "load_finbert", lambda *args: (None, FakeTokenizer(), model))

    def fake_scores(windows, **kwargs):
        assert windows == [[101, 1, 2, 3, 102], [101, 4, 102]]
        return [{"positive": 0.5, "negative": 0.25, "neutral": 0.25}] * 2

    monkeypatch.setattr(sec_sentiment, "score_windows", fake_scores)
    output = sec_sentiment.score_sections(tmp_path, config_path=config)
    summary = (output / "filing_text_sentiment.csv").read_text()
    assert "Item 2 MD&A,2,0.5,0.25,0.25,0.25,2024-02-03" in summary
    metadata = json.loads((output / "metadata.json").read_text())
    assert metadata["scoring_text_column"] == "section_text"


def test_boilerplate_removal_preserves_business_text():
    text = ("Item 2. Management’s Discussion This Item and other sections of this Quarterly Report "
            "contain forward-looking statements except as required by law. Sales increased 10% due to Services.")
    cleaned, removed = remove_scoring_boilerplate(text)
    assert "forward-looking" not in cleaned
    assert "Sales increased 10%" in cleaned
    assert removed > 0


def test_validator_accepts_xml_prefixed_inline_xbrl():
    content = b"<?xml version='1.0'?>\n<!-- filing -->\n<html xmlns:ix='http://www.xbrl.org/2013/inlineXBRL'>"
    assert is_sec_html_or_inline_xbrl(content)
