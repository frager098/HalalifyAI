# FinBERT news-sentiment pilot

## Purpose

Alpaca supplied the raw news articles. FinBERT reads the financial-language
headline and summary and gives three probabilities: positive, neutral, and
negative. It does **not** predict a stock price by itself, decide whether a
stock is halal, or train the HalalifyAI return/risk model.

This first pilot intentionally uses only AAPL, MSFT, and NVDA during 2024.
It must not be joined to the 50-stock model yet.

## If the snapshot has zero articles

Do not score an empty table. First run this read-only diagnostic:

```bash
.venv/Scripts/python.exe -m src.data_pipeline.probe_alpaca_news_access --ticker AAPL
```

If `latest_articles_returned` is above zero, Alpaca News works for the account
but the requested historical range returned no coverage. If it is zero, the
account's News entitlement or credentials need checking. In either case, do
not treat an empty snapshot as usable sentiment data.

To test one exact historical range without writing files, add both dates:

```bash
.venv/Scripts/python.exe -m src.data_pipeline.probe_alpaca_news_access --ticker AAPL --start 2025-01-01T00:00:00Z --end 2025-12-31T23:59:59Z
```

## Run order

From the HalalifyAI folder in Git Bash, first install the optional scorer
packages once. This can take several minutes because PyTorch and the FinBERT
model are large.

```bash
.venv/Scripts/python.exe -m pip install -r requirements-sentiment.txt
```

Score the table that was already created from the passed Alpaca snapshot:

```bash
.venv/Scripts/python.exe -m src.features.score_finbert_news_sentiment data/interim/alpaca_news/20261129T153604Z
```

Then validate the created output:

```bash
.venv/Scripts/python.exe -m src.features.validate_finbert_news_sentiment data/interim/alpaca_news/20261129T153604Z/finbert_sentiment
```

## Files created locally

The scorer creates these Git-ignored interim files:

- `article_sentiment.csv` — one article score for each ticker/article row.
- `daily_finbert_sentiment.csv` — daily average positive, neutral, negative,
  and `mean_sentiment_score` (`positive - negative`).
- `metadata.json` — exact input, model, and availability rule.
- `validation_report.json` — whether the output passed basic checks.

The downloaded FinBERT files are cached under `artifacts/huggingface/` and
are also local only. No key, article dump, or model weight is committed.

## Meaning of a row

If a news article has positive 0.70, neutral 0.20, and negative 0.10, its
sentiment score is `0.70 - 0.10 = 0.60`. That means FinBERT found more
positive than negative financial wording. It does **not** mean a guaranteed
60% price return.

## What comes after a passed pilot

Review coverage and sample article scores first. Only if the team accepts the
pilot should we collect the same timestamped news data for all 50 stocks,
then test sentiment as an extra feature on chronological folds. A score can
only be used after its article was published; that rule prevents future-news
leakage.
