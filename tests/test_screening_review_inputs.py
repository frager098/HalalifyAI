import pytest

from src.screening.export_review_inputs import amount, reported_fact, reviewed_total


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
