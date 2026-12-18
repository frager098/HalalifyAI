# Independent Shariah screening in Halalify

Open **Screening** in the app to see the 50-stock research snapshot as of 31 December 2025. Choose a stock to see its verdict, its individual checks, the evidence still needed and the original SEC filings. The published results show **22 failed, 28 need review and 0 passed**. [Original screening report](../reports/screening/ftse_yasaar_2025_v13/results.md)

| Result | Meaning |
| --- | --- |
| Failed | The evidence establishes a breach of at least one research filter. |
| Needs review | The available evidence leaves at least one required decision open. |
| Passed | All research checks are supported by verified evidence. App consumers must also honor the separate eligibility flag. |

## How HLAL is used

HLAL holdings show which securities the fund held on the reported date. Its prospectus describes how it tracks the FTSE Shariah USA Index, including sampling and permitted holdings outside the index. Halalify uses dated holdings for the portfolio study. The stock-level screen uses issuer evidence and the project’s research rules. [Fund prospectus](https://www.sec.gov/Archives/edgar/data/1683471/000089418925008945/ck0001683471-20250925.htm) · [Portfolio study](fyp_portfolio.md)

## What would resolve an open stock

All 28 unresolved stocks need evidence of revenue from prohibited activities and a complete interest and other non-compliant income check. Some also have an open balance-sheet check. AMD is an example where all three balance-sheet checks pass but the income and business checks remain open. The gaps file identifies the next evidence needed for each ticker. [Evidence gaps by stock](../reports/screening/ftse_yasaar_2025_v13/data_gaps.csv)

For a review, pair the company’s consolidated annual revenue with its gross interest earned and the relevant activity breakdown for the same fiscal period. Record the SEC accession or original issuer report, its publication date, and the exact note or table. A defensible upper bound can support a pass when it covers all relevant income and satisfies the rule. Keep a review open where part of the amount is unaccounted for. The registered rules include a 5% ceiling on combined interest and income from non-compliant activities relative to total revenue. [FTSE Yasaar rules, section 4.3](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-yasaar-global-equity-shariah-index-series-ground-rules.pdf#page=9)

## App integration

Start the three services using the app setup guide. HalalifyAPI sends the app’s `GET /api/v1/screening` request to `GET /fyp/screening` in HalalifyAI. The response includes `research_status`, `portfolio_eligible`, check results and outstanding review tasks for all 50 tickers. It reads the versioned report files in the checkout. [App setup guide](fyp_portfolio_app.md)

The Screening page can also show a dated third-party AAOIFI verdict. [Akinda setup and coverage](akinda_screening.md)
