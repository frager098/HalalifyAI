# Finnhub historical Company News probe

## Why this exists

The Alpaca account returned recent news but no 2024 or 2025 news. Before
changing the sentiment-data source, this small check asks Finnhub for only
Apple's 2024 news. It writes no raw data and changes no model.

## Setup

Find the existing Finnhub key used by the backend team. In the local
HalalifyAI `.env` file, add this one private line if it is not already there:

```text
FINNHUB_API_KEY=your_existing_key
```

Do not put the key in `.env.example`, Git, a notebook, or chat.

## Run

```bash
.venv/Scripts/python.exe -m src.data_pipeline.probe_finnhub_company_news --ticker AAPL --from-date 2024-01-01 --to-date 2024-12-31
```

If `articles_returned` is greater than zero, the next step is a small,
timestamped three-stock collection pilot. If it is zero or Finnhub reports an
access error, we do not collect a dataset and reassess the source.
