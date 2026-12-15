# HLAL equal-weight portfolio

The **2025-12-31** Shariah screen excludes **AAPL, TMO, UPS**.
This is a hindsight comparison because the screen is dated after the portfolio entry.

At the close on **2025-10-30**, the demo split **$10,000**
equally across **20 stocks** and held them through **2025-12-31**.
The comparison put the same amount into **SPY**, an S&P 500 fund.

| | Demo portfolio | SPY comparison |
| --- | ---: | ---: |
| Ending value | $10,236.11 | $10,060.37 |
| Period return | +2.36% | +0.60% |
| Largest drop from a previous close peak | 3.61% | 4.51% |

The simulation uses adjusted closes and assumes fractional allocations. Trading costs,
taxes and purification are outside its scope. All holdings start at the same weight
and drift with their returns. SPY serves only as a broad-market comparison.
The stock list comes from **HLAL** holdings dated **2025-08-31**.
The filing was public before entry. [SEC holdings filing](https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/0000894189-25-012333-index.htm)
HalalifyAI reports its own Shariah screening results separately.

## Holdings

| Ticker | Starting weight | Ending weight | Period return |
| --- | ---: | ---: | ---: |
| MSFT | 5.00% | 4.50% | -7.84% |
| AMD | 5.00% | 4.10% | -15.96% |
| ADBE | 5.00% | 5.04% | +3.17% |
| CRM | 5.00% | 5.05% | +3.39% |
| CSCO | 5.00% | 5.16% | +5.65% |
| INTC | 5.00% | 4.49% | -8.12% |
| GOOGL | 5.00% | 5.44% | +11.27% |
| META | 5.00% | 4.84% | -0.88% |
| TSLA | 5.00% | 4.99% | +2.19% |
| NKE | 5.00% | 4.83% | -1.21% |
| JNJ | 5.00% | 5.38% | +10.16% |
| MRK | 5.00% | 6.01% | +23.04% |
| ABT | 5.00% | 4.91% | +0.49% |
| DHR | 5.00% | 5.21% | +6.60% |
| XOM | 5.00% | 5.17% | +5.84% |
| CVX | 5.00% | 4.90% | +0.39% |
| COP | 5.00% | 5.24% | +7.19% |
| SLB | 5.00% | 5.20% | +6.52% |
| PG | 5.00% | 4.68% | -4.19% |
| LIN | 5.00% | 4.86% | -0.46% |

## Return and risk predictions

Phase 9 predictions as of **2025-10-29** cover the next 20 trading sessions.
The demo shows the most likely class for each forecast. Allocation follows the equal-weight rule.
These forecasts are for research. The return class describes expected performance relative to peers.

| Ticker | Return prediction | Risk prediction |
| --- | --- | --- |
| MSFT | Middle | Low |
| AMD | Higher | High |
| ADBE | Lower | Medium |
| CRM | Middle | Medium |
| CSCO | Middle | Low |
| INTC | Higher | High |
| GOOGL | Higher | Medium |
| META | Middle | Medium |
| TSLA | Higher | High |
| NKE | Higher | High |
| JNJ | Middle | Low |
| MRK | Middle | Medium |
| ABT | Middle | Low |
| DHR | Middle | High |
| XOM | Middle | Low |
| CVX | Middle | Low |
| COP | Middle | Medium |
| SLB | Middle | Medium |
| PG | Middle | Low |
| LIN | Middle | Medium |

See [results.json](results.json) for daily closing values, class probabilities and input hashes.
