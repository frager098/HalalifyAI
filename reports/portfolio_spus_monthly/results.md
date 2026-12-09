# Monthly SPUS portfolio backtest

From **1 August 2024 through 31 December 2025**, three portfolios started with **$10,000** each and were valued on the same **356 trading days**. The two stock portfolios reset their weights at the first trading-day close of each month, for **17 allocations**. SPY was bought at the first close and held through the last close.

| Strategy | Ending value | Total return | Largest drop from a closing peak | Annualized volatility | Average monthly turnover |
| --- | ---: | ---: | ---: | ---: | ---: |
| Prediction-weighted | $11,691.66 | +16.92% | 18.24% | 15.53% | 6.18% |
| Equal weight | $12,182.83 | +21.83% | 19.45% | 17.08% | 3.37% |
| SPY | $12,787.51 | +27.88% | 18.75% | 18.04% | — |

Prediction weighting earned **4.91 percentage points less** than equal weight and **10.96 points less** than SPY. It had lower daily-return volatility and a smaller peak-to-trough decline than both. It also traded more than equal weight. Turnover measures the share of portfolio value shifted between holdings at a rebalance. Its monthly average excludes the initial purchase.

## What each strategy used

- **Portfolio stocks.** At each rebalance, both stock strategies used the same intersection of the FYP’s 50 stocks and the latest SPUS Form N-PORT holdings that had been public before the prediction date. Coverage ranged from 29 to 32 stocks. SPUS describes its industry screening as AAOIFI-guided. This is a historical fund-holdings filter using public snapshots with a reporting lag. A monthly rebalance can reuse a previous quarter’s public list. [SPUS fund overview](https://www.sp-funds.com/spus/) · [SEC Form N-PORT data](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets)
- **Prediction-weighted.** At the previous trading day’s close, the 20-session Phase 9 models scored stocks using the frozen Phase 6 feature dataset and all 50 peers. The portfolio reused the short demo’s fixed tilts. Higher projected return and lower projected risk each increased a stock’s weight. The same model files were used for all months, with the last training label ending on 28 June 2024. The return model matches the documented original file. The reproduced risk model matches the published fixture probabilities, with a different serialized checksum. [Model and weighting details](../portfolio_demo_spus_phase9/results.md)
- **Equal weight.** The same eligible stocks were given the same starting allocation at each monthly close. Both portfolios used that day’s adjusted close for the rebalance, then held through the next rebalance close.
- **SPY.** SPY provides a broad-market comparison over the same dates. It is outside the stock-selection rule.

Each portfolio used adjusted closes and simulated fractional allocations. Results are gross of costs, taxes and purification. This already viewed period is retrospective development evidence. The original [FTSE Yasaar screening results](../screening/ftse_yasaar_2025_v10/results.csv) are separate.

## Holdings publication dates

| Holdings as of | SEC accepted the filing | FYP matches |
| --- | --- | ---: |
| 31 May 2024 | [26 July 2024](https://www.sec.gov/Archives/edgar/data/1742912/000200032424001962/0002000324-24-001962-index.htm) | 31 |
| 31 August 2024 | [25 October 2024](https://www.sec.gov/Archives/edgar/data/1742912/000200032424003031/0002000324-24-003031-index.htm) | 31 |
| 30 November 2024 | [29 January 2025](https://www.sec.gov/Archives/edgar/data/1742912/000200032425000189/0002000324-25-000189-index.htm) | 31 |
| 28 February 2025 | [29 April 2025](https://www.sec.gov/Archives/edgar/data/1742912/000200032425001560/0002000324-25-001560-index.htm) | 32 |
| 31 May 2025 | [29 July 2025](https://www.sec.gov/Archives/edgar/data/1742912/000200032425002489/0002000324-25-002489-index.htm) | 31 |
| 31 August 2025 | [29 October 2025](https://www.sec.gov/Archives/edgar/data/1742912/000200032425004070/0002000324-25-004070-index.htm) | 29 |

The [inputs](inputs.json) contain holdings source hashes, model provenance and the probabilities used at every rebalance. The [results](results.json) contain all daily values, weight changes and turnover. All **1,068** daily portfolio and benchmark values were independently reconciled to audited prices.

## Rerun

From the repository root, use the existing cleaning dependencies and the registered audited price file, or pass its location with `--prices PATH`. The command reads the published forecasts and dated holdings in `inputs.json` and creates the output JSON in a new directory.

```bash
python -m src.portfolio_monthly --out reports/generated/spus_monthly
```
