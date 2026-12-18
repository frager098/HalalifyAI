from urllib.error import HTTPError

from fastapi.testclient import TestClient

from src.api.main import app
from src.screening import akinda


def test_response_uses_audit_date_instead_of_market_refresh_date(monkeypatch):
    def read(request, timeout):
        assert request.full_url.endswith("/api/v1/compliance/MSFT")
        assert request.get_header("X-api-key") == "test-key"
        assert timeout == 15

        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                pass

            def read(self):
                return (b'{"ticker":"MSFT","listing_country":"US","halal_status":"DOUBTFUL",'
                        b'"last_scanned":"Dec 03, 2026","last_updated":"Dec 17, 2026"}')

        return Response()

    monkeypatch.setattr(akinda, "urlopen", read)
    assert akinda.fetch_verdict("MSFT", "test-key") == ("DOUBTFUL", "2026-12-03")
    assert akinda.parse_response({
        "ticker": "MSFT", "listing_country": "US", "halal_status": "INCOMPLETE_DATA",
        "last_scanned": None, "last_updated": "Dec 17, 2026",
    }, "MSFT") == ("INCOMPLETE_DATA", None)


def test_free_budget_survives_restarts_and_covers_the_whole_universe(tmp_path):
    cache = tmp_path / "verdicts.sqlite3"
    tickers = akinda.project_tickers()
    calls = []

    def fetch(ticker, _key):
        calls.append(ticker)
        return "HALAL", "2026-12-01"

    timestamp = 1_800_000_000
    for day in range(5):
        now = timestamp + akinda.WINDOW * day
        assert akinda.sync(cache, tickers, "test", fetch=fetch, clock=lambda: now)
        assert akinda.sync(cache, tickers, "test", fetch=fetch, clock=lambda: now + 1)
        assert len(calls) == 10 * (day + 1)

    assert tuple(calls) == tickers
    assert akinda.lookup("MSFT", cache)["screening_date"] == "2026-12-01"


def test_provider_rate_limit_keeps_the_previous_response(tmp_path):
    cache = tmp_path / "verdicts.sqlite3"
    first = 1_800_000_000
    assert akinda.sync(cache, ("AAPL",), "test", fetch=lambda *_: ("HALAL", "2026-12-01"),
                       clock=lambda: first)

    def throttled(*_):
        raise HTTPError(akinda.ENDPOINT, 429, "Too many requests", {}, None)

    assert not akinda.sync(cache, ("AAPL",), "test", fetch=throttled,
                           clock=lambda: first + akinda.WINDOW)
    assert akinda.lookup("AAPL", cache)["status"] == "HALAL"


def test_provider_endpoint_is_independent_from_the_original_screen(tmp_path, monkeypatch):
    cache = tmp_path / "verdicts.sqlite3"
    client = TestClient(app)
    original = client.get("/fyp/screening").json()
    original_lookup = akinda.lookup
    monkeypatch.setattr(akinda, "lookup", lambda ticker: original_lookup(ticker, cache))

    assert client.get("/fyp/screening/akinda/ZZZZ").status_code == 404
    assert client.get("/fyp/screening/akinda/AAPL").json()["result"] is None

    assert akinda.sync(cache, ("AAPL",), "test", fetch=lambda *_: ("HALAL", "2026-12-01"),
                       clock=lambda: 1_800_000_000)
    response = client.get("/fyp/screening/akinda/AAPL").json()
    assert response["methodology"] == "AAOIFI"
    assert response["result"]["status"] == "HALAL"
    assert response["result"]["screening_date"] == "2026-12-01"
    assert client.get("/fyp/screening").json() == original
