from src.data_pipeline.build_phase10_sic_sectors import classify, issuer_at


def test_xom_uses_the_predecessor_cik_before_redomiciliation():
    assert issuer_at("XOM", 2115436, "2025-11-28") == 34088
    assert issuer_at("XOM", 2115436, "2026-07-01") == 2115436


def test_sector_panel_uses_prior_filings_only():
    filings = [
        {"filing_date": "2024-05-03", "sic": "3571", "adsh": "first"},
        {"filing_date": "2024-07-31", "sic": "7372", "adsh": "second"},
    ]
    july = classify("EXAMPLE", 1, "2024-07-31", filings)
    august = classify("EXAMPLE", 1, "2024-08-30", filings)
    assert (july["sector_id"], july["accession"]) == ("D", "first")
    assert (august["sector_id"], august["accession"]) == ("I", "second")


def test_unclassifiable_sic_is_excluded():
    filings = [{"filing_date": "2024-05-03", "sic": "9999"}]
    result = classify("EXAMPLE", 1, "2024-07-31", filings)
    assert result["sector_id"] == ""
    assert result["exclusion_reason"] == "missing_or_unmapped_sic"
