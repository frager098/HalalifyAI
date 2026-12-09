# Shariah screening evidence refresh

This run used the existing FTSE Yasaar v4.6 public research filters for all
50 stocks and the original historical evidence cutoff of December 31, 2025.
It downloaded and checked 16 target annual filings, then reran the screen
against the retained, hash-verified source archive.

| Company | Recovered observation | Scope |
| --- | --- | --- |
| Goldman Sachs (GS) | USD 53.512 billion annual net revenue | Reported after interest expense. Its use as the screening denominator still requires review. |
| Morgan Stanley (MS) | USD 61.761 billion annual net revenue | Reported after interest expense. Its use as the screening denominator still requires review. |
| Deere (DE) | USD 420 million interest income | The disclosed amount excludes Financial Services and covers only part of the company's interest income. |

The figures were checked both in the retained evidence and in the fresh SEC
downloads. [Goldman Sachs Form 10-K](https://www.sec.gov/Archives/edgar/data/886982/000088698225000005/gs-20241231.htm)
[Morgan Stanley Form 10-K](https://www.sec.gov/Archives/edgar/data/895421/000089542125000304/ms-20241231.htm)
[Deere Form 10-K](https://www.sec.gov/Archives/edgar/data/315189/000110465925122321/de-20251102x10k.htm)

## What remains

- Assets, cash and at least one debt observation are available for all 50 stocks.
- Annual revenue observations increased from 48 to 50. The two newly found net revenue figures still need denominator review.
- Separate interest observations or components increased from 38 to 39. Eleven companies still lack a separate observation in the reviewed annual evidence.
- Accounts-receivable candidate coverage is 47 of 50. The three gaps are JPM, BAC and MS. Broad banking balances require review before they can be used as trade receivables.
- All 50 still lack a completed source-bound review of gross interest and non-compliant activities income. The undecided companies also need a reviewed business activity and revenue breakdown.

The rerun yielded **22 initial-filter failures, 28 cases needing review and zero
complete research passes**. Zero stocks were cleared for portfolio use. The
independent verifier reproduced the previous decisions and balance-sheet
ratios and checked the exact 50-stock universe and cutoff. The 73 focused
screening tests passed.

## Files

- [All 50 screening results](../reports/screening/ftse_yasaar_2025_v8/results.md)
- [Per-stock missing data and sources](../reports/screening/ftse_yasaar_2025_v8/data_gaps.csv)
- [Field coverage](../reports/screening/ftse_yasaar_2025_v8/field_coverage.json)
- [Source download checks](../reports/screening/ftse_yasaar_2025_v8/source_checks.json)
- [Independent verification](../reports/screening/ftse_yasaar_2025_v8/result_checks.json)

Use the retained archive, evidence, notes and API snapshots documented in the
[V7 runbook](screening_source_repair_20261024.md) to reproduce this run. Set a
new output path for each rerun to preserve previous reports.
