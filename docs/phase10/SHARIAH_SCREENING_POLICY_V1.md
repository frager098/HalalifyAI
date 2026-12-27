# Phase 10 Shariah screening policy v1

**Status:** Approved by the project owner for Step 10.2.

Use the monthly Halal Terminal FTSE verdict as the application screening
source. The watcher checks for releases daily. Preserve the exact source
revision, screening date, and verified publication or availability time.
The provider computes the screening verdict. Halalify maps it independently
of the Phase 9 models.

| Provider result | Portfolio screening status |
| --- | --- |
| Compliant | Pass |
| Non-compliant | Fail |
| Needs review, questionable, insufficient data, missing ticker, or no verified release | Unknown |

For a compliant portfolio, use the latest verified release available by
the rebalance cutoff. Admit only stocks marked Pass. A screening date alone
does not establish when the verdict was available. Preserve earlier releases
when a correction is published and apply the correction only from its verified
availability time. Follow the existing Phase 10 screening exit rule for held
stocks that change to Fail or Unknown.

For the 2024–2025 backtest, plan the unrestricted comparison. Classify the
compliant comparison as unavailable unless Step 10.3 identifies approved
historical screening evidence available at the relevant cutoffs. In
unrestricted mode, screening status remains visible and does not exclude
stocks. The November and December 2026 provider releases cannot establish
2024–2025 eligibility.

The provider method, CSV fields, and watcher behavior are documented in
`docs/screening/halal_terminal.md` at screening revision
`1ead22251691c8220db27b03fda7dba5f8d2f4c6`. This policy delegates the
underlying business and financial checks to the provider for accepted
verdicts. Any alternative historical methodology requires separate approval.
