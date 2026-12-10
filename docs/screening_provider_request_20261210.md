# Historical screening data provider check

The closest match for a **dated data export** is **IdealRatings**. It advertises historical compliance archives and business-activity data for institutional clients. Its public sample reports use AAOIFI, so the project needs source-backed financial amounts and activity descriptions that it can review under its own registered FTSE Yasaar rules. Public material does not establish coverage of all 28 tickers for the requested periods or whether the underlying interest amounts will be provided. [Product and archives](https://www.idealratings.com/islamic-finance-solutions/) · [Public sample](https://www.idealratings.com/wp-content/uploads/2020/02/Compliance-Report.pdf) · [Contact](https://www.idealratings.com/contact-us/)

| Provider | What was verified | What is still needed |
| --- | --- | --- |
| **IdealRatings** | Offers historical compliance archives and custom investment data. Its public material describes business activity metrics. | An issuer-level historical sample, the underlying income and activity figures, and permission to use them in the FYP. |
| **Akinda** | Its full-report endpoint advertises extracted dollar figures, and it describes an independent FTSE implementation. Public calls for MSFT, V and PEP each returned HTTP 401 and required an API key. | Confirmation of a December 2025 historical export with both amounts and sources. The API documentation describes current full reports and a feed of verdict changes. |
| **FTSE Russell/Yasaar** | Official source for the FTSE Yasaar rules and historical index data products. | Confirmation that a subscription can provide company-level underlying amounts. Historical constituents alone provide membership and weights. |

[Akinda full-report documentation](https://b2b.akinda.io/blog/shariah-screening-api-endpoints-quickstart) · [Akinda FTSE approach](https://b2b.akinda.io/shariah-screening-methodology/ftse) · [LSEG historical data](https://www.lseg.com/en/ftse-russell/index-resources/indices-subscribe-data)

## Request for a sample and the 28-stock export

We are building HalalifyAI, a university final-year project. Can you provide an academic sample and confirm coverage for the annual issuer periods below, using financial information and source documents available by **31 December 2025**? Please start with Microsoft, Visa and PepsiCo, then confirm which of the other names you support.

For each supported security, please provide:

1. Consolidated gross interest earned in USD, shown separately from dividends, interest expense and net interest. Please identify any estimate or partial amount.
2. Annual revenue by business activity, including the amounts categorized as non-permitted, the category definitions, and the annual total revenue used. Please provide enough detail to reconcile the breakdown to consolidated revenue.
3. Other non-permitted income in USD, with any interest already included identified separately so it is counted once.
4. The reporting period, the earliest public source date, the official source document and page or line, the availability date of the provider’s snapshot, and the methodology and version.
5. Coverage and delivery terms, including whether the data may be used in a university report, a demonstration app and a GitHub repository. Please mark unavailable values explicitly.

| Ticker | Fiscal period start | Fiscal period end | Original SEC filing | Standalone interest amount still needed |
| --- | --- | --- | --- | --- |
| MSFT | 2024-07-01 | 2025-06-30 | [0000950170-25-100235](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) | Yes |
| AMD | 2023-12-31 | 2024-12-28 | [0000002488-25-000012](https://www.sec.gov/Archives/edgar/data/2488/000000248825000012/amd-20241228.htm) | Confirm completeness |
| ADBE | 2023-12-02 | 2024-11-29 | [0000796343-25-000004](https://www.sec.gov/Archives/edgar/data/796343/000079634325000004/adbe-20241129.htm) | Confirm completeness |
| CRM | 2024-02-01 | 2025-01-31 | [0001108524-25-000006](https://www.sec.gov/Archives/edgar/data/1108524/000110852425000006/crm-20250131.htm) | Confirm completeness |
| CSCO | 2024-07-28 | 2025-07-26 | [0000858877-25-000111](https://www.sec.gov/Archives/edgar/data/858877/000085887725000111/csco-20250726.htm) | Confirm completeness |
| INTC | 2023-12-31 | 2024-12-28 | [0000050863-25-000009](https://www.sec.gov/Archives/edgar/data/50863/000005086325000009/intc-20241228.htm) | Confirm completeness |
| GOOGL | 2024-01-01 | 2024-12-31 | [0001652044-25-000014](https://www.sec.gov/Archives/edgar/data/1652044/000165204425000014/goog-20241231.htm) | Confirm completeness |
| META | 2024-01-01 | 2024-12-31 | [0001326801-25-000017](https://www.sec.gov/Archives/edgar/data/1326801/000132680125000017/meta-20241231.htm) | Confirm completeness |
| NFLX | 2024-01-01 | 2024-12-31 | [0001065280-25-000044](https://www.sec.gov/Archives/edgar/data/1065280/000106528025000044/nflx-20241231.htm) | Confirm completeness |
| AMZN | 2024-01-01 | 2024-12-31 | [0001018724-25-000004](https://www.sec.gov/Archives/edgar/data/1018724/000101872425000004/amzn-20241231.htm) | Confirm completeness |
| TSLA | 2024-01-01 | 2024-12-31 | [0001628280-25-003063](https://www.sec.gov/Archives/edgar/data/1318605/000162828025003063/tsla-20241231.htm) | Confirm completeness |
| NKE | 2024-06-01 | 2025-05-31 | [0000320187-25-000047](https://www.sec.gov/Archives/edgar/data/320187/000032018725000047/nke-20250531.htm) | Confirm completeness |
| COST | 2024-09-02 | 2025-08-31 | [0000909832-25-000101](https://www.sec.gov/Archives/edgar/data/909832/000090983225000101/cost-20250831.htm) | Confirm completeness |
| WMT | 2024-02-01 | 2025-01-31 | [0000104169-25-000021](https://www.sec.gov/Archives/edgar/data/104169/000010416925000021/wmt-20250131.htm) | Confirm completeness |
| JNJ | 2024-01-01 | 2024-12-29 | [0000200406-25-000038](https://www.sec.gov/Archives/edgar/data/200406/000020040625000038/jnj-20241229.htm) | Confirm completeness |
| ABBV | 2024-01-01 | 2024-12-31 | [0001551152-25-000020](https://www.sec.gov/Archives/edgar/data/1551152/000155115225000020/abbv-20241231.htm) | Confirm completeness |
| MRK | 2024-01-01 | 2024-12-31 | [0001628280-25-007732](https://www.sec.gov/Archives/edgar/data/310158/000162828025007732/mrk-20241231.htm) | Confirm completeness |
| ABT | 2024-01-01 | 2024-12-31 | [0001628280-25-007110](https://www.sec.gov/Archives/edgar/data/1800/000162828025007110/abt-20241231.htm) | Confirm completeness |
| DHR | 2024-01-01 | 2024-12-31 | [0000313616-25-000043](https://www.sec.gov/Archives/edgar/data/313616/000031361625000043/dhr-20241231.htm) | Confirm completeness |
| XOM | 2024-01-01 | 2024-12-31 | [0000034088-25-000010](https://www.sec.gov/Archives/edgar/data/34088/000003408825000010/xom-20241231.htm) | Confirm completeness |
| CVX | 2024-01-01 | 2024-12-31 | [0000093410-25-000009](https://www.sec.gov/Archives/edgar/data/93410/000009341025000009/cvx-20241231.htm) | Confirm completeness |
| COP | 2024-01-01 | 2024-12-31 | [0001163165-25-000012](https://www.sec.gov/Archives/edgar/data/1163165/000116316525000012/cop-20241231.htm) | Confirm completeness |
| SLB | 2024-01-01 | 2024-12-31 | [0000950170-25-007638](https://www.sec.gov/Archives/edgar/data/87347/000095017025007638/slb-20241231.htm) | Confirm completeness |
| V | 2024-10-01 | 2025-09-30 | [0001403161-25-000089](https://www.sec.gov/Archives/edgar/data/1403161/000140316125000089/v-20250930.htm) | Yes |
| PG | 2024-07-01 | 2025-06-30 | [0000080424-25-000076](https://www.sec.gov/Archives/edgar/data/80424/000008042425000076/pg-20250630.htm) | Confirm completeness |
| KO | 2024-01-01 | 2024-12-31 | [0000021344-25-000011](https://www.sec.gov/Archives/edgar/data/21344/000002134425000011/ko-20241231.htm) | Confirm completeness |
| PEP | 2023-12-31 | 2024-12-28 | [0000077476-25-000007](https://www.sec.gov/Archives/edgar/data/77476/000007747625000007/pep-20241228.htm) | Yes |
| LIN | 2024-01-01 | 2024-12-31 | [0001628280-25-007990](https://www.sec.gov/Archives/edgar/data/1707925/000162828025007990/lin-20241231.htm) | Confirm completeness |

## Rerun

No provider delivered comparable historical line items during this check. The all-50 rerun used the previously verified evidence as of 31 December 2025. It produced **22 initial-filter failures, 28 requiring review, and zero fully evidenced passes**. The prepared request above can be used to obtain a sample. Provider verdicts, fund holdings and current figures do not fill the missing historical dollar fields. [All 50 results](../reports/screening/ftse_yasaar_2025_provider_check/results.csv) · [Verification](../reports/screening/ftse_yasaar_2025_provider_check/result_checks.json)
