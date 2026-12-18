# Akinda AAOIFI screening in Halalify

The Screening page shows a separate Akinda verdict and screening date for each ticker in the 50-stock universe. The independent FTSE Yasaar result refers to the company evidence as of 31 December 2025. The Akinda result refers to the provider’s own AAOIFI screen.

## Collect the 50 verdicts

Use a permitted Akinda Basic account for the noncommercial FYP. In HalalifyAI, put the key in your local `.env` as `AKINDA_API_KEY`. Run this command from the HalalifyAI repository in the same environment as its API.

```bash
python -m src.screening.akinda
```

Run once per day to collect and then refresh the data. Akinda Basic uses one request per ticker and allows 10 calls per day. The initial collection needs 50 successful lookups, so the earliest it can finish is the fifth quota day. Halalify conservatively limits shared local syncs to 10 attempts in a rolling 24-hour window. Other uses of the same key and provider errors can extend the run. Later runs select the stocks that have gone longest without a lookup. [Akinda pricing](https://b2b.akinda.io/pricing) · [API documentation](https://b2b.akinda.io/developer/docs#endpoint-compliance)

The app reads saved results when a signed-in user opens a ticker. Page views use zero Akinda requests. Until a ticker has a result, its card says **Pending first lookup**. Provider responses such as **Doubtful**, **Unrated**, and **Incomplete data** retain those meanings in the app.

**Screening date** comes from Akinda’s `last_scanned`. Akinda says its market data refreshes daily and the screening date only moves when it reruns the audit. A missing audit date displays **Not provided**. [API field definitions](https://b2b.akinda.io/developer/docs#endpoint-compliance)

The local server cache is `data/interim/akinda/screening.sqlite3`. Keep the cache and key private and use one shared cache for the server and sync job. Akinda’s personal terms cover noncommercial apps and research and restrict redistributing raw provider data. Delete cached provider data when the licence ends as required by the provider. [Akinda terms](https://b2b.akinda.io/terms-and-conditions#7-licence-to-use-the-data)

Start the three services using the app setup guide. Sign in, open **Screening**, and select a ticker. The dated FTSE research checks and the Akinda card draw from their respective sources. [App setup](fyp_portfolio_app.md)
