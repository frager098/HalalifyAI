"""Import immutable Halal Terminal CSV releases for application screening."""

import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
from http.client import HTTPException as HTTPReadError
from io import StringIO
import json
from pathlib import Path
import re
import sqlite3
import sys
from time import sleep
from urllib.request import HTTPRedirectHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/interim/screening/halal_terminal.sqlite3"
UNIVERSE = ROOT / "configs/screening_universe.json"
REPOSITORY = "goww7/sp500-shariah-compliance"
CSV_PATH = "data/sp500-compliance.csv"
SOURCE = f"https://raw.githubusercontent.com/{REPOSITORY}"
RELEASES = f"https://api.github.com/repos/{REPOSITORY}/commits?sha=master&path={CSV_PATH}&per_page=1"
METHODOLOGY = "Halal Terminal FTSE"
MAX_BYTES = 1_000_000
VERDICTS = {
    "compliant": "Compliant",
    "non_compliant": "Non-compliant",
    "questionable": "Needs review",
    "insufficient_data": "Needs review",
}
VERDICT_FIELDS = ("ftse", "overall_status", "aaoifi", "djim", "msci", "sp")
REQUIRED_FIELDS = {"symbol", "name", "as_of_date", *VERDICT_FIELDS}
REFRESH_ERRORS = (OSError, ValueError, KeyError, csv.Error, sqlite3.Error, HTTPReadError)
TICKER_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9.-]*")


class RejectRedirects(HTTPRedirectHandler):
    """Keep downloads on the configured GitHub URLs."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(RejectRedirects()).open


def project_tickers():
    config = json.loads(UNIVERSE.read_bytes())
    tickers = config.get("company_tickers") if isinstance(config, dict) else None
    if (
        not isinstance(tickers, list)
        or not tickers
        or any(not isinstance(ticker, str) or not TICKER_PATTERN.fullmatch(ticker) for ticker in tickers)
        or len(tickers) != len(set(tickers))
    ):
        raise ValueError("Invalid screening universe: expected unique, nonempty ticker symbols")
    return tickers


def snapshot_url(revision):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Use the full Git commit SHA for the Halal Terminal release")
    return f"{SOURCE}/{revision}/{CSV_PATH}"


def download(request, label):
    with urlopen(request, timeout=20) as response:
        expected_bytes = getattr(response, "length", None)
        if expected_bytes is not None and expected_bytes > MAX_BYTES:
            raise ValueError(f"{label} exceeds the size limit")
        content = response.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError(f"{label} exceeds the size limit")
    if expected_bytes is not None and len(content) != expected_bytes:
        raise ValueError(f"Incomplete {label} download: received {len(content)} of {expected_bytes} bytes")
    return content


def parse_snapshot(content, published_on):
    reader = csv.DictReader(StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or not REQUIRED_FIELDS.issubset(fields):
        raise ValueError("Invalid Halal Terminal CSV header")

    rows = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Malformed Halal Terminal CSV row {reader.line_num}")
        ticker = row["symbol"]
        if not TICKER_PATTERN.fullmatch(ticker) or ticker in rows:
            raise ValueError(f"Invalid or duplicate Halal Terminal ticker: {ticker!r}")
        for field in VERDICT_FIELDS:
            if row[field] not in VERDICTS:
                raise ValueError(f"Missing or unknown Halal Terminal {field} verdict for {ticker}")
        try:
            screened_on = date.fromisoformat(row["as_of_date"])
        except ValueError as error:
            raise ValueError(f"Missing or invalid Halal Terminal screening date for {ticker}") from error
        if screened_on > published_on:
            raise ValueError(f"Screening date is after the CSV release for {ticker}")
        rows[ticker] = row
    if not rows:
        raise ValueError("Empty Halal Terminal CSV")
    return rows


def initialize_snapshots(db):
    columns = {column[1] for column in db.execute("PRAGMA table_info(snapshots)")}
    legacy = bool(columns) and "committed_at" not in columns
    if legacy:
        db.execute("ALTER TABLE snapshots RENAME TO legacy_snapshots")
    db.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            published_on TEXT NOT NULL, revision TEXT NOT NULL, sha256 TEXT NOT NULL,
            source_url TEXT NOT NULL, imported_at TEXT NOT NULL, rows_json TEXT NOT NULL,
            committed_at TEXT, PRIMARY KEY (published_on, revision)
        )
    """)
    if legacy:
        db.execute("""
            INSERT INTO snapshots
            SELECT published_on, revision, sha256, source_url, imported_at, rows_json, NULL
            FROM legacy_snapshots ORDER BY published_on
        """)
        db.execute("DROP TABLE legacy_snapshots")


