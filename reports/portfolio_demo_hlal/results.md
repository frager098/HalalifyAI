# HLAL equal-weight portfolio

At the close on **2025-10-30**, the demo split **$10,000**
equally across **23 stocks** and held them through **2025-12-31**.
The comparison put the same amount into **SPY**, an S&P 500 fund.

| | Demo portfolio | SPY comparison |
| --- | ---: | ---: |
| Ending value | $10,251.74 | $10,060.37 |
| Period return | +2.52% | +0.60% |
| Largest drop from a previous close peak | 3.35% | 4.51% |

The simulation uses adjusted closes and assumes fractional allocations. Trading costs,
taxes and purification are outside its scope. All holdings start at the same weight
and drift with their returns. SPY serves only as a broad-market comparison.
The stock list comes from **HLAL** holdings dated **2025-08-31**.
The filing was public before entry. [SEC holdings filing](https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/0000894189-25-012333-index.htm)
HalalifyAI reports its own Shariah screening results separately.

## Holdings

| Ticker | Starting weight | Ending weight | Period return |
| --- | ---: | ---: | ---: |
| AAPL | 4.35% | 4.25% | +0.27% |
| MSFT | 4.35% | 3.91% | -7.84% |
| AMD | 4.35% | 3.56% | -15.96% |
| ADBE | 4.35% | 4.38% | +3.17% |
| CRM | 4.35% | 4.38% | +3.39% |
| CSCO | 4.35% | 4.48% | +5.65% |
| INTC | 4.35% | 3.90% | -8.12% |
| GOOGL | 4.35% | 4.72% | +11.27% |
| META | 4.35% | 4.20% | -0.88% |
| TSLA | 4.35% | 4.33% | +2.19% |
| NKE | 4.35% | 4.19% | -1.21% |
| JNJ | 4.35% | 4.67% | +10.16% |
| MRK | 4.35% | 5.22% | +23.04% |
| TMO | 4.35% | 4.42% | +4.26% |
| ABT | 4.35% | 4.26% | +0.49% |
| DHR | 4.35% | 4.52% | +6.60% |
| UPS | 4.35% | 4.50% | +6.15% |
| XOM | 4.35% | 4.49% | +5.84% |
| CVX | 4.35% | 4.26% | +0.39% |
| COP | 4.35% | 4.55% | +7.19% |
| SLB | 4.35% | 4.52% | +6.52% |
| PG | 4.35% | 4.06% | -4.19% |
| LIN | 4.35% | 4.22% | -0.46% |

## Return and risk predictions

Phase 9 predictions as of **2025-10-29** cover the next 20 trading sessions.
The demo shows the most likely class for each forecast. Allocation follows the equal-weight rule.
These forecasts are for research. The return class describes expected performance relative to peers.

| Ticker | Return prediction | Risk prediction |
| --- | --- | --- |
| AAPL | Higher | Medium |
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
| TMO | Higher | Medium |
| ABT | Middle | Low |
| DHR | Middle | High |
| UPS | Middle | Medium |
| XOM | Middle | Low |
| CVX | Middle | Low |
| COP | Middle | Medium |
| SLB | Middle | Medium |
| PG | Middle | Low |
| LIN | Middle | Medium |

See [results.json](results.json) for daily closing values, class probabilities and input hashes.
