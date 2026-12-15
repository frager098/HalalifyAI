import pytest

from src.screening.export_review_inputs import BALANCE_CHECKS, amount, export_company, reported_fact, reviewed_total


def test_unknown_dollars_stay_null_and_reviewed_zero_stays_zero():
    assert amount(None) is None
    assert amount("0") == "0"
    assert reviewed_total({"minimum_amount": "50"}) is None
    assert reviewed_total({"minimum_amount": "0", "reviewed_evidence": {"coverage_confirmed": True}}) == "0"


def test_reported_fact_requires_dated_usd_provenance():
    source = {
        "unit": "USD", "source_url": "https://www.sec.gov/example",
        "period_start": "2024-01-01", "period_end": "2024-12-31",
        "available_from_session": "2025-01-02", "accession_number": "sample",
        "value_decimal": "1.25e9",
    }
    assert reported_fact(source, "2025-12-31")["amount_usd"] == "1250000000"
    for invalid in (dict(source, unit="EUR"), dict(source, available_from_session="2026-01-02")):
        with pytest.raises(ValueError, match="unavailable at cutoff"):
            reported_fact(invalid, "2025-12-31")


def test_export_keeps_combined_income_separate_from_gross_interest():
    cutoff = "2025-12-31"
    combined = {
        "concept": "SourceReviewedAnnualTable",
        "classification": "combined_interest_and_dividends_not_separate_gross_interest",
        "unit": "USD",
        "value_decimal": "791000000",
        "period_start": "2024-10-01",
        "period_end": "2025-09-30",
        "available_from_session": "2025-11-07",
        "accession_number": "sample",
        "source_url": "https://www.sec.gov/example",
    }
    company = {
        "ticker": "V", "cik": "0001403161", "as_of_date": cutoff,
        "available_from_session": "2025-11-07", "reporting_date": "2025-09-30",
        "accession_number": "sample", "source_url": "https://www.sec.gov/example",
        "research_status": "needs_review", "portfolio_eligible": False,
        "failed_checks": [], "missing_or_incomplete_checks": ["income"],
        "business": {"status": "needs_review"},
        "checks": {
            **{key: {"status": "passes_filter"} for key in BALANCE_CHECKS},
            "assets": None,
            "income": {"status": "needs_review", "recovered_interest_disclosures": [combined]},
        },
    }

    income = export_company(company, None, cutoff)["annual_income"]
    assert income["reported_combined_interest_observations"] == [reported_fact(combined, cutoff)]
    assert income["reported_interest_component"] is None
    assert income["reviewed_noncompliant_income_total_usd"] is None
