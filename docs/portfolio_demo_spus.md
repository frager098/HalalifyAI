# SPUS stock list for the portfolio demo

Use the `company_tickers` array in the [demo stock list](../configs/portfolio_demo_spus_20250831.json) as the allowed set for a historical portfolio demo. It contains **29 of HalalifyAIâ€™s 50 stocks**. The fund held these stocks on **31 August 2025** and the SEC accepted its public filing on **29 October 2025 at 10:52 a.m. Eastern time**, before the projectâ€™s **31 December 2025** cutoff. SPUS also filed a 30 November holdings report, published on 28 January 2026. [August SEC filing](https://www.sec.gov/Archives/edgar/data/1742912/000200032425004070/0002000324-25-004070-index.htm) Â· [November SEC filing](https://www.sec.gov/Archives/edgar/data/1742912/000200032426000257/0002000324-26-000257-index.htm)

## Standard used in industry

For this demo, the industry-backed basis is **AAOIFI-guided fund holdings**. AAOIFI publishes Shariah Standard 21 for shares and bonds. SP Funds describes SPUS as following AAOIFI guidelines and tracking the **S&P 500 Shariah Industry Exclusions Index**. Hejaz Asset Management also uses AAOIFI guidance in its investment screening. S&Pâ€™s index applies its own screening methodology and additional industry exclusions. The demo takes the stock names from actual reported SPUS positions. [AAOIFI Standard 21](https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds) Â· [SPUS 2025 fact sheet](https://www.sp-funds.com/wp-content/uploads/SPUS-Factsheet-2025-Q1.pdf) Â· [S&P index methodology](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-shariah-indices.pdf) Â· [Hejaz screening methodology](https://www.hejazfs.com.au/sharia-screening-methodology/)

## Comparison with all 50 stocks

| In the 31 August 2025 SPUS holdings | Count | Tickers |
| --- | ---: | --- |
| Present | 29 | AAPL, MSFT, NVDA, AMD, AVGO, ORCL, ADBE, CRM, CSCO, GOOGL, TSLA, HD, LOW, NKE, JNJ, LLY, ABBV, MRK, TMO, ABT, DHR, UPS, UNP, XOM, COP, SLB, PG, PEP, LIN |
| Absent | 21 | INTC, META, NFLX, AMZN, SBUX, MCD, COST, WMT, CAT, DE, HON, GE, CVX, JPM, BAC, GS, MS, V, MA, KO, NEE |

The comparison matched exact ticker symbols in the [SEC Form N-PORT XML](https://www.sec.gov/Archives/edgar/data/1742912/000200032425004070/primary_doc.xml). All 29 were long equity positions and their share counts and reported values agreed with the [schedule of investments](https://www.sec.gov/Archives/edgar/data/1742912/000200032425004070/spus_soi-083125.htm) to the exhibitâ€™s dollar precision. The XML had 212 unique ticker-bearing positions and one tickerless Abiomed contingent value right. The comparison uses Alphabet Class A (`GOOGL`) and treats GE Vernova (`GEV`) and GE HealthCare (`GEHC`) as separate securities from `GE`.

| Original FTSE Yasaar research result | In the SPUS demo | Outside the SPUS demo | Total |
| --- | ---: | ---: | ---: |
| Failed an initial filter | 10 | 12 | 22 |
| Needs review | 19 | 9 | 28 |
| Complete research pass | 0 | 0 | 0 |

The [original research screen](../reports/screening/ftse_yasaar_2025_v10/results.csv) continues to use its own FTSE Yasaar rules. Presence or absence in this SPUS snapshot describes what the fund reported holding. The demo list supplies a historical stock universe. A multi-date backtest needs a separate snapshot available at each rebalance date.

## Run the demo

From the repository root, install the existing portfolio demo dependencies with
`python -m pip install -r requirements-cleaning.txt`. Place the team's audited
price file at `data/interim/prices/price_repair_20261020/audited_prices.csv`
or pass its location with `--prices PATH`.

```bash
python -m src.portfolio_demo --fund spus --out reports/generated/spus_demo
```

The command reads the 29-stock list and verifies prices for every session and
every stock, including SPY as a benchmark. It starts at the first market close
after the filing day and uses the 31 December 2025 cutoff. The demo splits
$10,000 evenly and holds the stocks through the window. The command prints the
number of holdings and closing valuations when it succeeds. Open `results.md`
for the summary and individual holdings, or `results.json` for daily values.
Use a new output directory for each rerun.

The [default demo report](../reports/portfolio_demo_spus_default/results.md) gives all 29 stocks
equal starting weights and shows their Phase 9 return and risk classes in a separate table.
The [JSON report](../reports/portfolio_demo_spus_default/results.json) exposes the display data in
the `stock_predictions` array, with weights and realized outcomes in `holdings`.
The [original equal-weight run](../reports/portfolio_demo_spus/results.md) is retained for comparison.

The [prediction-weighted comparison](../reports/portfolio_demo_spus_phase9/results.md) uses the same dates and benchmarks.

The [longer monthly backtest](../reports/portfolio_spus_monthly/results.md) uses dated SPUS holdings and compares prediction weights, equal weights and SPY.