def import_snapshot(path, content, published_on, revision, *, committed_at=None, registered_tickers=None):
    url = snapshot_url(revision)
    if len(content) > MAX_BYTES:
        raise ValueError("Halal Terminal CSV exceeds the size limit")
    rows = parse_snapshot(content, published_on)
    release_date = published_on.isoformat()
    if committed_at is not None:
        if committed_at.tzinfo is None or committed_at.astimezone(timezone.utc).date() != published_on:
            raise ValueError("CSV commit time must correspond to its UTC release date")
        committed_at = committed_at.astimezone(timezone.utc).isoformat(timespec="microseconds")
    fingerprint = sha256(content).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        initialize_snapshots(db)
        saved = db.execute(
            "SELECT published_on, sha256 FROM snapshots WHERE revision = ?", (revision,),
        ).fetchone()
        if saved:
            if saved[0] != release_date:
                raise ValueError(f"Revision {revision} is already saved with release date {saved[0]}")
            if saved[1] != fingerprint:
                raise ValueError(f"A different CSV is already saved for revision {revision}")
            return len(rows)

        same_day = db.execute("""
            SELECT committed_at FROM snapshots WHERE published_on = ? ORDER BY rowid DESC LIMIT 1
        """, (release_date,)).fetchone()
        if same_day and (committed_at is None or (same_day[0] and committed_at <= same_day[0])):
            raise ValueError(f"A newer or unordered CSV is already saved for {release_date}")

        if registered_tickers is not None:
            universe = set(registered_tickers)
            latest = db.execute("""
                SELECT published_on, rows_json FROM snapshots ORDER BY published_on DESC, rowid DESC LIMIT 1
            """).fetchone()
            if latest and release_date < latest[0]:
                raise ValueError("GitHub returned a CSV older than the latest saved release")
            if not universe.intersection(rows):
                raise ValueError("Automatic release covers none of the registered stocks")
            if latest:
                lost = sorted(universe.intersection(json.loads(latest[1])).difference(rows))
                if lost:
                    raise ValueError(f"Automatic release lost previously covered stocks: {', '.join(lost)}")

        db.execute("INSERT INTO snapshots VALUES (?, ?, ?, ?, ?, ?, ?)", (
            release_date, revision, fingerprint, url,
            datetime.now(timezone.utc).isoformat(), json.dumps(rows), committed_at,
        ))
    return len(rows)


def latest_snapshot(path, as_of=None):
    """Read the latest eligible cache row, including on an empty first start."""
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'snapshots'").fetchone() is None:
            return None
        return db.execute("""
            SELECT published_on, revision, source_url, rows_json FROM snapshots
            WHERE published_on <= ? ORDER BY published_on DESC, rowid DESC LIMIT 1
        """, ((as_of or date.max).isoformat(),)).fetchone()


