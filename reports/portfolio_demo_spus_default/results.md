# SPUS portfolio demo

At the close on **2025-10-30**, the demo split **$10,000**
equally across **29 stocks** and held them through **2025-12-31**.
The comparison put the same amount into **SPY**, an S&P 500 fund.

| | Demo portfolio | SPY comparison |
| --- | ---: | ---: |
| Ending value | $10,173.54 | $10,060.37 |
| Period return | +1.74% | +0.60% |
| Largest drop from a previous close peak | 3.05% | 4.51% |

The simulation uses adjusted closes and assumes fractional allocations. Trading costs,
taxes and purification are outside its scope. All holdings start at the same weight
and drift with their returns. This is a single historical window using the
29-stock SPUS demo list and an equal-weight rule.
SPY serves only as a broad-market comparison.

## Holdings

| Ticker | Starting weight | Ending weight | Period return |
| --- | ---: | ---: | ---: |
| AAPL | 3.45% | 3.40% | +0.27% |
| MSFT | 3.45% | 3.12% | -7.84% |
| NVDA | 3.45% | 3.12% | -8.08% |
| AMD | 3.45% | 2.85% | -15.96% |
| AVGO | 3.45% | 3.12% | -7.89% |
| ORCL | 3.45% | 2.57% | -24.13% |
| ADBE | 3.45% | 3.50% | +3.17% |
| CRM | 3.45% | 3.50% | +3.39% |
| CSCO | 3.45% | 3.58% | +5.65% |
| GOOGL | 3.45% | 3.77% | +11.27% |
| TSLA | 3.45% | 3.46% | +2.19% |
| HD | 3.45% | 3.09% | -8.75% |
| LOW | 3.45% | 3.41% | +0.56% |
| NKE | 3.45% | 3.35% | -1.21% |
| JNJ | 3.45% | 3.73% | +10.16% |
| LLY | 3.45% | 4.32% | +27.44% |
| ABBV | 3.45% | 3.39% | +0.13% |
| MRK | 3.45% | 4.17% | +23.04% |
| TMO | 3.45% | 3.53% | +4.26% |
| ABT | 3.45% | 3.41% | +0.49% |
| DHR | 3.45% | 3.61% | +6.60% |
| UPS | 3.45% | 3.60% | +6.15% |
| UNP | 3.45% | 3.60% | +6.33% |
| XOM | 3.45% | 3.59% | +5.84% |
| COP | 3.45% | 3.63% | +7.19% |
| SLB | 3.45% | 3.61% | +6.52% |
| PG | 3.45% | 3.25% | -4.19% |
| PEP | 3.45% | 3.33% | -1.78% |
| LIN | 3.45% | 3.37% | -0.46% |

## Return and risk predictions

Phase 9 predictions as of **2025-10-29** cover the next 20 trading sessions.
The demo shows the most likely class for each forecast. Allocation follows the equal-weight rule.
These forecasts are for research. The return class describes expected performance relative to peers.

| Ticker | Return prediction | Risk prediction |
| --- | --- | --- |
| AAPL | Higher | Medium |
| MSFT | Middle | Low |
| NVDA | Higher | High |
| AMD | Higher | High |
| AVGO | Higher | High |
| ORCL | Higher | High |
| ADBE | Lower | Medium |
| CRM | Middle | Medium |
| CSCO | Middle | Low |
| GOOGL | Higher | Medium |
| TSLA | Higher | High |
| HD | Middle | Medium |
| LOW | Higher | Medium |
| NKE | Higher | High |
| JNJ | Middle | Low |
| LLY | Lower | High |
| ABBV | Higher | Medium |
| MRK | Middle | Medium |
| TMO | Higher | Medium |
| ABT | Middle | Low |
| DHR | Middle | High |
| UPS | Middle | Medium |
| UNP | Middle | Low |
| XOM | Middle | Low |
| COP | Middle | Medium |
| SLB | Middle | Medium |
| PG | Middle | Low |
| PEP | Middle | Medium |
| LIN | Middle | Medium |

See [results.json](results.json) for daily closing values, class probabilities and input hashes.
