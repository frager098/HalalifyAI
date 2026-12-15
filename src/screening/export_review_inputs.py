"""Export the verified screening inputs and a dated Wahed holdings cross-check."""

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
from xml.etree import ElementTree

from src.data.reconciliation import save_json, sha256


NS = {"n": "http://www.sec.gov/edgar/nport"}
CUTOFF = "2025-12-31"
WAHED = {
    "name": "Wahed FTSE USA Shariah ETF",
    "ticker": "HLAL",
    "index": "FTSE Shariah USA Index",
    "screening_consultant": "Yasaar Limited",
    "series_id": "S000065986",
    "holdings_as_of": "2025-08-31",
    "sec_accepted_at_et": "2025-10-29T11:12:41-04:00",
    "accession_number": "0000894189-25-012333",
    "filing_index_url": "https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/0000894189-25-012333-index.htm",
    "source_url": "https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/primary_doc.xml",
    "source_sha256": "2edac147762ec712a746d3562e7091d3c0acaed168ecdb9c92a0e441b49810d7",
    "prospectus_url": "https://www.sec.gov/Archives/edgar/data/1683471/000089418925008945/ck0001683471-20250925.htm",
}
BALANCE_CHECKS = ("debt", "cash_and_interest_items", "receivables_and_cash")


def read_wahed_positions(path):
    if sha256(path) != WAHED["source_sha256"]:
        raise ValueError("Wahed XML differs from the registered SEC filing")
    root = ElementTree.parse(path)
    if (root.findtext(".//n:seriesId", namespaces=NS) != WAHED["series_id"]
            or root.findtext(".//n:repPdDate", namespaces=NS) != WAHED["holdings_as_of"]
            or WAHED["sec_accepted_at_et"][:10] > CUTOFF):
        raise ValueError("Wahed filing series, period or availability differs")

    positions = {}
    for row in root.findall(".//n:invstOrSec", NS):
        identifier = row.find("n:identifiers/n:ticker", NS)
        if (identifier is None or row.findtext("n:assetCat", namespaces=NS) != "EC"
                or row.findtext("n:payoffProfile", namespaces=NS) != "Long"
                or Decimal(row.findtext("n:valUSD", namespaces=NS)) <= 0):
            continue
        ticker = identifier.attrib["value"]
        if ticker in positions:
            raise ValueError(f"Duplicate Wahed equity ticker: {ticker}")
        positions[ticker] = {"reported_name": row.findtext("n:name", namespaces=NS),
                             "reported_cusip": row.findtext("n:cusip", namespaces=NS)}
    return positions


def amount(value):
    """Preserve exact USD precision, including the distinction between null and zero."""
    if value is None:
        return None
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError(f"Invalid screening amount: {value}")
    return format(number, "f")


def reported_fact(fact, cutoff):
    if fact is None:
        return None
    if (fact.get("unit") != "USD" or not fact.get("source_url")
            or not fact["period_start"] < fact["period_end"] <= cutoff
            or fact["available_from_session"] > cutoff):
        raise ValueError("A reported fact is unverified, non-USD or unavailable at cutoff")
    return {
        "amount_usd": amount(fact.get("value_decimal", fact.get("value"))),
        "label": fact.get("row_label") or fact.get("reported_label") or fact.get("source_table_row_label"),
        "period_start": fact["period_start"],
        "period_end": fact["period_end"],
        "first_eligible_session": fact["available_from_session"],
        "accession_number": fact["accession_number"],
        "source_url": fact["source_url"],
    }


def reviewed_total(check):
    if check.get("reviewed_evidence", {}).get("coverage_confirmed") is True:
        return amount(check["minimum_amount"])
    return None