def refresh(path, *, now=None):
    """Discover a published CSV revision and import it after validation."""
    now = now or datetime.now(timezone.utc)
    request = Request(RELEASES, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "HalalifyAI screening refresh",
    })
    history = json.loads(download(request, "GitHub release metadata"))
    try:
        commit = history[0]
        revision = commit["sha"]
        committed_at = datetime.fromisoformat(commit["commit"]["committer"]["date"])
        url = snapshot_url(revision)
    except (IndexError, KeyError, TypeError, ValueError) as error:
        raise ValueError("GitHub did not identify a valid Halal Terminal CSV revision") from error
    if committed_at.tzinfo is None or committed_at > now:
        raise ValueError("Halal Terminal CSV publication time is invalid or in the future")
    published_on = committed_at.astimezone(timezone.utc).date()
    utc_today = now.astimezone(timezone.utc).date()
    current_month = published_on.replace(day=1) == utc_today.replace(day=1)

    latest = latest_snapshot(path)
    if latest:
        if published_on < date.fromisoformat(latest[0]):
            raise ValueError("GitHub returned a CSV older than the latest saved release")
        if latest[:2] == (published_on.isoformat(), revision):
            return published_on, None, current_month

    content = download(url, "Halal Terminal CSV")
    count = import_snapshot(path, content, published_on, revision,
                            committed_at=committed_at, registered_tickers=project_tickers())
    return published_on, count, current_month


def lookup(ticker, *, as_of, path=CACHE):
    return screening_snapshot((ticker,), as_of=as_of, path=path)["companies"][0]


def refresh_health(path):
    """Return the current watcher's last recorded check, independent of as_of."""
    record = None
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'refresh_state' AND type = 'table'").fetchone():
                record = db.execute("""
                    SELECT status, attempted_at, last_successful_check_at FROM refresh_state WHERE id = 1
                """).fetchone()
    status, attempted_at, last_successful_check_at = record or ("never_checked", None, None)
    return {
        "status": status,
        "last_attempted_at": attempted_at,
        "last_successful_check_at": last_successful_check_at,
    }


def screening_snapshot(tickers, *, as_of, path=CACHE):
    """Read one release for the entire requested universe."""
    published_on, revision, source_url, rows_json = latest_snapshot(path, as_of) or (None, None, None, "{}")
    rows = json.loads(rows_json)
    if not isinstance(rows, dict):
        raise ValueError("Invalid cached Halal Terminal release")
    release_state = "unavailable"
    if published_on:
        release_state = "current_month" if published_on[:7] == as_of.isoformat()[:7] else "older_release"
    companies = []
    for ticker in tickers:
        provider_record = rows.get(ticker)
        if ticker in rows and (
            not isinstance(provider_record, dict)
            or not isinstance(provider_record.get("ftse"), str)
            or provider_record["ftse"] not in VERDICTS
        ):
            raise ValueError("Invalid cached Halal Terminal provider record")
        row = provider_record or {}
        verdict = row.get("ftse")
        companies.append({
            "ticker": ticker,
            "name": row.get("name") or ticker,
            "methodology": METHODOLOGY,
            "status": VERDICTS.get(verdict, "Needs review"),
            "provider_verdict": verdict,
            "provider_record": provider_record,
            "screened_on": row.get("as_of_date"),
            "published_on": published_on,
            "source_url": source_url,
        })
    return {
        "as_of": as_of.isoformat(),
        "provider": "Halal Terminal",
        "methodology": METHODOLOGY,
        "published_on": published_on,
        "release_revision": revision,
        "release_state": release_state,
        "source_url": source_url,
        "provider_url": "https://www.halalterminal.com/",
        "dataset_url": "https://github.com/goww7/sp500-shariah-compliance",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "refresh": refresh_health(path),
        "companies": companies,
    }


def start_refresh_check(path, attempted_at):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS refresh_state (
                id INTEGER PRIMARY KEY, status TEXT NOT NULL, attempted_at TEXT NOT NULL,
                last_successful_check_at TEXT
            )
        """)
        db.execute("""
            INSERT INTO refresh_state (id, status, attempted_at) VALUES (1, 'checking', ?)
            ON CONFLICT(id) DO UPDATE SET status = excluded.status, attempted_at = excluded.attempted_at
            WHERE excluded.attempted_at > refresh_state.attempted_at
        """, (attempted_at,))


def finish_refresh_check(path, attempted_at, *, succeeded):
    status = "checked" if succeeded else "failed"
    checked_at = datetime.now(timezone.utc).isoformat(timespec="microseconds") if succeeded else None
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            UPDATE refresh_state SET status = ?, last_successful_check_at = COALESCE(?, last_successful_check_at)
            WHERE id = 1 AND attempted_at = ?
        """, (status, checked_at, attempted_at))


