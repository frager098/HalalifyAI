"""Collect one immutable Alpaca News research pilot.

Run from the project folder after setting ALPACA_API_KEY and ALPACA_SECRET_KEY
in .env:
    python -m src.data_pipeline.collect_alpaca_news_snapshot

This downloads raw, timestamped news only. It does not score sentiment, fit a
model, or alter the existing return/risk predictor.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "configs" / "alpaca_news_pilot_v1.json"
RAW_ROOT = ROOT / "data" / "raw" / "alpaca_news"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_config(path: Path = CONFIG) -> dict[str, Any]:
    config = json.loads(path.read_text(encoding="utf-8"))
    tickers = config.get("tickers", [])
    if not tickers or len(tickers) != len(set(tickers)):
        raise ValueError("News configuration must have at least one unique ticker")
    if config.get("include_content") is not False:
        raise ValueError("This pilot must not request full article content")
    if int(config.get("page_limit", 0)) not in range(1, 51):
        raise ValueError("Alpaca News page_limit must be from 1 to 50")
    return config


def alpaca_headers() -> dict[str, str]:
    load_dotenv(ROOT / ".env")
    key, secret = os.getenv("ALPACA_API_KEY"), os.getenv("ALPACA_SECRET_KEY")
    if not key or not secret:
        raise ValueError("Alpaca keys are missing. Add ALPACA_API_KEY and ALPACA_SECRET_KEY to .env.")
    return {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}


def fetch_page(endpoint: str, headers: dict[str, str], params: dict[str, Any]) -> dict[str, Any]:
    url = f"{endpoint}?{urlencode(params)}"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read()
            content_encoding = response.headers.get("Content-Encoding", "").lower()
    except HTTPError as exc:
        raise RuntimeError(f"Alpaca returned HTTP {exc.code} for the news request") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach Alpaca News: {exc.reason}") from exc
    if content_encoding == "gzip" or raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Alpaca News returned unreadable JSON") from exc
    if not isinstance(payload.get("news", []), list):
        raise ValueError("Alpaca response has no usable news list")
    return payload


def write_new(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite raw news: {path}")
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def collect_snapshot(output_root: Path | None = None, config_path: Path = CONFIG,
                     headers: dict[str, str] | None = None) -> Path:
    config = load_config(config_path)
    headers = headers or alpaca_headers()
    output_root = Path(output_root or RAW_ROOT)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final_dir, staging_dir = output_root / stamp, output_root / f".{stamp}.staging"
    if final_dir.exists() or staging_dir.exists():
        raise FileExistsError(f"News snapshot directory already exists: {final_dir}")
    staging_dir.mkdir(parents=True, exist_ok=False)

    pages: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for ticker in config["tickers"]:
        token: str | None = None
        page_number = 1
        try:
            while True:
                params: dict[str, Any] = {
                    "symbols": ticker, "start": config["start"], "end": config["end"],
                    "sort": config["sort"], "limit": config["page_limit"],
                    "include_content": "false",
                }
                if token:
                    params["page_token"] = token
                payload = fetch_page(config["endpoint"], headers, params)
                filename = f"{ticker}_{page_number:04d}.json"
                write_new(staging_dir / filename, payload)
                pages.append({
                    "file": filename, "ticker": ticker, "page": page_number,
                    "article_count": len(payload["news"]), "sha256": sha256(staging_dir / filename),
                    "bytes": (staging_dir / filename).stat().st_size,
                    "request": {key: value for key, value in params.items() if key != "page_token"},
                })
                token = payload.get("next_page_token")
                if not token:
                    break
                page_number += 1
                time.sleep(float(config["request_delay_seconds"]))
        except Exception as exc:
            failures.append({"ticker": ticker, "reason": str(exc)})

    metadata = {
        "schema_version": 1, "stage": config["stage"], "provider": config["provider"],
        "endpoint": config["endpoint"], "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "requested_tickers": config["tickers"], "start": config["start"], "end": config["end"],
        "availability_rule": config["availability_rule"], "excluded_from_current_model": True,
        "limitations": config["limitations"], "pages": pages, "failed": failures,
        "status": "complete" if not failures else "incomplete",
    }
    (staging_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    if failures:
        raise RuntimeError(f"News snapshot incomplete: {len(failures)} ticker failure(s). Review {staging_dir}.")
    staging_dir.rename(final_dir)
    return final_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=RAW_ROOT)
    args = parser.parse_args()
    snapshot = collect_snapshot(output_root=args.output_root)
    print(f"Alpaca News snapshot complete: {snapshot}")
    print("Next: validate this snapshot before creating any daily news table.")


if __name__ == "__main__":
    main()
