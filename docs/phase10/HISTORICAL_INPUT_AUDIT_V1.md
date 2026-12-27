# Phase 10 historical input audit v1

Audit recorded on 2026-12-25 against [evaluation protocol v1](EVALUATION_PROTOCOL_V1.md) and [screening policy v1](SHARIAH_SCREENING_POLICY_V1.md). This is a read-only inventory of local evidence. No portfolios were simulated.

## Decision

- **Unrestricted comparison:** All planned dates have numeric market, saved Phase 9 prediction and dated SIC sector coverage. The execution review below verifies the principal price-basis differences and Solstice prices. Performance calculation still requires a wider historical security-identity check and implementation of the event accounting, including the treatment of unverified fractional proceeds.
- **Shariah-compliant comparison:** Unavailable on all 17 dates. The two local approved-provider files are dated November and December 2026. No approved release available by a 2024–2025 rebalance cutoff was identified in the local inputs. The historical status is Unknown for each stock under the available evidence. An alternative historical method requires separate approval.

## Rebalance coverage

Dates are the final sessions of each month and the next observed sessions in the selected SPY series. Each decision has 50 candidate close rows, 50 positive next-session open rows and 50 distinct Phase 9 rows with finite return rank scores and valid saved risk labels. SPY serves as the session reference and is excluded from the candidate roster. A price-only check found usable positive adjusted closes across the full roster for each 252-session lookback and its preceding observation, so the 240 shared-return requirement passes on coverage alone. This check does not certify the adjusted-return basis or a covariance estimate.

The SEC columns count issuers with any older 10-Q or 10-K in the local submissions `recent` arrays carrying an acceptance timestamp, and issuers with any positive Company Facts DEI shares-outstanding observation from a 10-Q or 10-K filed before the decision date. Both checks exclude same-day filings. They measure evidence presence and do not certify filing completeness, availability at the exact cutoff, freshness, or a usable market capitalization.

| Decision close | Next open | Candidate prices and saved ranks | SEC timestamp presence | Shares fact presence |
| --- | --- | ---: | ---: | ---: |
| 2024-07-31 | 2024-08-01 | 50/50 | 45/50 | 48/50 |
| 2024-08-30 | 2024-09-03 | 50/50 | 46/50 | 48/50 |
| 2024-09-30 | 2024-10-01 | 50/50 | 46/50 | 48/50 |
| 2024-10-31 | 2024-11-01 | 50/50 | 46/50 | 48/50 |
| 2024-11-29 | 2024-12-02 | 50/50 | 46/50 | 48/50 |
| 2024-12-31 | 2025-01-02 | 50/50 | 46/50 | 48/50 |
| 2025-01-31 | 2025-02-03 | 50/50 | 46/50 | 48/50 |
| 2025-02-28 | 2025-03-03 | 50/50 | 46/50 | 48/50 |
| 2025-03-31 | 2025-04-01 | 50/50 | 46/50 | 48/50 |
| 2025-04-30 | 2025-05-01 | 50/50 | 46/50 | 48/50 |
| 2025-05-30 | 2025-06-02 | 50/50 | 46/50 | 48/50 |
| 2025-06-30 | 2025-07-01 | 50/50 | 46/50 | 48/50 |
| 2025-07-31 | 2025-08-01 | 50/50 | 46/50 | 48/50 |
| 2025-08-29 | 2025-09-02 | 50/50 | 46/50 | 48/50 |
| 2025-09-30 | 2025-10-01 | 50/50 | 46/50 | 48/50 |
| 2025-10-31 | 2025-11-03 | 50/50 | 46/50 | 48/50 |
| 2025-11-28 | 2025-12-01 | 50/50 | 50/50 | 48/50 |

## Evidence limits

