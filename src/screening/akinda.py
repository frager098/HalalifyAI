"""Refresh Akinda AAOIFI verdicts for the documented 50-stock project universe."""

from contextlib import closing
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/interim/akinda/screening.sqlite3"
ENDPOINT = "https://b2b-api.akinda.io/api/v1/compliance"
DAILY_LIMIT = 10
WINDOW = 24 * 60 * 60
STATUSES = {"HALAL", "NOT HALAL", "DOUBTFUL", "UNQUALIFIED", "ERROR_DATA", "INCOMPLETE_DATA"}


def project_tickers():
    universe = ROOT / "configs/screening_universe.json"
    tickers = tuple(json.loads(universe.read_bytes())["company_tickers"])
    if len(tickers) != 50 or len(set(tickers)) != 50:
        raise ValueError("Expected the registered 50-stock universe")
    return tickers


def parse_response(payload, ticker):
    if payload.get("ticker") != ticker or payload.get("listing_country") != "US":
        raise ValueError("Unexpected stock in the Akinda response")
    status = payload.get("halal_status")
    status = status if isinstance(status, str) and status in STATUSES else "UNKNOWN"
    raw_date = payload.get("last_scanned")
    screened_on = None
    if isinstance(raw_date, str):
        try:
            screened_on = date.fromisoformat(raw_date).isoformat()
        except ValueError:
            try:
                screened_on = datetime.strptime(raw_date, "%b %d, %Y").date().isoformat()
            except ValueError:
                pass
    return status, screened_on


def fetch_verdict(ticker, key):
    request = Request(f"{ENDPOINT}/{ticker}", headers={"Accept": "application/json"})
    request.add_unredirected_header("X-API-Key", key)
    with urlopen(request, timeout=15) as response:
        payload = json.load(response)
    if not isinstance(payload, dict):
        raise ValueError("Invalid Akinda report")
    return parse_response(payload, ticker)


def reserve_lookup(db, tickers, now):
    """Record an attempt before sending it so retries and parallel syncs share the cap."""
    cutoff = now - WINDOW
    with db:
        db.execute("BEGIN IMMEDIATE")
        attempts = dict(db.execute("SELECT ticker, attempted_at FROM verdicts"))
        if sum(timestamp > cutoff for timestamp in attempts.values()) >= DAILY_LIMIT:
            return None
        candidates = [ticker for ticker in tickers if attempts.get(ticker, -1) <= cutoff]
        if not candidates:
            return None
        ticker = min(candidates, key=lambda symbol: attempts.get(symbol, -1))
        db.execute("""
            INSERT INTO verdicts (ticker, attempted_at) VALUES (?, ?)
            ON CONFLICT(ticker) DO UPDATE SET attempted_at = excluded.attempted_at
            """, (ticker, now))
        return ticker


def sync(path, tickers, key, *, fetch=fetch_verdict, clock=time.time):
    path.parent.mkdir(parents=True, exist_ok=True)
    saved = 0
    with closing(sqlite3.connect(path)) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS verdicts (
                ticker TEXT PRIMARY KEY,
                attempted_at REAL NOT NULL,
                status TEXT,
                screened_on TEXT,
                fetched_at TEXT
            )
            """)
        while True:
            started = clock()
            ticker = reserve_lookup(db, tickers, started)
            if ticker is None:
                break
            try:
                status, screened_on = fetch(ticker, key)
            except HTTPError as error:
                print(f"{ticker}: Akinda returned HTTP {error.code}.")
                error.close()
                if error.code == 404:
                    continue
                return False
            except (OSError, URLError, ValueError):
                print(f"{ticker}: Akinda did not return a usable report. The previous result was kept.")
                return False
            with db:
                db.execute("""
                    UPDATE verdicts SET status = ?, screened_on = ?, fetched_at = ?
                    WHERE ticker = ? AND attempted_at = ?
                    """, (status, screened_on,
                          datetime.fromtimestamp(clock(), timezone.utc).isoformat(), ticker, started))
            saved += 1

        collected = db.execute("SELECT COUNT(*) FROM verdicts WHERE status IS NOT NULL").fetchone()[0]
    print(f"Saved {saved} Akinda responses. Responses collected for {collected}/{len(tickers)} stocks.")
    return True


def lookup(ticker, path=CACHE):
    """Read a saved response without touching the provider or creating a cache."""
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("""
            SELECT status, screened_on AS screening_date, fetched_at
            FROM verdicts WHERE ticker = ? AND status IS NOT NULL
            """, (ticker,)).fetchone()
    return dict(row) if row is not None else None


def main():
    load_dotenv(ROOT / ".env")
    key = os.environ.get("AKINDA_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set AKINDA_API_KEY in the HalalifyAI .env file or server environment first.")
    if not sync(CACHE, project_tickers(), key):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
