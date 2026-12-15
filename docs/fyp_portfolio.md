# Final FYP portfolio setup

HalalifyAI uses a **monthly equal-weight portfolio based on dated Wahed HLAL holdings**. At each rebalance, the portfolio starts with the HLAL holdings that were already public and overlap the project’s 50 stocks. It leaves out stocks with a failure supported by SEC filings available at that date, then gives each remaining stock the same starting weight. SPY is the broad-market benchmark. [Backtest and dated filings](../reports/portfolio_hlal_monthly/results.md)

## Why we chose it

- **The holdings can be verified for free.** SEC filings tell us what HLAL held and when the information became public. The project’s own December 2025 screening of 50 stocks found **22 failures, 28 needing review, and 0 complete passes**. Missing company disclosures, especially the breakdown of prohibited business revenue, keep those reviews open. Stocks in the portfolio retain their own screening statuses. [Original screening report](../reports/screening/ftse_yasaar_2025_v13/results.md) · [Remaining data gaps](../reports/screening/ftse_yasaar_2025_v13/data_gaps.csv)
- **Equal weight is easy to explain and reproduce.** Every selected stock gets the same starting share at the monthly rebalance. From August 2024 through December 2025, the portfolio returned **18.25%**, compared with **27.88%** for SPY. We report both results on the same dates. [Backtest results](../reports/portfolio_hlal_monthly/results.md)
- **The forecasts answer a different question.** For each stock, the return model estimates its relative return class over the next 20 trading sessions. The risk model estimates its volatility class over the same period. The forecasts appear alongside each other in their own report. [Forecast tables](../reports/portfolio_hlal_monthly/forecasts.md) · [Saved classes and probabilities](../reports/portfolio_hlal_monthly/forecasts.json)

## Run it for the presentation

Install the portfolio dependencies and put the registered audited price CSV at its expected location. To use the same file from another folder, pass its path with `--prices PATH`.

```bash
python -m pip install -r requirements-cleaning.txt -r requirements-screening.txt
python -m src.portfolio_hlal_monthly
```

The command reads the dated holdings, the monthly SEC screening evidence, the audited prices, and the saved forecasts. It creates `reports/generated/fyp_portfolio/results.json` with the comparison and rebalances and `reports/generated/fyp_portfolio/forecasts.md` with the two forecast columns for all 17 rebalances. Pass `--out` with a new directory to run again. The last rebalance on 1 December 2025 holds 20 stocks at 5% each and uses forecasts as of the 28 November close.

Show the dates in the presentation. The portfolio and forecasts describe the historical study period. The model forecasts and the status of the independent Shariah screen have their own records.