| Input | Finding and implication |
| --- | --- |
| Prices and corporate actions | All 17,850 candidate rows across the 357 observed sessions from 2024-07-31 through 2025-12-31 have finite positive opens and closes. All 50 terminal closes are present. Every candidate row has `adjustment_verified=False`, `identity_history_verified=False`, and `core_ready=False`. Dividend, split, and bar-availability fields are blank. The raw SIP metadata records split-adjusted and all-adjusted bar pages. Those pages and their derived factors do not establish the execution-price and dividend/share-accounting basis required by the protocol. The cleaned file flags INTC on 2024-08-02 and ORCL on 2025-09-10 for large-return review. Resolve source basis, action events and any material discontinuities before calculating performance. |
| Security identities and delistings | The 50 candidate tickers have 50 distinct SEC CIKs, and Company Facts and submissions agree on CIK within each ticker pair. The fixed roster has complete observed bars. An issuer CIK and a complete ticker series do not establish historical share-class continuity or rule out corporate reorganizations and delistings. No dated security master or independent delisting verification was identified. The fixed current-selected roster retains survivorship and selection bias. |
| Sector assignments | No dated, versioned sector history suitable for the 50-stock cohort was identified among the inspected local inputs. Without this evidence, the stock and risk rules alone cannot enforce the approved sector caps. The protocol allows an approved documented historical alternative. |
| SEC and market capitalization | Local snapshots provide 50 Company Facts and 50 submissions files. The coverage counts above are preliminary. Matching fact accessions to timestamped filings, resolving amendments, reconciling share classes and split basis, and validating the applicable historical price are necessary before deriving market caps. This gap does not itself block an unrestricted portfolio under the frozen rules. SEC fundamentals alone supply no approved Halal Terminal verdict. |
| Saved predictions | The 17 monthly panels pass a roster, uniqueness, numeric rank-score and risk-class coverage check, exceeding the 45-stock replay minimum. Model/package identity and any additional comparator inputs still need the Step 10.5 contract checks. The saved predictions are reused-period development evidence. |

## Source fingerprints

Paths are relative to the repository root. The SEC collection fingerprints hash the concatenation of each sorted filename, one space, the file's lowercase SHA-256, and a line feed.

| Source | SHA-256 |
| --- | --- |
| `data/processed/cleaned_market_data/selected_market_data_2026-10-22T060940Z/prices_clean.csv` | `f5734f6b7e3d2e7e41a877834f1cb5210bcb6845e329543459e49eed84959d21` |
| `data/processed/cleaned_market_data/selected_market_data_2026-10-22T060940Z/spy_clean.csv` | `f345122c2bba567d8b8cbf7b3c3d331fc6256603c408bab0e2cc26aa5cdb0382` |
| `data/raw/alpaca/alpaca_sip_20261009T110617242394Z/metadata.json` | `0e1dc7724f75b0a6811fb0ecee2985c3d7c267a6f95ebf01ae98e7a16f7e76b3` |
| `reports/model_evaluation/phase9_reused_period_evaluation_v1/predictions.csv` | `4f657f9a0867c1e2e0e6e3620fc74b164e8bfeb3f47891ea98b5d87f9d06afea` |
| `data/raw/sec_snapshots/20261009T110657727507Z/*_companyfacts.json` | `755b6bd86c0b43340e52e3fd6f4c6666f92237dc6ee8392704368880b2e106c0` |
| `data/raw/sec_snapshots/20261009T110657727507Z/*_submissions.json` | `b885928469532957e535cf452fe3f5742ecc896a09e8915a1fb7c5293353f5c1` |
| `data/raw/sec_snapshots/20261009T110657727507Z/company_tickers.json` | `bb1521ff938ce1217343362f335aae521d9978b105229eabef69124ac24bbb1c` |
| `data/raw/screening/sp500-compliance-2026-11-01.csv` | `3e35cd0467b6cc036ab9184268d9185b5526ea1fb2e1044a71c84f54b4d0340f` |
| `data/raw/screening/sp500-compliance-2026-12-01.csv` | `c8dca7438380b2ce7d77f5d889825b51215ae35a173a18851db57c81f332ae00` |

## Evidence needed before the backtest

