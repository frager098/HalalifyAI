# Daily SEC 8-K and GDELT sentiment

This research table joins to the existing Phase 6 market table by
`ticker, session_date`. It covers the same 50-stock universe, from 2020
through 2025. It is an input for a chronological comparison with the
market-only baseline.

The verified run produced 75,400 market rows. The 824 SEC filings
contributed scores to 814 stock sessions across 618 dates. The filtered
news sample contributed scores to 356 stock sessions across 15 dates.
Both sources generated at least one score for every stock. The current
prediction models still use market data only.
[Run summary and example rows](../data/samples/sentiment/daily_event_sentiment_run_v1.json)

## What the two columns measure

- `sec_8k_sentiment` is the average FinBERT score for the text in SEC
  Items 5.02 and 1.05 eligible that session. Item 5.02 also includes
  compensation disclosures. Item 1.05 covers disclosed material cyber
  incidents. Amended filings contribute newly disclosed text on their
  own dates. Item extraction failures appear in a separate report.
- `gdelt_sentiment` is the average FinBERT score for matched English
  headlines and descriptions eligible that session. GDELT matches
  company names in headlines using a list of aliases. Name matching
  can include irrelevant mentions, syndicated stories, and company
  announcements picked up by publishers. It flags quote and product
  pages, ambiguous Intel mentions, Chevron-sponsored sports coverage,
  and repeated headlines for exclusion from the daily average. One
  article about several companies can receive the same document-level
  score for each.

The pinned ProsusAI FinBERT model assigns positive, neutral, and
negative probabilities. Each score is the positive probability minus
the negative probability. The table includes counts for each source.
An empty score means there was no eligible scored document. A zero
score can be a genuine balance of positive and negative tone.

Documents enter features at the first market session on or after the
next New York calendar date. SEC uses the official filing date. GDELT
uses the later of the archive batch timestamp and reported timestamp.
Each document contributes once per ticker. `gdelt_archive_batches` reports how
many successfully downloaded batches became eligible on the session.
This count measures sampled archive availability, including batches
with no matched articles.

## Historical news coverage check

The initial check looked for all 50 stocks in 122 archive minutes.
It sampled twice per year from 2020 to 2025, plus two minutes containing
reporting on Starbucks' 2024 CEO succession. GDELT returned 70
batches with 201,656 metadata records. There were headline matches
for 49 stocks. No NextEra Energy headline matched in that sample.

A separate January 24, 2025 earnings window returned 24 of 48 requested
batches with 96,629 metadata records. Nine matches mentioned NextEra
Energy, including independent coverage of its earnings. The combined
sample has 1,646 matched ticker/article records across all 50 stocks.
The daily averages use 1,513 after filtering, with candidates retained
in the document audit file.
These are counts for selected minutes, with widely varying coverage by
ticker. The 76 combined 404 responses were recorded as unavailable
minutes. The archive requires a wider historical collection before
news scores can represent the full training period.
[Coverage counts for every ticker](../data/samples/sentiment/gdelt_coverage_sample_v1.json)
[GDELT Project Article List](https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/)
[NextEra earnings coverage](https://www.benzinga.com/insights/earnings/25/01/43189618/nextera-energy-earnings-analysis-q4-recap)

The minute list is saved for reproducibility. The [GDELT Project](https://www.gdeltproject.org/)
provides the news metadata. The public archive requires no API key.
A full 2020–2025 direct-archive sweep would probe over three million
minute URLs. GDELT also lists a BigQuery table, but any bulk replacement
needs to preserve a verified historical observation timestamp and
requires separate access and coverage checks.

## Reproduce the run

Use Python 3.12 from the repository root. Install the existing
dependencies with `python -m pip install -r requirements.txt -r requirements-sentiment.txt`.
Set `SEC_USER_AGENT` to a project name and contact email in your shell.

1. Download the GDELT sample with the saved UTC minute list. The output
   contains the downloaded gzip files and `requests.json` with every
   requested minute and response status. Repeat the command to retry
   temporary failures.

   ```text
   python -m src.data_pipeline.collect_gdelt_article_list configs/gdelt_coverage_sample_minutes_v1.txt data/raw/gdelt_article_list/coverage_and_nee_sample_v1
   ```

2. Download the eligible 8-Ks using the saved SEC submission indexes.
   The command prints the raw snapshot directory after writing the
   checksum manifest. Reuse an interrupted run with `--resume STAMP`.
   The index snapshot must be available locally at the path shown. This
   index contains 824 eligible primary documents, including 38
   amendments. Two documents contain Item 1.05.

   ```text
   python -m src.data_pipeline.collect_sec_filing_text_snapshot data/raw/sec_snapshots/20261128T170255Z --config configs/sec_8k_event_sentiment_v1.json
   ```

3. Substitute the SEC snapshot timestamp for `STAMP`. This checks the
   raw files, extracts target items, scores the SEC and news text, and
   makes one row per ticker and market session. Rerun with the same
   checkpoint if interrupted, or choose a new output folder for a
   separate run.

   ```text
   python -m src.features.build_daily_event_sentiment --sec data/raw/sec_filing_text/STAMP --gdelt data/raw/gdelt_article_list/coverage_and_nee_sample_v1 --market data/processed/model_inputs/phase6_expanded_features_v1/market_features_and_labels.csv --out data/processed/event_sentiment/v1_screened --checkpoint data/interim/event_sentiment/v1_checkpoint.json
   ```

   Expect `daily_event_sentiment.csv` to contain market keys, both
   scores, and source counts. `document_sentiment.csv` holds the source
   URLs and scores for auditing. `gdelt_coverage.json` reports all 50
   stocks including zero-match tickers, `sec_extraction_exceptions.json`
   records unreadable item sections, and `metadata.json` identifies
   the market input, scoring model, and source snapshots.
