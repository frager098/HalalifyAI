# Phase 2 v2 — SEC identity and timing audit

Audit scope is development data before 1 July 2024. The final test stayed closed. This audit used the older October 2 SEC submissions ZIP with annual screening and predecessor records. The requested October 9 snapshot was unavailable.

| Check | Result |
| --- | --- |
| Financial filing identity | All 1,472 reviewed filings across 49 tickers matched the submissions ZIP on ticker, SEC issuer ID (CIK), accession, form, filing date, report period, and primary document. |
| Financial availability | All 206,081 populated asset or cash observations met the filing-date availability rule. The reviewed issuer and filing checks cover 89,609 paired stock-date rows. XOM remains missing in the verified financial feature set. |
| SEC 8-K timing | All 627 scored filings matched an archived accession, issuer, filing date, form, and document. Their counts and scores reconciled across all 56,500 development stock-date rows in the sentiment table. |
| GDELT timing | All 3,492,796 candidate archive timestamps matched the exported New York date. All 1,643 inventory days were present. Candidate totals and the daily feature table's archive batch counts reconciled. |

The SEC 8-K sources differ by four or five hours for 139 acceptance timestamps. Both recorded times preceded the assigned market session in all 139 cases. The feature uses the official filing date and the next eligible session. Retain the timestamp discrepancy in the audit and use the filing-date rule for the comparison.

The October ZIP lacks 68 referenced history pages. The verified results cover the exact filings checked above. Continuous historical ticker and exchange identity for every market row requires additional evidence. GDELT supplies an archive observation time. The audit leaves publisher publication time and independent reproduction of ticker-level GDELT tone open. There were 3,726 stock-date rows with archive batches and no scored news. Keep those distinct from neutral sentiment.

The local audit report is `reports/model_evaluation/model_evaluation_v2/phase2_input_audit_v1.json`. It records input checksums and accession-level exceptions. No source data, labels, or production models changed.

## Verified scores and shared development dataset

The archived headline filters, ticker matching, deduplication, and session assignment from sentiment commit `704b9ca` reproduced the daily tone, article counts, and archive coverage for all **56,500 development stock-date rows**. The largest score difference was below 10⁻¹⁶. The 2024 export was restricted to New York archive dates before 1 July.

The shared dataset at `data/processed/model_inputs/phase2_four_way_development_v1/development_dataset.csv` has **54,500 rows across 50 stocks**, from 2 January 2020 to 30 May 2024. The last outcome ends 28 June 2024. There are 44,386 rows with verified SEC financials, 50,895 with GDELT scores, and 597 with SEC 8-K scores. Blank scores represent missing observations. An observed neutral score remains zero.

The adjacent `manifest.json` records source checksums, feature lists, and matching row hashes for all four walk-forward folds. Each model task uses the same train and validation rows across market only, market + SEC, market + sentiment, and market + both. Training outcomes end before each validation period. Fit imputation and risk cutoffs inside each training fold. The data files are Git-ignored. The four-way training run and the final test are still pending.
