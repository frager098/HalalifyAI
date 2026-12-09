# Filing-note review for 28 undecided stocks

Reviewed 55 distinct SEC filings, covering the selected annual and
balance-sheet sources for all 28 undecided companies from V8. The
[filing-note handoff](../reports/screening/ftse_yasaar_2025_v9/filing_notes_review.json)
lists each source's date, accession, URL and download hash, with debt
rows and selected annual interest and segment revenue observations.
Those observations are inputs for review of income and business activity.

Four filings let us lower the highest possible recognized debt. The
research screen already bounds debt by total liabilities. Where a filing
separately reports unearned customer revenue or deferred income taxes,
deducting the lowest amount supported by the reported precision leaves
a conservative ceiling for debt. The remaining liabilities still include
anything that might be borrowing.

| Stock | Separately reported items | New maximum debt ÷ assets |
| --- | --- | ---: |
| MSFT | Current and noncurrent unearned revenue | 33.275% |
| CRM | Current unearned revenue | 21.155% |
| XOM | Deferred income tax liabilities | 32.173% |
| CVX | Deferred income tax liabilities | 30.967% |

All four cleared the individual debt check. Source filings
[Microsoft](https://www.sec.gov/Archives/edgar/data/789019/000119312525256321/msft-20250930.htm),
[Salesforce](https://www.sec.gov/Archives/edgar/data/1108524/000110852425000238/crm-20251031.htm),
[Exxon Mobil](https://www.sec.gov/Archives/edgar/data/34088/000003408825000061/xom-20250930.htm),
and [Chevron](https://www.sec.gov/Archives/edgar/data/93410/000009341025000108/cvx-20250930.htm).
The [FTSE Yasaar research rules](https://www.lseg.com/en/ftse-russell/indices/global-shariah)
and the December 31, 2025 evidence cutoff were retained.

The rerun produced 22 initial-filter failures, 28 cases needing review and
zero portfolio clearances. All 28 need a complete income and business
activity review. The reviewed filings contain amounts and segment clues,
with some income combined across categories and no completed
classification of all relevant activities. Overall stock decisions stayed
the same while four individual financial checks cleared.

[All 50 results](../reports/screening/ftse_yasaar_2025_v9/results.md) ·
[Per-stock remaining gaps](../reports/screening/ftse_yasaar_2025_v9/data_gaps.csv) ·
[Verification](../reports/screening/ftse_yasaar_2025_v9/result_checks.json)

The independent verifier recomputed the decisions and checked the time
cutoff. The focused screening test suite passed 82 tests.
