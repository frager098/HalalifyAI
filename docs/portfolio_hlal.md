# Equal-weight portfolio using dated HLAL holdings

The portfolio uses the 23 stocks from HalalifyAI’s 50-stock research universe that Wahed’s HLAL fund reported holding on **31 August 2025**. The SEC published the filing on **29 October 2025**. HLAL tracks the FTSE Shariah USA Index, which uses Yasaar screening. [SEC holdings filing](https://www.sec.gov/Archives/edgar/data/1683471/000089418925012333/0000894189-25-012333-index.htm) · [Wahed fund methodology](https://www.wahed.com/hlal)

The portfolio puts the same starting amount into each stock at the 30 October close and holds through 31 December 2025. The report compares the result with SPY over the same dates. The 20-trading-day Phase 9 return and risk forecasts use the saved 29 October close predictions. The app can read the return and risk classes and probabilities in `stock_predictions` in the JSON report. The `holdings` array contains the weights and realized returns.

The December research screen shows 20 of these holdings as needing review and three as failing an initial filter (AAPL, TMO, and UPS). The portfolio uses the earlier public HLAL filing for membership, so the December comparison does not influence an October allocation. The fund list describes the stocks it held at the reported date. [Original 50-stock screening results](../reports/screening/ftse_yasaar_2025_v13/results.md)

## Reproduce the report

Install the portfolio dependencies with `python -m pip install -r requirements-cleaning.txt`. Place the team’s audited price CSV at `data/interim/prices/price_repair_20261020/audited_prices.csv` or supply its location with `--prices PATH`.

```bash
python -m src.portfolio_demo --out reports/generated/hlal_portfolio
```

The command reads the verified holdings snapshot, the saved entry forecasts, and the audited prices. It writes `results.md` and `results.json` and prints that it saved 23 holdings and 43 closing valuations. Use a fresh output directory for each run. To reproduce the earlier SPUS comparison, pass `--fund spus`.

- [Portfolio report with a separate forecast table](../reports/portfolio_demo_hlal/results.md)
- [Portfolio weights, forecasts, and daily values as JSON](../reports/portfolio_demo_hlal/results.json)
