import hashlib
import gzip
import json

import pytest

from src.data_pipeline.build_alpaca_news_daily_table import build_daily_table
from src.data_pipeline.collect_alpaca_news_snapshot import fetch_page, load_config
from src.data_pipeline.validate_alpaca_news_snapshot import validate_snapshot


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_snapshot(tmp_path, *, tamper=False):
    root = tmp_path / "news"
    root.mkdir()
    article = {
        "id": 1, "created_at": "2024-01-02T20:30:00Z", "symbols": ["AAPL"],
        "headline": "Example", "summary": "Example summary", "source": "Example", "url": "https://example.test/a"
    }
    page = root / "AAPL_0001.json"
    page.write_text(json.dumps({"news": [article]}), encoding="utf-8")
    if tamper:
        page.write_text(json.dumps({"news": []}), encoding="utf-8")
    metadata = {
        "schema_version": 1, "status": "complete", "requested_tickers": ["AAPL"], "failed": [],
        "pages": [{"file": page.name, "ticker": "AAPL", "page": 1, "article_count": 1, "sha256": hashlib.sha256(json.dumps({"news": [article]}).encode()).hexdigest()}],
        "availability_rule": "after timestamp", "limitations": []
    }
    (root / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    return root


def test_pilot_config_is_not_current_model_feature():
    config = load_config()
    assert config["excluded_from_current_model"] is True
    assert config["include_content"] is False
    assert config["tickers"] == ["AAPL", "MSFT", "NVDA"]


def test_fetch_page_unpacks_compressed_alpaca_response(monkeypatch):
    class Response:
        headers = {"Content-Encoding": "gzip"}

        def read(self):
            return gzip.compress(b'{"news": []}')

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

    monkeypatch.setattr("src.data_pipeline.collect_alpaca_news_snapshot.urlopen", lambda *args, **kwargs: Response())
    assert fetch_page("https://example.test/news", {}, {"symbols": "AAPL"}) == {"news": []}


def test_valid_snapshot_and_daily_table(tmp_path):
    root = make_snapshot(tmp_path)
    assert validate_snapshot(root)["status"] == "passed"
    output = build_daily_table(root, tmp_path / "daily_table")
    daily = (output / "daily_news_coverage.csv").read_text(encoding="utf-8")
    assert "AAPL,2024-01-02,1,1" in daily
    assert json.loads((output / "metadata.json").read_text())["is_sentiment_score"] is False


def test_tampered_news_snapshot_fails(tmp_path):
    report = validate_snapshot(make_snapshot(tmp_path, tamper=True))
    assert report["status"] == "failed"
    assert report["problems"][0]["reason"] == "missing_or_checksum_mismatch"


def test_empty_news_snapshot_fails_validation(tmp_path):
    root = make_snapshot(tmp_path)
    page = root / "AAPL_0001.json"
    page.write_text(json.dumps({"news": []}), encoding="utf-8")
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    metadata["pages"][0]["article_count"] = 0
    metadata["pages"][0]["sha256"] = digest(page)
    (root / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
    report = validate_snapshot(root)
    assert report["status"] == "failed"
    assert report["problems"][-1]["reason"] == "no_articles_collected"
