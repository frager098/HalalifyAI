# SEC filing-text sentiment pilot

## What this is

This is the official-disclosure source for the sentiment module. It began
with Apple’s 2024 SEC 10-Q and 10-K filings and now covers the 50-stock
research universe for 2020–2025. It extracts Management Discussion and
Analysis (MD&A) and uses FinBERT to score the tone of management’s language.
The saved run `20261205T182109Z` passed validation with scores for 1,201
filings across 50 stocks. The current prediction models use market data only.

## How the module can expand

- **Shared SEC evidence.** Reuse issuer CIKs, accession numbers, original
  filings, source links, and dates when verified inputs overlap. Screening
  needs its own reviewed financial facts and business activity evidence.
  Filing tone and news scores stay outside the Shariah rules.
- **Official events.** Start with a sample of Form 8-K Item 5.02 (certain
  leadership changes and compensation) and Item 1.05 (material cybersecurity
  incidents). A read-only inventory of our saved 2020–2025 indexes found
  785 ticker/filing records tagged 5.02 across 50 stocks and one tagged 1.05.
  These are candidate disclosures. Read the actual item before labelling a
  resignation, breach, or other event. The [reviewed 8-K pilot](SEC_8K_EVENT_AND_NEWS_PILOT.md)
  retains SEC acceptance timestamps and uses the next calendar day after
  the official filing date as its conservative eligibility date.
  [SEC guidance on Form 8-K](https://www.sec.gov/rules-regulations/staff-guidance/corporation-finance-interpretations-cfis/exchange-act-form-8-k)
- **External news.** Pilot dated headlines and summaries across a few
  stocks before scaling to 50. Check coverage and manually review positive
  and negative stories, leadership changes, stakeholder disputes, regulatory
  issues, data breaches, product failures, and outages. The local Alpaca
  2024 snapshot had zero articles for the three pilot stocks. The Finnhub
  2024 Apple probe also returned zero articles on 2026-12-07. Finnhub's free
  tier documents one year of company news history. The
  [GDELT archive check](SEC_8K_EVENT_AND_NEWS_PILOT.md#free-historical-news)
  recovered 2024 coverage for a pilot event.
  [Finnhub Company News documentation](https://finnhub.io/docs/api#company-news)

Keep source type, ticker, source record ID or URL, public availability time,
and event category with each score. Keep event category separate from tone,
deduplicate repeated coverage, and record missing source coverage. Compare
market-only, market plus filing tone, and then market plus verified event
or news features on the same chronological evaluation rows. Add sources
only after their historical coverage and publication times can be checked.

## Why it is historically safe

Each report has an SEC filing date. Its text becomes eligible only from the
next calendar day after that date. We never use a report merely because its
financial quarter ended earlier.

## Resume the Apple pilot

The saved Apple snapshot `20261201T172709Z` contains three 2024 10-Qs and
one 10-K. The corrected validation report passed for all four files. The
extracted sections have the expected Item 2 or Item 7 headings and end
within the management discussion.

The first scoring run saved four filing scores from eight chunks. It used
1,600-word chunks and FinBERT processed only the first 512 tokens of each.
Keep those files as pilot history. To score the full original extraction
with the corrected scorer, run this from the repository root in Git Bash:

```bash
.venv/Scripts/python.exe -m src.features.score_sec_filing_text_sentiment data/interim/sec_filing_text/20261201T172709Z --output-dir data/interim/sec_filing_text/20261201T172709Z/finbert_sentiment_v2
```

This reads the existing section CSV and metadata and writes two score CSVs
and metadata to the new directory. Expect four filing rows, multiple token
windows per filing, and an eligible date one calendar day after each filing.
The original extraction uses `section_text`. Newer extractions also provide
a `scoring_text` column, which the scorer prefers when present. Each window
fits within FinBERT's context limit, including its special tokens. The filing
score averages the window probabilities and subtracts mean negative from
mean positive.

## Start a fresh Apple pilot

Set the SEC identifier in Git Bash for this terminal only:

```bash
export SEC_USER_AGENT="HalalifyAI FYP your-email@example.com"
```

Collect Apple’s four 2024 10-Q/10-K primary filing pages from the already
validated SEC snapshot:

```bash
.venv/Scripts/python.exe -m src.data_pipeline.collect_sec_filing_text_snapshot data/raw/sec_snapshots/20261128T170255Z
```

Copy the timestamped folder printed by the command. Then validate it:

```bash
.venv/Scripts/python.exe -m src.data_pipeline.validate_sec_filing_text_snapshot data/raw/sec_filing_text/NEW_TIMESTAMP
```

If you already created an older validation report before the Inline XBRL
validator update, preserve it and write the corrected check under a new name:

```bash
.venv/Scripts/python.exe -m src.data_pipeline.validate_sec_filing_text_snapshot data/raw/sec_filing_text/NEW_TIMESTAMP --report-name validation_report_after_inline_xbrl_fix.json
```

Only after it says `"status": "passed"`, extract the MD&A sections:

```bash
.venv/Scripts/python.exe -m src.features.extract_sec_filing_management_discussion data/raw/sec_filing_text/NEW_TIMESTAMP
```

The result is local, Git-ignored evidence under:

```text
data/interim/sec_filing_text/NEW_TIMESTAMP/management_discussion_sections.csv
```

Open that CSV and inspect the four rows before FinBERT is used. Confirm that
each row starts with Item 2 (10-Q) or Item 7 (10-K) and looks like Apple’s
management discussion—not a contents page or unrelated section.

After that review, score the sections with the FinBERT packages already
installed for the earlier pilot:

```bash
.venv/Scripts/python.exe -m src.features.score_sec_filing_text_sentiment data/interim/sec_filing_text/NEW_TIMESTAMP
```

This creates `finbert_sentiment/filing_text_sentiment.csv`. Each filing has
average positive, negative, neutral and `mean_sentiment_score` values. The
score becomes eligible **the day after that filing's SEC filing date**. It is
not a price-return percentage and it does not train the model yet.

## 50-stock research collection after the pilot

The separate `sec_filing_text_sentiment_universe_v1.json` configuration
requests the project’s 50 tickers, only 10-Q/10-K filings dated from 2020-01-01
through 2025-12-31. It deliberately excludes the reserved 2026 period.

Run this after reviewing the refreshed Apple pilot. The saved snapshot
contains recent and older submissions indexes. The collector reads both,
checks all 50 tickers before downloading, and records each filing's source
index in the new manifest. A read-only inventory of snapshot
`20261128T170255Z` found 1,201 matching ticker/filing records across 50
tickers (24–25 per ticker). This is the expected collection count, subject
to successful downloads and validation.

```bash
.venv/Scripts/python.exe -m src.data_pipeline.collect_sec_filing_text_snapshot data/raw/sec_snapshots/20261128T170255Z --config configs/sec_filing_text_sentiment_universe_v1.json
```

This can take time because it downloads many official filing pages politely,
with a delay between SEC requests. It writes a new immutable raw folder and
will never overwrite the Apple pilot or an earlier universe collection.
If a connection drops, find the timestamp of the hidden `.staging`
directory in `data/raw/sec_filing_text/` and rerun the same collection
command with `--resume YYYYMMDDTHHMMSSZ`. The collector checks each saved
HTML page before reusing it and downloads the missing pages.

After collection, copy the printed timestamp into `STAMP` and run:

```bash
STAMP=REPLACE_WITH_PRINTED_TIMESTAMP
.venv/Scripts/python.exe -m src.data_pipeline.validate_sec_filing_text_snapshot "data/raw/sec_filing_text/$STAMP"
.venv/Scripts/python.exe -m src.features.extract_sec_filing_management_discussion "data/raw/sec_filing_text/$STAMP"
```

The validator checks the saved HTML against its checksums and writes
`validation_report.json` in the raw snapshot. Run extraction only when
validation passes. The extracted table keeps both `section_text`
(original MD&A) and `scoring_text` (the copy with only repeated legal/website
boilerplate removed). Expect one extracted row per filing in
`data/interim/sec_filing_text/$STAMP`. The extractor handles words split
by HTML formatting and uses verified chapter boundaries in reports whose
numbered SEC items point to another part of the document. Review sections
across issuers and filing forms before scoring. If any filing has an
unrecognized boundary, the extractor reports the file names.

```bash
.venv/Scripts/python.exe -m src.features.score_sec_filing_text_sentiment "data/interim/sec_filing_text/$STAMP"
```

The scorer writes `finbert_sentiment/filing_text_sentiment.csv` alongside
the window scores and metadata. Expect one score per extracted filing with
the next-calendar-day eligibility date. The Phase 9 predictors exclude SEC
sentiment. Using it in a predictor requires a separate chronological
experiment. For each stock and prediction session, select only the latest
filing whose `eligible_from_date` is on or before that session. Leave
earlier dates with no eligible filing missing.

The command uses PyTorch by default. If OpenVINO is installed in the active
environment and reports a supported Intel GPU, add `--openvino-device GPU`
to score with the same FinBERT checkpoint and window settings. The
accelerated Apple run matched all 30 PyTorch window rows within 0.000003
in each class probability. The output metadata identifies the backend.
For a full universe run, add
`--checkpoint "data/interim/sec_filing_text/$STAMP/finbert_checkpoint.json"`.
If scoring is interrupted, repeat the same command to reuse saved scores.
The checkpoint must match the text, scoring configuration, and backend.
