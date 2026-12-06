"""Run bounded BigQuery jobs and stream their results into annual CSV exports."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

PAGE_SIZE = 20_000
WORKERS = 10


class BigQueryResults:
    def __init__(self, project: str, token: str):
        self.project = project
        self.root = f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}"
        self.token = token

    def request(self, route: str, *, body: dict | None = None, **params):
        url = f"{self.root}/{route}"
        if params:
            url += "?" + urlencode(params)
        request = Request(url, data=json.dumps(body).encode() if body is not None else None, headers={
            "Authorization": f"Bearer {self.token}", "User-Agent": "HalalifyAI GDELT backfill (gzip)",
            "Accept-Encoding": "gzip", "Content-Type": "application/json",
        })
        for delay in (1, 2, 4, 8, None):
            try:
                with urlopen(request, timeout=90) as response:
                    content = response.read()
                    if response.headers.get("Content-Encoding") == "gzip":
                        content = gzip.decompress(content)
                    return json.loads(content)
            except HTTPError as exc:
                if exc.code == 409 and body is not None:
                    # A lost submission response can be retried with the reserved job ID.
                    return {}
                if exc.code not in (429, 500, 502, 503, 504) or delay is None:
                    raise
            except (URLError, TimeoutError):
                if delay is None:
                    raise
            time.sleep(delay)

    def submit(self, job_id: str, sql: str, limit: int) -> None:
        self.request("jobs", body={
            "jobReference": {"projectId": self.project, "jobId": job_id, "location": "US"},
            "configuration": {"query": {
                "query": sql, "useLegacySql": False, "maximumBytesBilled": str(limit),
            }},
        })

    def result(self, job_id: str, start: int, limit: int):
        return self.request(f"queries/{job_id}", location="US", maxResults=limit, startIndex=start, timeoutMs=10000)

    def download(self, year: int, job_id: str, target: Path) -> None:
        info = self.result(job_id, 0, 0)
        while not info.get("jobComplete"):
            time.sleep(3)
            info = self.result(job_id, 0, 0)
        columns = [field["name"] for field in info["schema"]["fields"]]
        total = int(info["totalRows"])
        print(f"{year}: downloading {total:,} rows from completed job {job_id}", flush=True)

        def fetch_segment(start: int) -> list[list]:
            end = min(start + PAGE_SIZE, total)
            rows = []
            while start < end:
                page = self.result(job_id, start, end - start)
                data = page.get("rows", [])
                if not data:
                    raise ValueError(f"{year}: BigQuery stopped returning rows at index {start}")
                rows.extend([field["v"] for field in row["f"]] for row in data)
                start += len(data)
            if start != end:
                raise ValueError(f"{year}: BigQuery returned more rows than requested")
            return rows

        partial = target.with_suffix(".csv.download")
        with partial.open("w", encoding="utf-8", newline="") as file, ThreadPoolExecutor(max_workers=WORKERS) as pool:
            writer = csv.writer(file)
            writer.writerow(columns)
            for offset in range(0, total, WORKERS * PAGE_SIZE):
                stops = range(offset, min(offset + WORKERS * PAGE_SIZE, total), PAGE_SIZE)
                for rows in pool.map(fetch_segment, stops):
                    writer.writerows(rows)
                print(f"{year}: retrieved {min(offset + WORKERS * PAGE_SIZE, total):,}/{total:,}", flush=True)
        partial.rename(target)


def run(project: str, root: Path, max_bytes: int, existing: dict[str, str]) -> None:
    token = os.environ.get("HALALIFY_BQ_READ_TOKEN")
    if not token:
        raise ValueError("Set HALALIFY_BQ_READ_TOKEN from your authenticated Google Cloud CLI")
    client = BigQueryResults(project, token)
    manifest = root / "jobs.json"
    receipt = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {
        "project": project, "jobs": {},
    }
    if receipt["project"] != project:
        raise ValueError("The existing job manifest is for a different project")
    jobs = receipt["jobs"]
    for year in range(2020, 2026):
        text = str(year)
        if (root / f"{year}.csv").exists():
            continue
        job = existing.get(text) or jobs.get(text) or f"halalify_gkg_{year}_{uuid4().hex}"
        jobs[text] = job
        manifest.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        if text not in existing:
            client.submit(job, (root / f"{year}.sql").read_text(encoding="utf-8"), max_bytes)
    for text, job in sorted(jobs.items()):
        target = root / f"{text}.csv"
        if not target.exists():
            client.download(int(text), job, target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--project", required=True)
    parser.add_argument("--max-bytes-per-year", type=int, required=True)
    parser.add_argument("--use-job", action="append", default=[], metavar="YEAR=JOB_ID")
    args = parser.parse_args()
    run(args.project, args.root, args.max_bytes_per_year, dict(item.split("=", 1) for item in args.use_job))


if __name__ == "__main__":
    main()