def export_company(company, wahed_position, cutoff):
    if company["as_of_date"] != cutoff or company["available_from_session"] > cutoff:
        raise ValueError(f'Unexpected financial cutoff for {company["ticker"]}')
    checks = company["checks"]
    income = checks["income"]
    return {
        "ticker": company["ticker"],
        "cik": company["cik"],
        "research_status": company["research_status"],
        "portfolio_eligible": company["portfolio_eligible"],
        "failed_checks": company["failed_checks"],
        "open_checks": company["missing_or_incomplete_checks"],
        "balance_sheet": {
            "period_end": company["reporting_date"],
            "first_eligible_session": company["available_from_session"],
            "accession_number": company["accession_number"],
            "source_url": company["source_url"],
            "reported_total_assets_usd": amount((checks["assets"] or {}).get("value")),
            "checks": {
                key: {
                    "status": checks[key]["status"],
                    "observed_minimum_usd": amount(checks[key].get("minimum_amount")),
                    "source_backed_maximum_usd": amount(checks[key].get("maximum_amount")),
                    "completeness": checks[key].get("completeness"),
                }
                for key in BALANCE_CHECKS
            },
        },
        "annual_income": {
            "status": income["status"],
            "reported_revenue_observation": reported_fact(income.get("revenue_candidate"), cutoff),
            "reported_interest_component": reported_fact(income.get("interest_candidate"), cutoff),
            "reported_combined_interest_observations": [
                reported_fact(fact, cutoff)
                for fact in income.get("recovered_interest_disclosures", [])
                if fact.get("classification") == "combined_interest_and_dividends_not_separate_gross_interest"
                and fact.get("concept") == "SourceReviewedAnnualTable"
            ],
            "reviewed_noncompliant_income_total_usd": reviewed_total(income),
        },
        "business_activity": {
            "status": company["business"]["status"],
            "source_url": company["business"].get("source_url"),
            "reviewed_prohibited_revenue_total_usd": reviewed_total(company["business"]),
        },
        "wahed_holding": wahed_position,
    }


def run(screen_path, verification_path, universe_path, wahed_path, out):
    screen = json.loads(screen_path.read_text(encoding="utf-8"))
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    result_hash = sha256(screen_path)
    if (screen["summary"]["evidence_as_of"] != CUTOFF
            or verification["results_sha256"] != result_hash
            or not all(verification[name] for name in ("universe_exact", "no_duplicate_tickers",
                       "arithmetic_matches", "decisions_recomputed", "no_future_selected_sources"))
            or verification["unsafe_eligibility_flags"]):
        raise ValueError("Expected a verified screening result for the registered cutoff")
    universe = json.loads(universe_path.read_text(encoding="utf-8"))["company_tickers"]
    companies = screen["companies"]
    if len(universe) != 50 or [row["ticker"] for row in companies] != universe:
        raise ValueError("Expected the original ordered 50-stock universe")
    positions = read_wahed_positions(wahed_path)
    rows = [export_company(row, positions.get(row["ticker"]), CUTOFF) for row in companies]
    output = {
        "schema_version": 1,
        "information_cutoff": CUTOFF,
        "currency": "USD",
        "amount_encoding": "decimal strings; null indicates unavailable or unreviewed",
        "method": screen["summary"]["profile"]["reference"],
        "screening_results_sha256": result_hash,
        "external_holdings_source": WAHED,
        "holdings_interpretation": "Holding is direct evidence of a dated fund position. A null position has no inferred verdict.",
        "counts": {
            "companies": len(rows),
            "research_statuses": dict(Counter(row["research_status"] for row in rows)),
            "portfolio_eligible": sum(row["portfolio_eligible"] for row in rows),
            "annual_revenue_observations": sum(row["annual_income"]["reported_revenue_observation"] is not None for row in rows),
            "reported_interest_components": sum(row["annual_income"]["reported_interest_component"] is not None for row in rows),
            "reviewed_prohibited_revenue_totals": sum(row["business_activity"]["reviewed_prohibited_revenue_total_usd"] is not None for row in rows),
            "wahed_holdings_by_research_status": dict(Counter(row["research_status"] for row in rows if row["wahed_holding"])),
        },
        "companies": rows,
    }
    save_json(out, output)
    print(json.dumps(output["counts"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("screen", "verification", "universe", "wahed", "out"):
        parser.add_argument(f"--{flag}", required=True, type=Path)
    args = parser.parse_args()
    run(args.screen, args.verification, args.universe, args.wahed, args.out)
