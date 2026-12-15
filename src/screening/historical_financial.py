"""Replay the project's conservative financial failure checks on original SEC reports."""

from datetime import date
from functools import lru_cache
from hashlib import sha256
import json
from zipfile import ZipFile

from src.data.screening_disclosures import next_session
from .field_recovery import recover_reviewed_debt, recovered_balance
from .run_yasaar import select_latest
from .source_facts import mapped_research_facts, read_facts
from .yasaar import balance_checks, overall

CATALOGS = ("annual_2015_2025_20261002", "quarterly_2015_2025_20261002")


def inspect_filing(archive, prefix, filing, config, mappings):
    """Apply the existing rules to one verified filing and its matching reviews."""
    content = archive.read(f"{prefix}/{filing['file']}")
    if sha256(content).hexdigest() != filing["sha256"]:
        raise ValueError(f"Changed original filing {filing['accession_number']}")
    original = content
    facts = read_facts(content, filing["cik"], include_custom=True, include_dimensions=True)
    source_url = filing["source_url"]
    source_hash = filing["sha256"]
    if not facts and filing.get("instance_file"):
        content = archive.read(f"{prefix}/{filing['instance_file']}")
        source_url, source_hash = filing["instance_url"], filing["instance_sha256"]
        if sha256(content).hexdigest() != source_hash:
            raise ValueError(f"Changed original instance {filing['accession_number']}")
        facts = read_facts(content, filing["cik"], xml=True, include_custom=True, include_dimensions=True)
    standard = [fact for fact in facts if fact["namespace"] == "us-gaap"
                or "fasb.org/us-gaap/" in fact["namespace"]]
    end = filing["report_date"]
    ticker = filing["ticker"]
    override = mappings.get("company_overrides", {}).get(ticker, {})
    matching = (override.get("accession_number") == filing["accession_number"]
                and override.get("source_sha256") == filing["sha256"]
                and override.get("cik") == filing["cik"])
    company_config = {**config, "recover_apple_classification_table": False}
    if matching:
        company_config.update(override)
    consolidated = mapped_research_facts(
        [fact for fact in standard if not fact["dimensions"]],
        [fact for fact in facts if not fact["dimensions"]],
        ticker, filing["cik"], config.get("research_custom_mappings", []),
    )
    checks = recovered_balance(facts, end, balance_checks(consolidated, end, config), company_config)
    manual = [row for row in mappings.get("manual_financial_disclosures", [])
              if row["accession_number"] == filing["accession_number"]]
    financial = {**filing, "source_sha256": filing["sha256"], "facts": facts}
    checks = recover_reviewed_debt(checks, financial, manual, original, company_config)
    return {
        "source_url": source_url,
        "source_sha256": source_hash,
        "minimum_ratios": {name: result.get("ratio") for name, result in checks.items() if name != "assets"},
        "failed_checks": overall(checks, {"status": "needs_review"})[1],
    }


def replay(archive_path, signal_dates, calendar, tickers, config, mappings):
    """Record one research outcome per ticker at each signal using eligible reports."""
    reports, monthly = {}, []
    with ZipFile(archive_path) as archive:
        catalog = [(prefix, filing) for prefix in CATALOGS
                   for filing in json.loads(archive.read(f"{prefix}/filing_catalog.json"))]
        by_accession = {filing["accession_number"]: (prefix, filing) for prefix, filing in catalog}

        @lru_cache(maxsize=None)
        def evidence(accession):
            prefix, filing = by_accession[accession]
            detail = inspect_filing(archive, prefix, filing, config, mappings)
            return {
                **detail,
                "ticker": filing["ticker"],
                "report_date": filing["report_date"],
                "available_from_session": next_session(filing["filing_date"], calendar,
                                                       filing.get("acceptance_datetime")),
            }

        for signal in signal_dates:
            latest, amendments = select_latest(catalog, signal, calendar)
            statuses = {}
            for ticker in tickers:
                if ticker not in latest:
                    statuses[ticker] = {"status": "needs_review", "reason": "no_available_report"}
                    continue
                _, filing = latest[ticker]
                accession = filing["accession_number"]
                report = reports.setdefault(accession, evidence(accession))
                age = (date.fromisoformat(signal) - date.fromisoformat(report["report_date"])).days
                blocked = (age > config["financial_max_age_days"] or any(
                    row["ticker"] == ticker and row["report_date"] >= filing["report_date"]
                    for _, row in amendments
                ))
                failed = bool(report["failed_checks"]) and not blocked
                statuses[ticker] = {
                    "status": "fails_initial_filters" if failed else "needs_review",
                    "accession": accession,
                    "reason": "stale_or_amended" if blocked else
                              "financial_floor_breach" if failed else "incomplete_screening_evidence",
                }
            monthly.append({"signal_date": signal, "stocks": statuses})
    return reports, monthly
