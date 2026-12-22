from contextlib import closing
from datetime import date, datetime, timezone
from email.message import Message
from hashlib import sha256
from io import BytesIO
import json
import sqlite3
import sys
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, build_opener
from urllib.response import addinfourl

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.screening import halal_terminal
from src.screening.halal_terminal import import_snapshot, lookup, main


NOVEMBER = date(2026, 11, 1)
DECEMBER = date(2026, 12, 1)
HEADER = "symbol,name,as_of_date,ftse,overall_status,aaoifi,djim,msci,sp\n"
SERVICE_TOKEN = "screening-test-token-" * 2
SCREENING_URL = "/fyp/screening/halal-terminal"


def row(ticker, screened_on, status):
    return f"{ticker},,{screened_on},{status},compliant,compliant,compliant,compliant,compliant\n"


def test_latest_release_and_ftse_column(tmp_path):
    cache = tmp_path / "screening.sqlite3"
    november = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    december = (HEADER + row("PG", "2026-12-01", "non_compliant")
                + row("JPM", "2026-12-01", "insufficient_data")).encode()
    import_snapshot(cache, november, NOVEMBER, "a" * 40)
    import_snapshot(cache, december, DECEMBER, "b" * 40)
    import_snapshot(cache, november, NOVEMBER, "a" * 40)

    assert lookup("PG", as_of=NOVEMBER, path=cache)["status"] == "Compliant"
    latest = lookup("PG", as_of=date(2027, 1, 10), path=cache)
    assert latest["status"] == "Non-compliant"
    assert latest["methodology"] == "Halal Terminal FTSE"
    assert latest["published_on"] == latest["screened_on"] == "2026-12-01"
    assert latest["name"] == "PG"
    assert lookup("JPM", as_of=DECEMBER, path=cache)["status"] == "Needs review"
    assert lookup("PG", as_of=date(2026, 10, 31), path=cache)["published_on"] is None
    assert lookup("MISSING", as_of=DECEMBER, path=cache)["status"] == "Needs review"


@pytest.mark.parametrize("invalid", [
    HEADER + row("PG", "2026-12-01", "unexpected"),
    HEADER + row("PG", "2026-12-01", ""),
    HEADER + row("PG", "", "compliant"),
    HEADER + row("PG", "2026-12-02", "compliant"),
    HEADER + row("PG", "2026-12-01", "compliant") * 2,
    HEADER + "PG,Procter & Gamble\n",
])
def test_failed_import_preserves_previous_release(tmp_path, invalid):
    cache = tmp_path / "screening.sqlite3"
    good = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    import_snapshot(cache, good, NOVEMBER, "a" * 40)
    with pytest.raises(ValueError):
        import_snapshot(cache, invalid.encode(), DECEMBER, "b" * 40)
    assert lookup("PG", as_of=DECEMBER, path=cache)["published_on"] == "2026-11-01"


def test_reject_changed_release(tmp_path):
    cache = tmp_path / "screening.sqlite3"
    original = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    changed = (HEADER + row("PG", "2026-11-01", "non_compliant")).encode()
    import_snapshot(cache, original, NOVEMBER, "a" * 40)
    with pytest.raises(ValueError, match="already saved"):
        import_snapshot(cache, changed, NOVEMBER, "a" * 40)
    with pytest.raises(ValueError, match="already saved with release date"):
        import_snapshot(cache, original, DECEMBER, "a" * 40)
    assert lookup("PG", as_of=NOVEMBER, path=cache)["status"] == "Compliant"