1. **Execution and corporate actions.** The retained request metadata declares split-adjusted OHLC and all-adjusted close. Collect raw SIP opens and closes over the execution and valuation window and dated corporate-action records for the candidate roster. Reconcile raw prices with the retained bars, match event dates and affected securities, and verify that execution and holdings accounting apply each split, dividend, and reorganization once. Record unresolved securities and dates under the protocol's unavailable-result rules. [Alpaca historical bars](https://docs.alpaca.markets/us/reference/stockbars), [Alpaca corporate actions](https://docs.alpaca.markets/us/reference/corporateactions-1).
2. **Security identity and sectors.** Verify ticker and share-class continuity using dated security identifiers and corporate-action or filing records. Obtain a usable historical GICS assignment or document an alternative for owner approval. Dated SEC filing SIC codes are one possible input to an alternative, which would also need a versioned SIC-to-sector grouping and coverage verification before use. [SEC EDGAR filing header fields](https://www.sec.gov/edgar/searchedgar/edgarzones.htm).
3. **Historical Shariah coverage.** Leave the compliant comparison unavailable unless a qualifying provider archive is obtained or the project owner approves a separately documented historical methodology. The approved unrestricted comparison can proceed once the common market and sector evidence is verified. [Halal Terminal dataset](https://github.com/goww7/sp500-shariah-compliance/blob/master/README.md).

### Student-run execution evidence collection

Run these commands from the repository root with the project's Python environment active and Alpaca credentials in the local `.env`.

1. `python -m pip install -r requirements-cleaning.txt` installs the data collection and market calendar dependencies into the active environment.
2. `python -m src.data_pipeline.collect_phase10_execution_evidence` reads the retained SIP request metadata and the cleaned price file. It requests raw daily SIP bars using the same symbol-mapping date and fetches corporate-action pages for the roster. Raw responses and hashes go to `data/raw/phase10_execution/<run_id>/`. Successful collection prints the price-row count, action-record count, and paths. Each run creates a separate directory.
3. Review `coverage.json`, `price_basis_comparison.csv`, and `corporate_actions_for_review.csv` in the printed directory under `reports/generated/phase10_execution/`. Full price coverage should show the same complete and expected row counts. The comparison shows where raw-to-split and split-to-all-adjusted factors change. Match those changes to documented action dates and terms, including any cash dividend and share conversion. The action ledger includes events returned by process date and retains the actual ex, effective, and payment dates when supplied. Use the original pages to resolve conflicting records, events without a recognized symbol, and terms requiring independent confirmation. Full price coverage alone leaves `backtest_ready` false.

The raw evidence and generated review files are covered by the existing Git ignore rules. The owner subsequently selected SEC SIC data. The [SEC SIC sector policy](SEC_SIC_SECTOR_POLICY_V1.md) records the grouping and how to build the dated panel. The completed panel closes the historical sector evidence gap. Execution-price and event accounting and the wider security-identity review remain open.

### Verified sector panel

Run `20261227T001534871882Z` classified all 850 ticker-decision pairs, with 50 stocks on each of 17 rebalance dates. XOM has predecessor CIK `34088` and SIC `2911` at every cutoff. The largest grouping, Manufacturing, contains 26 stocks at each cutoff. The panel SHA-256 matches its manifest (`3fa0023bdfb20f969a174f493e744e9972a91d926021efe7bb6c1eb90b05eb82`).

### First execution evidence run

Run `20261226T233112767791Z` returned all 17,850 expected price rows and 560 action records across the wider retrieval window. Filtering the ledger by ex-date, effective date, or process date in that order puts 269 records inside the execution window. These include 256 cash dividend records, 11 merger records, one forward split and one spin-off. The merger rows match roster tickers on the acquirer side, so review the affected security before assigning any proceeds. The Netflix split record is 10-for-1 effective 2025-11-17, consistent with the observed change in its split-to-raw close ratio from about 0.1 to 1. The Honeywell spin-off row identifies Solstice on 2025-10-30. Its terms and the Honeywell price basis still need reconciliation. This is a preliminary review of the provider evidence.

### Execution and identity review

- **Execution basis.** Comparing the saved raw and retained split-adjusted opens and closes at a one-cent tolerance leaves two tickers with differences. NFLX changed from approximately 0.1 times the raw price to 1 times at the first post-split session on 2025-11-17. Use the contemporaneous raw prices and account for the tenfold share conversion once. HON's split-adjusted prices are exactly twice its raw prices throughout the test window, consistent with its 2026 one-for-two reverse split. That later share conversion is outside the backtest. [Netflix SEC filing](https://www.sec.gov/Archives/edgar/data/1065280/000106528025000450/nflx-20251114.htm) and [Honeywell SEC filing](https://www.sec.gov/Archives/edgar/data/773840/000077384026000127/hon-20260630.htm).
- **Cash dividends.** All 256 in-window records have a positive rate, a CUSIP, a matching ex-date price row and a payment date on or after the ex-date. They represent 255 ticker/ex-date pairs. COP has two separate payments for the same ex-date. As a diagnostic, compare the observed change in adjusted-close divided by split-adjusted-close to the reciprocal of one minus the sum of ex-date payments divided by the prior raw close. All consecutive candidate observations match within an absolute factor tolerance of 0.0005 except the HON spin-off. The first window date lacks a preceding price within this extract, so the MS dividend ex-date on that day has no factor comparison. Daily accounting should use raw prices and a separate entitlement/payment ledger to count dividends once. The factor comparison is a consistency check and does not certify all source records independently.
- **Solstice spin-off.** The issuer filings and saved action agree on the 2025-10-30 distribution and one SOLS share per four eligible HON shares. The SEC filing describes cash in lieu for fractional allotments. The change in the HON adjustment factor on that date confirms a price-series adjustment. It does not establish the market value of received SOLS or the actual cash in lieu. SOLS began regular-way trading on 2025-10-30. Collect its raw bars and action records before valuing holdings affected by the distribution. If a material term or valuation cannot be verified, follow the protocol's unavailable-result rule. [Honeywell distribution filing](https://www.sec.gov/Archives/edgar/data/773840/000077384025000109/hon-20251030.htm) and [Solstice annual filing](https://www.sec.gov/Archives/edgar/data/2064953/000206495326000008/sols-20251231.htm).
- **Historical security identifiers.** The 45 tickers with cash dividends have one consistent reported dividend CUSIP each over this window. ADBE, AMD, AMZN, NFLX and TSLA have no in-window dividend CUSIP evidence. NFLX has a CUSIP on the split row. The 11 merger rows match roster names as acquirers, so those rows do not supply merger proceeds to the portfolio's existing shares. The XOM predecessor mapping was verified separately for the SIC panel. These checks give event-level evidence and leave roster-wide historical security and share-class continuity unverified.

From the repository root, run `python -m src.data_pipeline.collect_phase10_execution_evidence --solstice` using the same Alpaca credentials. It fetches only SOLS raw SIP bars and actions and saves them with a checksummed manifest under `data/raw/phase10_execution/solstice_<run_id>/`. Expect **43/43 sessions** with valid opens and closes. The output supplies valuation evidence for the spin-off without changing the portfolio candidate universe. The next accounting review must match distribution entitlement, proceeds and share-class identifiers to that evidence.

### Verified Solstice prices and entitlement

Run `solstice_20261227T002442443994Z` contains 43 distinct sessions with finite, positive raw opens and closes. Both source-page hashes match the manifest. The first session, 2025-10-30, opened at \$48.60 and closed at \$48.74. The final close on 2025-12-31 was \$48.58. The raw bars page SHA-256 is `50d616811376220bacd83404ad5fbf8b38d991d374eaa31908a14b3e8c20431f` and the actions page SHA-256 is `68cb8fc09e3f4836320be49e15bd55a5d68f39be59415829b76229ce9fb2d12e`.

The HON and SOLS action downloads agree on the distribution with parent CUSIP `438516106`, child CUSIP `83443Q103` and a 0.25 share ratio. All four SOLS cash-dividend records in the new download have 2026 ex-dates. Nasdaq and Honeywell document that regular-way HON traded with the right to the distribution through October 29. Use the October 29 close position to determine entitlement for ordinary HON trades under this protocol, including the effect of due bills. The October 17 record date alone would miss transfers of that right. [Nasdaq corporate-action notice](https://classic.nasdaqtrader.com/TraderNews.aspx?id=ECA2025-559) and [Honeywell filing exhibit](https://www.sec.gov/Archives/edgar/data/773840/000077384025000090/exhibit991-pressrelease101.htm).

The share prices value whole SOLS shares. Honeywell confirms that its paying agent sold aggregated fractional shares and distributed the proceeds. The actual proceeds per fractional share were not verified from the available sources. Apply the protocol's unavailable-result rule to affected results if the missing settlement is material. [Honeywell Form 8937](https://investor.honeywell.com/static-files/ced2cc65-3541-48ff-83b4-601e937a1245).
