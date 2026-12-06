"""Validate a SEC filing-text raw snapshot before section extraction."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_sec_html_or_inline_xbrl(content: bytes) -> bool:
    """Accept SEC HTML that begins with XML/comments before the html element."""
    prefix = content[:8192].lower()
    sec_wrapper = prefix.lstrip().startswith(b"<document>") and b"<type>" in prefix and b"<text>" in prefix
    return b"<html" in prefix and (
        b"inlinexbrl" in prefix or b"<!doctype html" in prefix or b"<?xml" in prefix or sec_wrapper
    )


def validate_snapshot(snapshot_dir: Path) -> dict:
    snapshot_dir = Path(snapshot_dir)
    metadata_path = snapshot_dir / "metadata.json"
    if not metadata_path.is_file():
        raise ValueError("SEC filing-text metadata.json is missing")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    problems = []
    filings = metadata.get("filings", [])
    for filing in filings:
        path = snapshot_dir / str(filing.get("file", ""))
        if not path.is_file() or digest(path) != filing.get("sha256"):
            problems.append({"filing": filing.get("accession"), "reason": "missing_or_checksum_mismatch"})
        elif not is_sec_html_or_inline_xbrl(path.read_bytes()):
            problems.append({"filing": filing.get("accession"), "reason": "not_html"})
    if not filings:
        problems.append({"reason": "no_filings_collected"})
    report = {"snapshot": snapshot_dir.name, "status": "passed" if not problems else "failed", "filings": len(filings), "problems": problems,
              "availability_rule": metadata.get("config", {}).get("availability_rule"), "not_model_approved": True}
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    parser.add_argument("--report-name", default="validation_report.json",
                        help="Use a new name when preserving an earlier validation result")
    args = parser.parse_args()
    report = validate_snapshot(args.snapshot_dir)
    target = args.snapshot_dir / args.report_name
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite report: {target}")
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Saved validation report: {target}")
    if report["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
