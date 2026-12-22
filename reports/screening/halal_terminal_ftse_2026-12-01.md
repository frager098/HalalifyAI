# Halal Terminal FTSE screening results for 1 December 2026

The December release covers all 50 stocks in the [registered Halalify universe](../../configs/screening_universe.json). The provider’s `ftse` column gives 24 Compliant, 18 Non-compliant and 8 Needs review. The release was checked on 22 December 2026. [Pinned December CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/5db6f3ccd4149516fa50073655ad873e80b3ff87/data/sp500-compliance.csv)

The date in each row is the CSV’s `as_of_date`, when Halal Terminal says it screened that stock. The CSV supplies the verdict but omits the underlying figures and failed checks. The notes below identify separate provider-stock-page evidence where available. Those pages can show a different screening date. [CSV schema and license](https://github.com/goww7/sp500-shariah-compliance/blob/master/README.md) · [Halal Terminal methodology](https://www.halalterminal.com/methodology)

## Compliant (24)

Halal Terminal marked these stocks as passing its FTSE screen. The CSV carries no individual check results. For example, Apple’s separate stock page reports debt/assets of 20.2%, cash and interest-bearing items/assets of 14.0%, and receivables plus cash/assets of 24.9%. Those figures fall below the corresponding FTSE Yasaar limits. Honeywell’s change from Non-compliant in the November CSV to Compliant in December remains unexplained. [Apple breakdown](https://www.halalterminal.com/stocks/AAPL) · [FTSE Yasaar ground rules](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-yasaar-global-equity-shariah-index-series-ground-rules.pdf#page=9) · [Pinned November CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/b625dfe1ecbc32415a944e3265503b70f8797a48/data/sp500-compliance.csv)

| Ticker | Screened on |
| --- | --- |
| AAPL | 2026-11-27 |
| MSFT | 2026-11-24 |
| NVDA | 2026-11-30 |
| AMD | 2026-11-25 |
| AVGO | 2026-11-27 |
| ADBE | 2026-11-28 |
| CSCO | 2026-11-27 |
| INTC | 2026-12-01 |
| GOOGL | 2026-11-26 |
| META | 2026-11-27 |
| AMZN | 2026-11-30 |
| TSLA | 2026-12-01 |
| NKE | 2026-11-24 |
| COST | 2026-11-28 |
| WMT | 2026-11-30 |
| JNJ | 2026-11-28 |
| ABT | 2026-11-28 |
| DHR | 2026-11-28 |
| HON | 2026-11-25 |
| XOM | 2026-12-01 |
| CVX | 2026-12-01 |
| COP | 2026-11-28 |
| SLB | 2026-11-29 |
| LIN | 2026-11-27 |

## Non-compliant (18)

The FTSE Yasaar rules require debt below 33.333% of total assets and cash plus receivables below 50% of total assets. The figures in this table are from separate Halal Terminal pages and should be read with their screening dates. [FTSE Yasaar ground rules](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-yasaar-global-equity-shariah-index-series-ground-rules.pdf#page=9)

| Ticker | Screened on | Available reason |
| --- | --- | --- |
| ORCL | 2026-11-28 | Debt/assets 52.4% in the July stock-page result. [ORCL](https://www.halalterminal.com/stocks/ORCL) |
| CRM | 2026-11-24 | Debt/assets 36.0%. [CRM](https://www.halalterminal.com/stocks/CRM) |
| HD | 2026-11-30 | Debt/assets 47.7%. [HD](https://www.halalterminal.com/stocks/HD) |
| LOW | 2026-11-24 | Debt/assets 67.0%. [LOW](https://www.halalterminal.com/stocks/LOW) |
| SBUX | 2026-11-30 | Debt/assets 46.8%. [SBUX](https://www.halalterminal.com/stocks/SBUX) |
| MCD | 2026-11-25 | Debt/assets 72.0%. [MCD](https://www.halalterminal.com/stocks/MCD) |
| LLY | 2026-11-30 | Debt/assets 33.4%. [LLY](https://www.halalterminal.com/stocks/LLY) |
| ABBV | 2026-11-25 | Specific failed check unverified. |
| MRK | 2026-11-28 | Specific failed check unverified. |
| TMO | 2026-11-28 | Specific failed check unverified. |
| CAT | 2026-11-27 | Debt/assets 33.9%. [CAT](https://www.halalterminal.com/stocks/CAT) |
| DE | 2026-11-30 | Receivables plus cash/assets 63.5% in the FTSE verdict panel. [DE](https://www.halalterminal.com/stocks/DE) |
| UPS | 2026-11-29 | Reported debt/assets 35.9%. [UPS](https://www.halalterminal.com/stocks/UPS) |
| UNP | 2026-11-30 | Debt/assets 41.8%. [UNP](https://www.halalterminal.com/stocks/UNP) |
| PG | 2026-12-01 | The provider reports debt/assets of 34.1%. The September filing gives 29.24% using reported current and long-term debt. The provider’s inputs remain unverified. [PG](https://www.halalterminal.com/stocks/PG) · [September 10-Q](https://www.sec.gov/Archives/edgar/data/80424/000008042426000256/pg-20260930.htm) |
| KO | 2026-11-28 | Debt/assets 38.7%. [KO](https://www.halalterminal.com/stocks/KO) |
| PEP | 2026-11-24 | Debt/assets 46.3%. [PEP](https://www.halalterminal.com/stocks/PEP) |
| NEE | 2026-11-30 | Debt/assets 47.1% in the August stock-page result. [NEE](https://www.halalterminal.com/stocks/NEE) |

PG changed from Compliant in the November CSV. P&G disclosed new borrowing between its October 26 and December 1 screening dates. The disclosures could help explain why a later calculation differs from the September balance sheet. Halal Terminal’s calculation still needs the debt components, repayments and asset figure it used. [October 30 Form 8-K](https://www.sec.gov/Archives/edgar/data/80424/000162828026068591/pg-20261030.htm) · [November 2 Form 8-K](https://www.sec.gov/Archives/edgar/data/80424/000162828026068909/pg-20261102.htm)

## Needs review (8)

Every row below has `ftse = insufficient_data` and a separate `overall_status = non_compliant`. Halalify derives the badge from `ftse`. The publisher explains that stocks excluded on business activity can have an insufficient-data result in the methodology-specific columns. [Dataset documentation](https://github.com/goww7/sp500-shariah-compliance/blob/master/README.md)

| Ticker | Screened on | Available reason or business-screen context |
| --- | --- | --- |
| NFLX | 2026-11-24 | The provider flags entertainment under its business screen. [NFLX](https://www.halalterminal.com/stocks/NFLX) |
| GE | 2026-11-30 | The provider flags defense revenue above its 5% tolerance. [GE](https://www.halalterminal.com/stocks/GE) |
| JPM | 2026-11-27 | The provider flags financial services under its business screen. [JPM](https://www.halalterminal.com/stocks/JPM) |
| BAC | 2026-11-30 | Stock-specific reason for the December FTSE row unverified. |
| GS | 2026-11-30 | The provider flags financial services under its business screen. [GS](https://www.halalterminal.com/stocks/GS) |
| MS | 2026-11-29 | Stock-specific reason for the December FTSE row unverified. |
| V | 2026-11-30 | The provider flags financial services under its business screen. [V](https://www.halalterminal.com/stocks/V) |
| MA | 2026-11-30 | Stock-specific reason for the December FTSE row unverified. |

Screening data from Halal Terminal’s S&P 500 Shariah Compliance Dataset, licensed under CC BY 4.0. Halalify filtered the CSV to its registered stocks, mapped the FTSE verdicts to display labels, and added explanatory notes from the cited sources. This report records provider verdicts for application screening. Portfolio eligibility requires the separately approved methodology and dated evidence. [Halal Terminal](https://www.halalterminal.com/) · [Dataset](https://github.com/goww7/sp500-shariah-compliance) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
