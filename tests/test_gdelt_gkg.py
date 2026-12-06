import csv
from datetime import date

import pytest
import pandas as pd

from src.data_pipeline.download_gdelt_gkg_results import BigQueryResults
from src.data_pipeline.read_gdelt_gkg import EXPORT_COLUMNS, export_query, read_gkg_export
from src.features.build_gkg_sentiment_backfill import apply_gkg_tone, combine_news


ALIASES = {"aliases": {"LOW": ["Lowe's"], "MSFT": ["Microsoft"]}, "ambiguous_aliases": []}
DAY = date(2024, 8, 13)


def test_gkg_query_uses_archive_id_and_includes_end_of_new_york_day():
    query = export_query(ALIASES, DAY, DAY)
    assert "SUBSTR(GKGRECORDID, 1, 14)" in query
    assert "DATE_ADD(DATE '2024-08-13', INTERVAL 2 DAY)" in query
    assert "COUNTIF(record_type = 'article')" in query
    assert "Lowe's" in query


def test_gkg_reader_uses_earliest_archive_record_and_checks_export_row_counts(tmp_path):
    path = tmp_path / "query.csv"
    article = {
        "record_type": "article", "ny_date": DAY.isoformat(), "url": "https://example.com/company",
        "title": "Lowe&#x2019;s opens a store",
    }
    inventory = {"record_type": "coverage", "ny_date": DAY.isoformat(), "source_rows": 1000,
                 "batches": 95, "candidate_rows": 2}
    entries = [
        {**article, "gkg_record_id": "20240814011500-2", "title": "Lowe's shuts a store"},
        {**article, "gkg_record_id": "20240813131500-1"},
        inventory,
    ]

    def write(rows):
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=sorted(EXPORT_COLUMNS))
            writer.writeheader()
            writer.writerows(rows)

    write(entries)
    rows, coverage = read_gkg_export([path], ALIASES, DAY, DAY)
    assert len(rows) == 1
    assert rows[0]["title"] == "Lowe's opens a store"
    assert rows[0]["eligible_from_date"] == "2024-08-14"
    assert coverage["batch_status_by_new_york_date"] == {"2024-08-13": {200: 95}}
    with pytest.raises(ValueError, match="missing|no batch evidence"):
        read_gkg_export([path], ALIASES, DAY, date(2024, 8, 14))

    write(entries[1:])
    with pytest.raises(ValueError, match="Incomplete GDELT result"):
        read_gkg_export([path], ALIASES, DAY, DAY)


def test_gkg_tone_uses_provider_scale_and_preserves_missing_scores():
    rows = [
        {"ticker": "LOW", "gdelt_tone": -6.5, "news_exclusion_reason": ""},
        {"ticker": "LOW", "gdelt_tone": None, "news_exclusion_reason": ""},
        {"ticker": "MSFT", "gdelt_tone": 15.0, "news_exclusion_reason": "repeated_headline"},
    ]
    assert apply_gkg_tone(rows) == {"LOW": 1}
    assert rows[0]["sentiment_score"] == -0.065
    assert rows[1]["news_exclusion_reason"] == "missing_or_invalid_gkg_tone"
    assert "sentiment_score" not in rows[2]


def test_same_market_session_uses_document_weights_across_annual_exports():
    daily = pd.DataFrame({"gdelt_tone_sum": [0.0], "gdelt_document_count": [0], "gdelt_archive_batches": [0]})
    for mean, count in [(0.2, 1), (-0.2, 3)]:
        combine_news(daily, pd.DataFrame({
            "gdelt_sentiment": [mean], "gdelt_document_count": [count], "gdelt_archive_batches": [96],
        }))
    assert daily.loc[0, "gdelt_tone_sum"] / daily.loc[0, "gdelt_document_count"] == pytest.approx(-0.1)
    assert daily.loc[0, "gdelt_archive_batches"] == 192


def test_bigquery_reader_continues_after_response_has_fewer_rows_than_requested(tmp_path, monkeypatch):
    client = BigQueryResults("sandbox-project", "fake-credential")

    def get_result(job, start, limit):
        if limit == 0:
            return {"jobComplete": True, "schema": {"fields": [{"name": "id"}]}, "totalRows": "5"}
        return {"rows": [{"f": [{"v": str(index)}]} for index in range(start, min(start + 2, 5))]}

    monkeypatch.setattr(client, "result", get_result)
    path = tmp_path / "2020.csv"
    client.download(2020, "test-job", path)
    assert path.read_text(encoding="utf-8").splitlines() == ["id", "0", "1", "2", "3", "4"]