def test_local_cli_checks_fingerprint_before_import(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    source = tmp_path / "snapshot.csv"
    content = (HEADER + row("PG", "2026-12-01", "non_compliant")).encode()
    source.write_bytes(content)
    args = ["halal_terminal", "--csv", str(source), "--cache", str(cache),
            "--published-on", "2026-12-01", "--revision", "b" * 40, "--sha256"]
    monkeypatch.setattr(sys, "argv", [*args, "0" * 64])
    with pytest.raises(SystemExit, match="1"):
        main()
    assert not cache.exists()

    monkeypatch.setattr(sys, "argv", args[:-1])
    with pytest.raises(SystemExit, match="2"):
        main()
    assert not cache.exists()

    monkeypatch.setattr(sys, "argv", [*args, sha256(content).hexdigest()])
    main()
    assert lookup("PG", as_of=DECEMBER, path=cache)["status"] == "Non-compliant"


def test_refresh_discovers_pins_and_skips_an_already_imported_release(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    revision = "b" * 40
    calls = []

    def open_fixture(request, *, timeout):
        if isinstance(request, str):
            calls.append(request)
            assert request == halal_terminal.snapshot_url(revision)
            return BytesIO((HEADER + row("PG", "2026-12-01", "non_compliant")).encode())
        calls.append(request.full_url)
        assert request.full_url == halal_terminal.RELEASES
        return BytesIO(json.dumps([{
            "sha": revision, "commit": {"committer": {"date": "2026-12-01T06:30:01Z"}},
        }]).encode())

    monkeypatch.setattr(halal_terminal, "urlopen", open_fixture)
    now = datetime(2027, 1, 10, tzinfo=timezone.utc)
    assert halal_terminal.refresh(cache, now=now) == (DECEMBER, 1, False)
    assert halal_terminal.refresh(cache, now=now) == (DECEMBER, None, False)
    assert calls == [halal_terminal.RELEASES, halal_terminal.snapshot_url(revision), halal_terminal.RELEASES]
    assert lookup("PG", as_of=now.date(), path=cache)["status"] == "Non-compliant"


def test_refresh_rejects_invalid_upstream_revision_and_keeps_previous_cache(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    original = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    import_snapshot(cache, original, NOVEMBER, "a" * 40)
    invalid = b'[{"sha":"master","commit":{"committer":{"date":"2026-12-01T06:30:01Z"}}}]'
    monkeypatch.setattr(halal_terminal, "urlopen", lambda *args, **kwargs: BytesIO(invalid))
    with pytest.raises(ValueError, match="valid Halal Terminal CSV revision"):
        halal_terminal.refresh(cache, now=datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert lookup("PG", as_of=DECEMBER, path=cache)["published_on"] == "2026-11-01"


@pytest.mark.parametrize("problem", ["missing history", "missing CSV", "short CSV response"])
def test_unavailable_release_keeps_last_validated_cache(tmp_path, monkeypatch, problem):
    cache = tmp_path / "screening.sqlite3"
    content = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    import_snapshot(cache, content, NOVEMBER, "a" * 40)
    old = lookup("PG", as_of=DECEMBER, path=cache)
    history = b'[{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","commit":{"committer":{"date":"2026-12-01T06:30:00Z"}}}]'

    def open_fixture(request, *, timeout):
        if not isinstance(request, str):
            if problem == "missing history":
                return BytesIO(b"[]")
            return BytesIO(history)
        if problem == "missing CSV":
            raise HTTPError(request, 404, "Not Found", None, None)
        response = BytesIO((HEADER + row("PG", "2026-12-01", "non_compliant")).encode())
        response.length = len(response.getvalue()) + 10
        return response

    monkeypatch.setattr(halal_terminal, "urlopen", open_fixture)
    with pytest.raises((HTTPError, ValueError)):
        halal_terminal.refresh(cache, now=datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert lookup("PG", as_of=DECEMBER, path=cache) == old
    with closing(sqlite3.connect(cache)) as db:
        assert db.execute("SELECT count(*) FROM snapshots").fetchone() == (1,)


def test_refresh_can_recover_an_uninitialized_cache(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    cache.touch()
    assert lookup("PG", as_of=DECEMBER, path=cache)["status"] == "Needs review"
    content = (HEADER + row("PG", "2026-12-01", "insufficient_data")).encode()
    history = b'[{"sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","commit":{"committer":{"date":"2026-12-01T06:30:00Z"}}}]'
    monkeypatch.setattr(halal_terminal, "urlopen", lambda request, **kwargs:
                        BytesIO(content if isinstance(request, str) else history))
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert halal_terminal.refresh(cache, now=now) == (DECEMBER, 1, True)
    result = lookup("PG", as_of=DECEMBER, path=cache)
    assert result["published_on"] == "2026-12-01"
    assert result["provider_verdict"] == "insufficient_data"
    assert result["status"] == "Needs review"


def test_refresh_keeps_previous_release_when_registered_coverage_drops(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    original = (HEADER + row("PG", "2026-11-01", "compliant")
                + row("JPM", "2026-11-01", "insufficient_data")).encode()
    import_snapshot(cache, original, NOVEMBER, "a" * 40)
    partial = (HEADER + row("PG", "2026-12-01", "non_compliant")).encode()
    history = json.dumps([{"sha": "b" * 40, "commit": {"committer": {"date": "2026-12-01T06:30:00Z"}}}]).encode()
    monkeypatch.setattr(halal_terminal, "urlopen", lambda request, **kwargs:
                        BytesIO(partial if isinstance(request, str) else history))
    with pytest.raises(ValueError, match="lost previously covered stocks: JPM"):
        halal_terminal.refresh(cache, now=datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert lookup("PG", as_of=DECEMBER, path=cache)["status"] == "Compliant"
    assert lookup("JPM", as_of=DECEMBER, path=cache)["published_on"] == "2026-11-01"


def test_same_day_refresh_migrates_legacy_and_keeps_revision_history(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    row_json = json.dumps({"PG": {"ftse": "compliant", "as_of_date": "2026-12-01"}})
    with closing(sqlite3.connect(cache)) as db, db:
        db.execute("""
            CREATE TABLE snapshots (published_on TEXT PRIMARY KEY, revision TEXT NOT NULL,
                sha256 TEXT NOT NULL, source_url TEXT NOT NULL, imported_at TEXT NOT NULL, rows_json TEXT NOT NULL)
        """)
        db.execute("INSERT INTO snapshots VALUES (?, ?, ?, ?, ?, ?)", (
            "2026-12-01", "a" * 40, "original-hash", "original-url", "2026-12-01", row_json,
        ))
    assert lookup("PG", as_of=DECEMBER, path=cache)["status"] == "Compliant"

    corrected = (HEADER + row("PG", "2026-12-01", "non_compliant")).encode()
    history = json.dumps([{"sha": "b" * 40, "commit": {"committer": {"date": "2026-12-01T14:30:00Z"}}}]).encode()
    monkeypatch.setattr(halal_terminal, "urlopen", lambda request, **kwargs:
                        BytesIO(corrected if isinstance(request, str) else history))
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert halal_terminal.refresh(cache, now=now) == (DECEMBER, 1, True)
    assert halal_terminal.refresh(cache, now=now) == (DECEMBER, None, True)
    assert lookup("PG", as_of=DECEMBER, path=cache)["status"] == "Non-compliant"

    older = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    with pytest.raises(ValueError, match="already saved"):
        import_snapshot(cache, corrected, DECEMBER, "c" * 40, committed_at=older)
    with closing(sqlite3.connect(cache)) as db:
        assert db.execute("SELECT revision FROM snapshots ORDER BY rowid").fetchall() == [("a" * 40,), ("b" * 40,)]


def test_watch_retries_and_aligns_the_registered_universe(tmp_path, monkeypatch, capsys):
    cache = tmp_path / "screening.sqlite3"
    delays = []
    monkeypatch.setattr(halal_terminal, "project_tickers", lambda: ["PG", "JPM"])

    def refresh_fixture(path, *, now):
        if not delays:
            raise OSError("simulated network interruption")
        published = now.date()
        csv = (HEADER + row("PG", published.isoformat(), "non_compliant")).encode()
        count = import_snapshot(path, csv, published, "c" * 40)
        return published, count, True

    def sleep_fixture(seconds):
        delays.append(seconds)
        if len(delays) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(halal_terminal, "refresh", refresh_fixture)
    monkeypatch.setattr(halal_terminal, "sleep", sleep_fixture)
    monkeypatch.setattr(sys, "argv", ["halal_terminal", "--watch", "--cache", str(cache)])
    main()
    assert delays == [3600, 86400]
    output = capsys.readouterr()
    assert "Retrying in one hour" in output.err
    assert "Matched 1/2 registered stocks. 0 compliant, 1 non-compliant, 1 need review." in output.out
    health = halal_terminal.refresh_health(cache)
    assert health["status"] == "checked"
    assert health["last_attempted_at"] <= health["last_successful_check_at"]


def test_failed_refresh_reports_failure_without_losing_last_success(tmp_path, monkeypatch):
    cache = tmp_path / "screening.sqlite3"
    original = (HEADER + row("PG", "2026-11-01", "compliant")).encode()
    import_snapshot(cache, original, NOVEMBER, "a" * 40)
    monkeypatch.setattr(halal_terminal, "refresh", lambda path, now: (NOVEMBER, None, False))
    halal_terminal.refresh_universe(cache)
    last = halal_terminal.refresh_health(cache)["last_successful_check_at"]

    def unavailable(path, *, now):
        raise OSError("provider unavailable")

    monkeypatch.setattr(halal_terminal, "refresh", unavailable)
    with pytest.raises(OSError, match="provider unavailable"):
        halal_terminal.refresh_universe(cache)
    data = halal_terminal.screening_snapshot(["PG"], as_of=DECEMBER, path=cache)
    assert data["release_state"] == "older_release"
    assert data["published_on"] == "2026-11-01"
    assert data["companies"][0]["status"] == "Compliant"
    assert data["refresh"]["status"] == "failed"
    assert data["refresh"]["last_successful_check_at"] == last


def test_api_serves_a_dated_release_and_missing_tickers(tmp_path, monkeypatch):
    cache = tmp_path / "provider.sqlite3"
    snapshot = halal_terminal.screening_snapshot
    monkeypatch.setattr(halal_terminal, "screening_snapshot",
                        lambda tickers, *, as_of: snapshot(tickers, as_of=as_of, path=cache))
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", SERVICE_TOKEN)
    client = TestClient(app, headers={"Authorization": f"Bearer {SERVICE_TOKEN}"})
    url = SCREENING_URL
    assert client.get(url).json()["published_on"] is None
    assert client.get(url).json()["release_state"] == "unavailable"
    assert client.get(url, params={"as_of": "invalid"}).status_code == 422

    content = (HEADER + row("PG", "2026-12-01", "non_compliant")).encode()
    import_snapshot(cache, content, DECEMBER, "b" * 40)
    response = client.get(url, params={"as_of": "2027-01-10"})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert data["as_of"] == "2027-01-10"
    assert data["published_on"] == "2026-12-01"
    assert data["release_revision"] == "b" * 40
    assert data["release_state"] == "older_release"
    assert data["refresh"]["status"] == "never_checked"
    assert data["methodology"] == "Halal Terminal FTSE"
    assert data["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
    companies = {item["ticker"]: item for item in data["companies"]}
    assert len(companies) == 50
    assert companies["PG"]["status"] == "Non-compliant"
    assert companies["PG"]["provider_record"]["overall_status"] == "compliant"
    assert companies["PG"]["provider_record"]["aaoifi"] == "compliant"
    assert companies["PG"]["screened_on"] == "2026-12-01"
    assert companies["JPM"]["status"] == "Needs review"
    assert companies["JPM"]["screened_on"] is None
    assert companies["JPM"]["provider_record"] is None
    assert "portfolio_eligible" not in companies["PG"]
    assert client.get(url, params={"as_of": "2026-11-30"}).json()["published_on"] is None


def test_download_rejects_redirects_and_excess_data(monkeypatch):
    class RedirectResponse(HTTPSHandler):
        def https_open(self, request):
            assert request.full_url == halal_terminal.RELEASES
            headers = Message()
            headers["Location"] = "https://example.com/untrusted.csv"
            response = addinfourl(BytesIO(), headers, request.full_url, code=302)
            response.msg = "Found"
            return response

    opener = build_opener(halal_terminal.RejectRedirects(), RedirectResponse())
    monkeypatch.setattr(halal_terminal, "urlopen", opener.open)
    with pytest.raises(HTTPError) as error:
        halal_terminal.download(halal_terminal.RELEASES, "Metadata")
    assert error.value.code == 302

    monkeypatch.setattr(halal_terminal, "urlopen", lambda *args, **kwargs:
                        BytesIO(b"x" * (halal_terminal.MAX_BYTES + 1)))
    with pytest.raises(ValueError, match="exceeds the size limit"):
        halal_terminal.download(halal_terminal.RELEASES, "Metadata")


def test_screening_service_authentication_runs_before_cache_access(monkeypatch):
    def unexpected_read():
        pytest.fail("Unauthenticated request reached the screening cache")

    monkeypatch.setattr(halal_terminal, "project_tickers", unexpected_read)
    client = TestClient(app)
    monkeypatch.delenv("AI_INTERNAL_SERVICE_TOKEN", raising=False)
    assert client.get(SCREENING_URL).status_code == 503
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", SERVICE_TOKEN)
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": f"Basic {SERVICE_TOKEN}"}):
        result = client.get(SCREENING_URL, headers=headers)
        assert result.status_code == 401
        assert result.headers["WWW-Authenticate"] == "Bearer"
        assert SERVICE_TOKEN not in result.text


@pytest.mark.parametrize("problem", ["unreadable database", "invalid cached JSON", "invalid universe"])
def test_screening_api_returns_generic_503_for_storage_failures(tmp_path, monkeypatch, problem):
    cache = tmp_path / "private-cache-name.sqlite3"
    if problem == "unreadable database":
        cache.write_bytes(b"not a SQLite database")
    elif problem == "invalid cached JSON":
        import_snapshot(cache, (HEADER + row("PG", "2026-12-01", "compliant")).encode(), DECEMBER, "b" * 40)
        with closing(sqlite3.connect(cache)) as db, db:
            db.execute("UPDATE snapshots SET rows_json = ?", (json.dumps({"PG": ["bad data"]}),))
    else:
        invalid_universe = tmp_path / "universe.json"
        invalid_universe.write_text('{"company_tickers":["PG","PG"]}', encoding="utf-8")
        monkeypatch.setattr(halal_terminal, "UNIVERSE", invalid_universe)

    snapshot = halal_terminal.screening_snapshot
    monkeypatch.setattr(halal_terminal, "screening_snapshot",
                        lambda tickers, *, as_of: snapshot(tickers, as_of=as_of, path=cache))
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", SERVICE_TOKEN)
    client = TestClient(app, headers={"Authorization": f"Bearer {SERVICE_TOKEN}"})
    result = client.get(SCREENING_URL, params={"as_of": "2026-12-01"})
    assert result.status_code == 503
    assert result.headers["Cache-Control"] == "no-store"
    assert result.json() == {"detail": "Halal Terminal screening data is unavailable"}
