# V12 debt evidence for four stocks under review

The screen uses the same 31 December 2025 information cutoff and the same FTSE Yasaar v4.6 research rules as V11. Four quarterly filings let us resolve the debt check for stocks that still need an income and business review.

| Company | Report period end | Specifically reviewed non-debt amounts |
| --- | --- | --- |
| Adobe (ADBE) | 2025-08-29 | $6.385 billion of current deferred revenue on the balance sheet and $1.074 billion of accrued compensation from the separate accrued-expenses note. [SEC filing](https://www.sec.gov/Archives/edgar/data/796343/000079634325000107/adbe-20250829.htm) |
| Cisco (CSCO) | 2025-10-25 | Current and noncurrent deferred revenue of $15.801 billion and $12.168 billion, current and noncurrent income taxes payable of $2.471 billion and $2.172 billion, and $3.064 billion of accrued compensation. These are distinct balance sheet lines. [SEC filing](https://www.sec.gov/Archives/edgar/data/858877/000085887725000171/csco-20251025.htm) |
| Meta (META) | 2025-09-30 | $20.113 billion of noncurrent operating lease liabilities, separately presented on the balance sheet. [SEC filing](https://www.sec.gov/Archives/edgar/data/1326801/000162828025047240/meta-20250930.htm) |
| Tesla (TSLA) | 2025-09-30 | $3.756 billion of current and $3.746 billion of noncurrent deferred revenue, plus $5.165 billion of noncurrent operating lease liabilities included in a separate liability line. [SEC filing](https://www.sec.gov/Archives/edgar/data/1318605/000162828025045968/tsla-20250930.htm) |

The method starts at the highest possible total liabilities given the filing’s stated precision, subtracts only the low end of each distinct reviewed non-debt amount, and divides by the low end of reported assets. The result is a maximum debt-to-assets ratio for the recognized carrying amounts. These four bounds fall below the registered rule limit. The export keeps observed borrowing amounts and maximum possible amounts in separate fields.

## Income evidence still needed

Microsoft presents a $2.647 billion line combining interest and dividends. Visa presents $791 million on a similarly combined line. PepsiCo reports $1.606 billion of interest expense in its return-on-invested-capital table and $919 million of net interest expense and other in its income statement. The $687 million difference includes the other component because those lines have different scopes. It cannot establish gross interest earned. The export keeps these companies’ standalone interest amounts blank. [Microsoft annual filing](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) · [Visa annual filing](https://www.sec.gov/Archives/edgar/data/1403161/000140316125000089/v-20250930.htm) · [PepsiCo historical recast](https://www.sec.gov/Archives/edgar/data/77476/000007747625000042/pep-20250717_d2.htm)

The revenue breakdown and complete non-permitted income checks remain open for the 28 stocks under review. The [clean JSON](../reports/screening/ftse_yasaar_2025_v12/screening_inputs.json) contains all 50 stocks, with source links and dates. Open checks are visible in the [data gaps CSV](../reports/screening/ftse_yasaar_2025_v12/data_gaps.csv) and the [result table](../reports/screening/ftse_yasaar_2025_v12/results.csv).
