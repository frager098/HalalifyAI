# Monthly HLAL equal-weight portfolio versus SPY

From **1 August 2024 to 31 December 2025**, the two portfolios each started with **$10,000** and were valued on the same **356 trading days**. The HLAL-based portfolio reset weights at the first trading-day close of each month, for **17 allocations**. SPY was held throughout.

| Strategy | Ending value | Total return | Largest drop from a closing peak | Annualized volatility | Average monthly turnover |
| --- | ---: | ---: | ---: | ---: | ---: |
| HLAL-based equal weight | $11,825.27 | +18.25% | 19.37% | 17.35% | 4.13% |
| SPY | $12,787.51 | +27.88% | 18.75% | 18.04% | — |

SPY earned **9.62 percentage points more** in this window.

## What the portfolio knew at each rebalance

The portfolio started with the most recent HLAL holdings already public before the previous trading day’s close. Each fund filing records a snapshot with a publication lag. It includes the intersection of the fund’s positive long equity positions and the project’s 50 stocks. [Wahed fund methodology](https://www.wahed.com/hlal)

The project recalculated its initial financial failure checks from archived original SEC filings that would already have been available. Issuer filings become usable on the first trading session after the SEC filing day. The replay uses the project’s fixed FTSE Yasaar research profile, source-matched tagging and borrowing reviews, and blocks financial decisions from stale or amended evidence. It does not use the December 2025 verdicts to decide earlier trades. The monthly audit records which filing and ratio supported a failure. [FTSE Yasaar financial rules](https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-yasaar-global-equity-shariah-index-series-ground-rules.pdf#page=9)

The financial replay covers the debt, cash and interest-bearing items, and cash and receivables checks. Existing reviewed business failures in the project relate to stocks outside these HLAL snapshots. Full prohibited-income figures were unavailable, so every included stock still had a research status of **Needs review**. The fund list provides the portfolio selection basis. The project’s original 50-stock screening report remains a separate record. [Original Shariah screening](../screening/ftse_yasaar_2025_v13/results.md)

| HLAL holdings dated | SEC filing accepted | Matches in the 50-stock universe |
| --- | --- | ---: |
| 2024-05-31 | [2024-07-29](https://www.sec.gov/Archives/edgar/data/1683471/000114554924046260/0001145549-24-046260-index.htm) | 25 |
| 2024-08-31 | [2024-10-18](https://www.sec.gov/Archives/edgar/data/1683471/000114554924064071/0001145549-24-064071-index.htm) | 24 |
| 2024-11-30 | [2025-01-24](https://www.sec.gov/Archives/edgar/data/1683471/000114554925003191/0001145549-25-003191-index.htm) | 24 |
| 2025-02-28 | [2025-04-28](https://www.sec.gov/Archives/edgar/data/1683471/000114554925027271/0001145549-25-027271-index.htm) | 24 |
| 2025-05-31 | [2025-07-30](https://www.sec.gov/Archives/edgar/data/1683471/000114554925049786/0001145549-25-049786-index.htm) | 24 |
| 2025-08-31 | [2025-10-29](https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/0000894189-25-012333-index.htm) | 23 |

| Rebalance close | Screening signal | Stocks held | Excluded for a dated financial failure |
| --- | --- | ---: | --- |
| 2024-08-01 | 2024-07-31 | 23 | LLY, TMO |
| 2024-09-03 | 2024-08-30 | 22 | LLY, MRK, TMO |
| 2024-10-01 | 2024-09-30 | 22 | LLY, MRK, TMO |
| 2024-11-01 | 2024-10-31 | 22 | MRK, TMO |
| 2024-12-02 | 2024-11-29 | 23 | TMO |
| 2025-01-02 | 2024-12-31 | 23 | TMO |
| 2025-02-03 | 2025-01-31 | 23 | TMO |
| 2025-03-03 | 2025-02-28 | 24 | — |
| 2025-04-01 | 2025-03-31 | 24 | — |
| 2025-05-01 | 2025-04-30 | 24 | — |
| 2025-06-02 | 2025-05-30 | 23 | TMO |
| 2025-07-01 | 2025-06-30 | 23 | TMO |
| 2025-08-01 | 2025-07-31 | 23 | TMO |
| 2025-09-02 | 2025-08-29 | 22 | TMO, UPS |
| 2025-10-01 | 2025-09-30 | 22 | TMO, UPS |
| 2025-11-03 | 2025-10-31 | 21 | TMO, UPS |
| 2025-12-01 | 2025-11-28 | 20 | AAPL, TMO, UPS |

## Return and risk forecasts

The monthly forecast tables display 384 return and risk forecast pairs. Each pair also has saved class probabilities. The frozen Phase 9 models use the previous trading day’s inputs and predict 20 trading sessions ahead. Their training labels ended on 28 June 2024. The models were reused for inference and supplied no input to the portfolio weights or screening. [Forecast tables](forecasts.md) · [Forecast data](forecasts.json)

The backtest uses adjusted closes and fractional allocations. Figures are gross of trading costs, taxes and purification. This is retrospective research on the project’s fixed stock universe. The universe can introduce survivorship bias.

## Reproduce

Install the cleaning and screening dependencies using the project requirements files. Put the audited price CSV at the registered location in the data pipeline configuration or pass it with the prices option.

```bash
python -m pip install -r requirements-cleaning.txt -r requirements-screening.txt
python -m src.portfolio_hlal_monthly
```

The command reads the [dated holdings and screening audit](inputs.json) and the audited prices, then writes both portfolios’ daily values and 17 allocations to a JSON file. It also formats the saved forecasts in a separate Markdown file. To replay the SEC evidence, also pass the retained source ZIP with `--archive` and the six original N-PORT indexes and XML files with `--filings`. The index filenames use the accession followed by the SEC index filename. The XML filenames use the accession followed by `-primary_doc.xml`.

- [Portfolio allocations, daily values, and performance](results.json)
- [Dated holdings and per-stock screening evidence](inputs.json)
- [Final FYP setup and rationale](../../docs/fyp_portfolio.md)
