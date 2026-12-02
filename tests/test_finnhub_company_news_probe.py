import gzip
import json

import pytest

from src.data_pipeline.probe_finnhub_company_news import parse_articles, probe, request_articles


def test_parse_articles_accepts_compressed_list():
    raw = gzip.compress(json.dumps([{"id": 1, "datetime": 1704067200}]).encode("utf-8"))
    assert parse_articles(raw) == [{"id": 1, "datetime": 1704067200}]


def test_parse_articles_rejects_provider_error():
    with pytest.raises(RuntimeError, match="limit"):
        parse_articles(b'{"error": "API limit reached"}')


def test_request_rejects_reversed_dates_without_network():
    with pytest.raises(ValueError, match="on or before"):
        request_articles("AAPL", "2024-12-31", "2024-01-01", "not-used")


def test_probe_reports_count_without_exposing_key(monkeypatch):
    monkeypatch.setattr(
        "src.data_pipeline.probe_finnhub_company_news.request_articles",
        lambda *args: [{"datetime": 1704067200}],
    )
    result = probe("aapl", "2024-01-01", "2024-12-31", key="secret")
    assert result["articles_returned"] == 1
    assert "secret" not in json.dumps(result)
