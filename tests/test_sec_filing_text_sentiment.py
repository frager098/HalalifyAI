import json

from src.data_pipeline.collect_sec_filing_text_snapshot import select_filings
from src.data_pipeline.validate_sec_filing_text_snapshot import is_sec_html_or_inline_xbrl
from src.features.extract_sec_filing_management_discussion import extract_management_discussion
from src.features.score_sec_filing_text_sentiment import chunk_text


def test_select_filings_uses_filing_date_and_forms():
    submissions = {"filings": {"recent": {
        "form": ["10-Q", "8-K", "10-K"], "filingDate": ["2024-02-02", "2024-03-01", "2024-11-01"],
        "accessionNumber": ["a", "b", "c"], "primaryDocument": ["q.htm", "eight.htm", "k.htm"],
    }}}
    config = {"forms": ["10-Q", "10-K"], "filing_start": "2024-01-01", "filing_end": "2024-12-31"}
    assert [row["form"] for row in select_filings(submissions, config)] == ["10-Q", "10-K"]


def test_extract_10q_item_2_body_not_table_of_contents():
    text = "ITEM 2. MANAGEMENT DISCUSSION AND ANALYSIS contents ITEM 3. " + "x" * 600 + " ITEM 2. MANAGEMENT DISCUSSION AND ANALYSIS " + "body " * 150 + " ITEM 3. QUANTITATIVE DISCLOSURES"
    extracted, section = extract_management_discussion(text, "10-Q")
    assert section == "Item 2 MD&A"
    assert extracted.startswith("ITEM 2") and "body" in extracted


def test_extract_10k_item_7_body():
    text = ("ITEM 7. MANAGEMENT DISCUSSION AND ANALYSIS " + "body " * 100
            + " Item 8 of this Form 10-K is mentioned here. " + "body " * 100
            + " ITEM 7A. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK")
    extracted, section = extract_management_discussion(text, "10-K")
    assert section == "Item 7 MD&A"
    assert "body" in extracted


def test_chunk_text_preserves_all_words_in_order():
    chunks = chunk_text("one two three four five", size=2)
    assert chunks == ["one two", "three four", "five"]


def test_validator_accepts_xml_prefixed_inline_xbrl():
    content = b"<?xml version='1.0'?>\n<!-- filing -->\n<html xmlns:ix='http://www.xbrl.org/2013/inlineXBRL'>"
    assert is_sec_html_or_inline_xbrl(content)
