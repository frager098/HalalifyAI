import gzip
import json

import pandas as pd

from src.data_pipeline.collect_sec_filing_text_snapshot import select_filings
from src.data_pipeline.read_gdelt_article_list import read_archive
from src.data_pipeline.validate_sec_filing_text_snapshot import is_sec_html_or_inline_xbrl
from src.features.build_daily_event_sentiment import build_daily, extract_8k_items


def test_select_amended_8k_and_keep_event_provenance():
    selected = select_filings(
        {
            "form": ["8-K", "8-K/A"],
            "filingDate": ["2024-01-01", "2024-01-02"],
            "accessionNumber": ["0000000001-24-000001", "0000000001-24-000002"],
            "primaryDocument": ["one.htm", "two.htm"],
            "items": ["2.02", "1.05,9.01"],
            "acceptanceDateTime": ["2024-01-01T20:00:00Z", "2024-01-02T21:00:00Z"],
        },
        {"forms": ["8-K", "8-K/A"], "items": ["1.05", "5.02"],
         "filing_start": "2020-01-01", "filing_end": "2025-12-31"},
    )
    assert [row["form"] for row in selected] == ["8-K/A"]
    assert selected[0]["items"] == "1.05"
    assert selected[0]["accepted_at_utc"] == "2024-01-02T21:00:00+00:00"


def test_8k_extraction_skips_contents_and_other_items():
    raw = b"""
    <html><p>Item 5.02 Management Changes 4</p><p>Item 9.01 Exhibits 5</p>
    <p><b>Item</b> <b>5.02</b> Departure of Directors or Certain Officers.</p>
    <p>The company announced a new chief financial officer who will start on Monday and take over
    from the previous chief financial officer following a planned succession.</p>
    <p>Item 9.01 Exhibits. An unrelated attachment.</p></html>
    """
    sections = extract_8k_items(raw, {"5.02", "1.05"})
    assert set(sections) == {"5.02"}
    assert "planned succession" in sections["5.02"]
    assert "Exhibits" not in sections["5.02"]


def test_sec_primary_document_may_use_an_sgml_wrapper():
    assert is_sec_html_or_inline_xbrl(b"<DOCUMENT>\n<TYPE>8-K\n<TEXT>\n<HTML><P>Report</P></HTML>")
    assert not is_sec_html_or_inline_xbrl(b"<html><p>Request blocked</p></html>")


def test_gdelt_keeps_gap_and_uses_later_timestamp(tmp_path):
    minutes = ["20240802210000", "20240802210100", "20240802210200"]
    (tmp_path / "requests.json").write_text(json.dumps([
        {"minute": minute, "status": status} for minute, status in zip(minutes, [200, 200, 404])
    ]))
    headline = {
        "lang": "en", "title": "Apple earnings rose", "desc": "", "date": "2024-08-03T06:00:00Z",
        "url": "https://example.com/news?utm_source=x",
    }
    for minute in minutes[:2]:
        with gzip.open(tmp_path / f"{minute}.gal.json.gz", "wt", encoding="utf-8") as stream:
            stream.write(json.dumps(headline) + "\n")
            stream.write(json.dumps({**headline, "title": "Apple pie recipe", "url": "https://example.com/pie"}) + "\n")
    articles, coverage = read_archive(
        tmp_path, {"aliases": {"AAPL": ["Apple"], "MSFT": ["Microsoft"]}, "ambiguous_aliases": ["Apple"]},
    )
    assert len(articles) == 1
    assert articles[0]["eligible_from_date"] == "2024-08-04"
    assert articles[0]["reported_after_batch"]
    assert coverage["batch_status_counts"] == {200: 2, 404: 1}
    assert coverage["tickers"]["MSFT"]["matched_articles"] == 0


def test_daily_scores_join_once_and_keep_unobserved_days_missing():
    market = pd.DataFrame({"ticker": ["AAPL", "AAPL", "AAPL", "MSFT"],
                           "session_date": ["2024-08-02", "2024-08-05", "2024-08-06", "2024-08-06"]})
    daily = build_daily(market, [
        {"ticker": "AAPL", "eligible_from_date": "2024-08-03", "source": "sec_8k", "sentiment_score": 0.4},
        {"ticker": "AAPL", "eligible_from_date": "2024-08-04", "source": "gdelt", "sentiment_score": -0.1},
        {"ticker": "AAPL", "eligible_from_date": "2024-08-04", "source": "gdelt", "sentiment_score": 0.9,
         "news_exclusion_reason": "quote_or_catalog_page"},
        {"ticker": "MSFT", "eligible_from_date": "2024-08-03", "source": "gdelt", "sentiment_score": 0.6},
    ], {"2024-08-02": {200: 2, 404: 1}})
    monday = daily.iloc[1]
    assert monday["session_date"] == pd.Timestamp("2024-08-05")
    assert monday["sec_8k_sentiment"] == 0.4
    assert monday["gdelt_sentiment"] == -0.1
    assert monday["gdelt_archive_batches"] == 2
    assert daily["gdelt_document_count"].tolist() == [0, 1, 0, 0]
    assert daily["gdelt_sentiment"].isna().sum() == 3
