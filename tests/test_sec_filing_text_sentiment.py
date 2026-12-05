import json
from types import SimpleNamespace

from src.data_pipeline.collect_sec_filing_text_snapshot import build_filing_plan, select_filings
from src.data_pipeline.validate_sec_filing_text_snapshot import is_sec_html_or_inline_xbrl
from src.features.extract_sec_filing_management_discussion import extract_management_discussion, remove_scoring_boilerplate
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
