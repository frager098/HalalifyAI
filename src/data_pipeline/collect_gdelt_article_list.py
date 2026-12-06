"""Download an explicit list of GDELT Article List minutes into a raw snapshot."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


BASE_URL = "https://data.gdeltproject.org/gdeltv3/gal/"


def collect(minutes: list[str], output: Path) -> None:
    if not minutes or len(set(minutes)) != len(minutes):
        raise ValueError("Supply a nonempty list of unique UTC archive minutes")
    for minute in minutes:
        parsed = datetime.strptime(minute, "%Y%m%d%H%M%S")
        if parsed.strftime("%Y%m%d%H%M%S") != minute or parsed.second:
            raise ValueError(f"Expected a UTC archive minute as YYYYMMDDHHMM00: {minute}")
    output.mkdir(parents=True, exist_ok=True)
    inventory_path = output / "requests.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8-sig")) if inventory_path.exists() else []
    existing = {row["minute"]: row for row in inventory}
    if existing.keys() - set(minutes):
        raise ValueError("Use the same minutes file when resuming an archive snapshot")
    for minute in sorted(minutes):
        name = f"{minute}.gal.json.gz"
        target = output / name
        if existing.get(minute, {}).get("status") == 404:
            continue
        if target.exists():
            status = 200
        else:
            try:
                with urlopen(BASE_URL + name, timeout=30) as response:
                    payload = response.read()
                if not payload.startswith(b"\x1f\x8b"):
                    raise ValueError(f"GDELT returned a non-gzip response for {minute}")
                temporary = output / f"{name}.part"
                temporary.write_bytes(payload)
                temporary.replace(target)
                status = 200
            except HTTPError as exc:
                status = exc.code
            except (URLError, TimeoutError):
                status = 0
        existing[minute] = {"minute": minute, "status": status}
        temporary_inventory = output / "requests.json.part"
        temporary_inventory.write_text(json.dumps(list(existing.values()), indent=2) + "\n", encoding="utf-8")
        temporary_inventory.replace(inventory_path)
    print(f"Saved {sum(row['status'] == 200 for row in existing.values())}/{len(minutes)} batches to {output}")
    if any(row["status"] not in (200, 404) for row in existing.values()):
        raise SystemExit("Some archive requests failed. Rerun this command to retry them.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("minutes", type=Path, help="One GDELT archive minute per line in YYYYMMDDHHMM00 UTC")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(args.minutes.read_text(encoding="utf-8-sig").split(), args.output)


if __name__ == "__main__":
    main()