def refresh_universe(path):
    """Update the source snapshot and report coverage of the registered tickers."""
    now = datetime.now(timezone.utc)
    attempted_at = now.isoformat(timespec="microseconds")
    start_refresh_check(path, attempted_at)
    try:
        published_on, count, current_month = refresh(path, now=now)
        tickers = project_tickers()
        companies = screening_snapshot(tickers, as_of=now.date(), path=path)["companies"]
    except REFRESH_ERRORS:
        finish_refresh_check(path, attempted_at, succeeded=False)
        raise
    finish_refresh_check(path, attempted_at, succeeded=True)
    if count is None:
        print(f"Halal Terminal release {published_on} is already in {path}", flush=True)
    else:
        print(f"Verified {count} Halal Terminal tickers for {published_on} in {path}", flush=True)
    if not current_month:
        print(f"No current-month release is published; using {published_on}", flush=True)

    counts = Counter(company["status"] for company in companies)
    matched = sum(company["provider_verdict"] is not None for company in companies)
    print(f"Matched {matched}/{len(tickers)} registered stocks. "
          f"{counts['Compliant']} compliant, {counts['Non-compliant']} non-compliant, "
          f"{counts['Needs review']} need review.", flush=True)


def watch(path):
    """Refresh immediately, then check daily or retry a failed refresh in an hour."""
    while True:
        delay = 24 * 60 * 60
        try:
            refresh_universe(path)
        except REFRESH_ERRORS as error:
            print(f"Halal Terminal refresh failed: {error}. Retrying in one hour.",
                  file=sys.stderr, flush=True)
            try:
                previous = latest_snapshot(path, datetime.now(timezone.utc).date())
            except (OSError, sqlite3.Error) as cache_error:
                print(f"Cannot read the previous release: {cache_error}", file=sys.stderr, flush=True)
            else:
                message = f"Keeping the validated release from {previous[0]}." if previous else "No validated release is available."
                print(message, file=sys.stderr, flush=True)
            delay = 60 * 60
        sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--latest", action="store_true", help="Refresh and report universe coverage once")
    mode.add_argument("--watch", action="store_true", help="Refresh at startup and check for updates daily")
    parser.add_argument("--published-on", type=date.fromisoformat)
    parser.add_argument("--revision", help="Full commit SHA for the published CSV")
    parser.add_argument("--csv", type=Path, help="Import a locally saved copy of the pinned CSV")
    parser.add_argument("--sha256", help="Expected checksum of the pinned CSV")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    if (args.latest or args.watch) and any((args.published_on, args.revision, args.csv, args.sha256)):
        parser.error("Automatic refresh cannot be combined with pinned release options")
    if not (args.latest or args.watch or (args.published_on and args.revision)):
        parser.error("Use --latest, --watch, or supply --published-on and --revision")
    if args.csv and not args.sha256:
        parser.error("Use --sha256 to verify a local CSV against its pinned release")
    try:
        if args.watch:
            watch(args.cache)
            return
        if args.latest:
            refresh_universe(args.cache)
            return
        if args.published_on > datetime.now(timezone.utc).date():
            raise ValueError("Halal Terminal CSV publication date is in the future")
        url = snapshot_url(args.revision)
        if args.csv:
            with args.csv.open("rb") as source:
                content = source.read(MAX_BYTES + 1)
        else:
            content = download(url, "Halal Terminal CSV")
        if args.sha256 and sha256(content).hexdigest() != args.sha256.lower():
            raise ValueError("CSV checksum differs from the expected release")
        count = import_snapshot(args.cache, content, args.published_on, args.revision)
    except KeyboardInterrupt:
        if not args.watch:
            raise
        print("Halal Terminal watcher stopped.")
        return
    except REFRESH_ERRORS as error:
        parser.exit(1, f"Halal Terminal CSV import failed: {error}\n")
    print(f"Verified {count} Halal Terminal tickers for {args.published_on} in {args.cache}")


if __name__ == "__main__":
    main()
