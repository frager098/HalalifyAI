# Application screening from the Halal Terminal CSV

Halalify selected the [Halal Terminal S&P 500 Shariah Compliance Dataset](https://github.com/goww7/sp500-shariah-compliance/blob/master/README.md) as the source for its application screening verdicts. Use the publisher's monthly [CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/master/data/sp500-compliance.csv), matched to the [registered Halalify stocks](../../configs/screening_universe.json). The publisher schedules releases for the first of each month. Each stock's `as_of_date` gives its screening date. Record that separately from the CSV release date and the import time.

The owner selected the provider's `ftse` column as Halalify's application verdict. Display `compliant` as **Compliant** and `non_compliant` as **Non-compliant**. Display `questionable`, `insufficient_data`, or a missing ticker as **Needs review**. The application result identifies **Halal Terminal FTSE** and shows the stock's screening date and the CSV release date. Preserve the source columns for traceability. Use the ticker as the display name when the company name is blank.

When the current month's CSV is unavailable, use the most recent validated release available on or before the requested date. Keep that release's date and the stock's original screening date in the displayed result. A missing ticker in the selected release or a date with no available release yields **Needs review**.

On the Screening page, credit the source with wording equivalent to the following. Update the snapshot date when a new file is imported and describe any further changes made to the displayed data.

> Screening data from [Halal Terminal](https://www.halalterminal.com/), [S&P 500 Shariah Compliance Dataset](https://github.com/goww7/sp500-shariah-compliance), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Halalify filtered the dataset to its stock list.

**Source test.** The pinned [1 November 2026 CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/b625dfe1ecbc32415a944e3265503b70f8797a48/data/sp500-compliance.csv) (`3e35cd0467b6cc036ab9184268d9185b5526ea1fb2e1044a71c84f54b4d0340f`) and [1 December 2026 CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/5db6f3ccd4149516fa50073655ad873e80b3ff87/data/sp500-compliance.csv) (`c8dca7438380b2ce7d77f5d889825b51215ae35a173a18851db57c81f332ae00`) each matched all 50 stocks with no duplicate tickers, invalid dates, or unknown verdict values. Both had a blank company name for FISV, outside the current cohort. The tested FTSE column had 24 compliant, 18 non-compliant, and 8 insufficient-data results in each release for the cohort. HON and PG changed status. These files contain dated provider verdicts. Independent verification of the five checks still requires the underlying evidence. Portfolio use requires separate approval.

The [December 2026 FTSE results](../../reports/screening/halal_terminal_ftse_2026-12-01.md) list all 50 verdicts and screening dates, with the available provider explanations and unresolved discrepancies.

Use `python -m src.screening.halal_terminal --published-on YYYY-MM-DD --revision FULL_COMMIT_SHA` to import a pinned release into `data/interim/screening/halal_terminal.sqlite3`. For a local CSV, add `--csv PATH --sha256 EXPECTED_HASH`. Use `--cache PATH` for a separate verification run.

## Automated refresh

Run `python -m src.screening.halal_terminal --watch` alongside the AI service. It checks immediately and then every 24 hours while running. If a check fails, it retries in one hour. Use `--latest` for a one-time refresh and coverage summary. The refresh matches the configured universe by ticker. An uncovered ticker stays in the universe and displays **Needs review**. To expand coverage, update `configs/screening_universe.json` with the approved tickers.

The refresh identifies the latest GitHub commit touching the CSV and downloads the file pinned to that commit. It uses the commit's UTC date as the release date for application display. Each stock's `as_of_date` remains its screening date. The commit date does not establish when the file was first publicly visible for a historical backtest.

Keep `data/interim/screening/` on persistent storage shared by the watcher and the API. If GitHub is unavailable, the file is missing or incomplete, or the CSV fails validation, the API continues to use the previous validated release with its original dates. The watcher logs the failure and the date it is keeping, or reports that no validated release exists. A fresh cache with no validated release serves **Needs review** until an import succeeds. The watcher reports a missing current-month release and skips downloading revisions already stored. For unattended operation after a reboot, configure the watcher to start with the service using the host's existing process manager. The publisher still controls when new data is available.

An automatic refresh must include every currently registered ticker that the latest accepted release covered. If coverage drops, the watcher logs the affected symbols and keeps the last validated release active. Review confirmed changes to the publisher's coverage before importing the new pinned CSV manually with its verified checksum. Tickers already outside the provider's coverage remain **Needs review**. The watcher accepts a later same-day correction when GitHub supplies its commit time, preserves the earlier revision, and serves the corrected verdicts with the original release date. An older or unordered revision cannot displace a newer one. The importer upgrades existing cache files transactionally on the next write.

A blank or unrecognized verdict, missing or invalid screening date, or malformed row prevents activation. An explicit provider verdict of `insufficient_data` or `questionable` is a valid observation and displays **Needs review**. A blank company name uses the ticker as its display name.

## Serving and portfolio use

The [backend integration guide](<shariah screening integration.md>) defines deployment, authenticated requests, the complete response example, fallback behavior and acceptance checks.

The CSV supplies provider verdicts for display. Compliant-mode portfolio eligibility requires separate methodology approval and dated evidence available by each decision cutoff. The initial November and December 2026 releases postdate the earlier Phase 9 evaluation windows. Follow the portfolio branch's approved screening modes and keep model scores separate from screening.
