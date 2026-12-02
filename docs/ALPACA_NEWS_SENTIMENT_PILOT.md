# Alpaca News / sentiment-data pilot

## Purpose

This pilot collects original news for AAPL, MSFT, and NVDA during 2024. It is a
small test before any full 50-stock collection. The existing price model is not
changed.

## What is collected

For every article Alpaca returns, the raw local files preserve its article ID,
headline, summary when supplied, source, URL, related ticker(s), and exact
`created_at` publication timestamp. Full article content is deliberately not
requested. Raw provider files are local under `data/raw/alpaca_news/` and are
not pushed to GitHub.

## What is not collected or claimed

- An article headline is not automatically positive or negative sentiment.
- Article count is not a sentiment score.
- The pilot does not train, tune, or change the return/risk model.
- News is not used for Shariah screening.

## Student-run order

Run these from the HalalifyAI folder. The existing `.env` needs the same Alpaca
keys already used for price collection.

```bash
python -m src.data_pipeline.collect_alpaca_news_snapshot
```

Copy the new folder printed by that command, then validate it:

```bash
python -m src.data_pipeline.validate_alpaca_news_snapshot data/raw/alpaca_news/NEW_FOLDER_NAME
```

Only if validation says `"status": "passed"`, make the timestamp-preserving
daily table:

```bash
python -m src.data_pipeline.build_alpaca_news_daily_table data/raw/alpaca_news/NEW_FOLDER_NAME
```

This creates local files under `data/interim/alpaca_news/NEW_FOLDER_NAME/`:

- `news_articles.csv`: one row per article and related project ticker.
- `daily_news_coverage.csv`: daily article and source counts.
- `metadata.json`: tells readers these are not sentiment scores.

## Next decision

After the pilot is checked, the team can choose a real financial-text sentiment
scorer and evaluate it fairly against the current model on chronological folds.
If it does not improve results consistently, it will not be used.
