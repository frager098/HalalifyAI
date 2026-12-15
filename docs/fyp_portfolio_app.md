# FYP portfolio in the Halalify app

Sign in and open **Portfolio** from the navigation. The page shows the August 2024 to December 2025 study, with the HLAL equal-weight portfolio and SPY on the same chart. Use the rebalance selector to inspect the holdings, equal starting weights, dated financial exclusions, and separate return and risk prediction tables. The screening summary links to the original 50-stock report. [Portfolio methodology](fyp_portfolio.md)

## Start the three services

Use the `shariascreening` branches in [HalalifyAI](https://github.com/frager098/HalalifyAI/tree/shariascreening), [HalalifyAPI](https://github.com/SheikhUzairRaza/HalalifyAPI/tree/shariascreening), and [the frontend](https://github.com/abdulwasi450/halalify-frontend/tree/shariascreening). Keep the existing HalalifyAPI database and authentication settings.

1. In HalalifyAI, start FastAPI from the repository root after installing `requirements.txt`.

   ```bash
   python -m uvicorn src.api.main:app --port 8000
   ```

2. In HalalifyAPI, set `HALALIFY_AI_BASE_URL=http://127.0.0.1:8000` in `.env` and use `npm run dev` with your existing application settings.
3. In the frontend, use the existing Firebase settings, point `VITE_API_BASE_URL` at `http://localhost:5000/api/v1`, and run `npm run dev`.

## App data

The Node API serves the summary at `/api/v1/portfolio` and a selected month at `/api/v1/portfolio/rebalances/YYYY-MM-DD`. The AI service reads the published monthly results, saved forecasts, and original screening summary from the repository. The dashboard uses the saved historical data, so displaying it requires neither a model run nor a paid data connection.

The backtest summary includes daily closing values for both series. A rebalance response contains the holdings, dated exclusions, and two distinct prediction arrays with class probabilities. The historical forecasts use the signal date shown on the page. [Backtest results](../reports/portfolio_hlal_monthly/results.md) · [Original screening report](../reports/screening/ftse_yasaar_2025_v13/results.md)
