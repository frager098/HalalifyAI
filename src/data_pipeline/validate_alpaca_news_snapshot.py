"""Validate an immutable Alpaca News snapshot.

Run: python -m src.data_pipeline.validate_alpaca_news_snapshot <snapshot-folder>
"""

from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("created_at must be an ISO UTC timestamp ending in Z")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def validate_snapshot(snapshot_dir: Path) -> dict[str, Any]:
    snapshot_dir = Path(snapshot_dir)
    metadata_path = snapshot_dir / "metadata.json"
    if not metadata_path.is_file():
        raise ValueError("News metadata.json is missing")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    requested = metadata.get("requested_tickers", [])
    if metadata.get("schema_version") != 1 or not requested or len(requested) != len(set(requested)):
        raise ValueError("News snapshot has an invalid requested-ticker declaration")

    failures, article_ids, ticker_counts = [], set(), {ticker: 0 for ticker in requested}
    for page in metadata.get("pages", []):
        name = page.get("file")
        if not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("News manifest contains an unsafe file path")
        path = snapshot_dir / name
        if not path.is_file() or sha256(path) != page.get("sha256"):
            failures.append({"file": name, "reason": "missing_or_checksum_mismatch"})
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        articles = payload.get("news", [])
        if len(articles) != page.get("article_count"):
            failures.append({"file": name, "reason": "article_count_mismatch"})
        for article in articles:
            article_id, created_at = article.get("id"), article.get("created_at")
            if not article_id or article_id in article_ids:
                failures.append({"file": name, "reason": "missing_or_duplicate_article_id"})
                continue
            article_ids.add(article_id)
            try:
                parse_timestamp(created_at)
            except ValueError:
                failures.append({"file": name, "reason": "invalid_created_at"})
                continue
            symbols = {str(symbol).upper() for symbol in article.get("symbols", [])}
            expected = page.get("ticker")
            if expected not in symbols:
                failures.append({"file": name, "reason": "article_not_tagged_with_requested_ticker"})
            else:
                ticker_counts[expected] += 1

    # A technically well-formed empty response is not useful evidence for a
    # sentiment experiment. Treat it as a failed collection, rather than
    # letting later scoring fail with a much less clear "no articles" result.
    if not article_ids:
        failures.append({"reason": "no_articles_collected"})

    passed = metadata.get("status") == "complete" and not metadata.get("failed") and not failures
    return {
        "snapshot": snapshot_dir.name, "status": "passed" if passed else "failed",
        "requested_tickers": requested, "manifest_pages": len(metadata.get("pages", [])),
        "unique_articles": len(article_ids), "articles_by_requested_ticker": ticker_counts,
        "problems": failures, "excluded_from_current_model": True,
        "availability_rule": metadata.get("availability_rule"), "limitations": metadata.get("limitations", []),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    args = parser.parse_args()
    report = validate_snapshot(args.snapshot_dir)
    target = Path(args.snapshot_dir) / "validation_report.json"
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite report: {target}")
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Saved validation report: {target}")
    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
