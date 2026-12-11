# Phase 10 evaluation protocol v1 — approval draft

**Status:** Draft for team and supervisor review, 2026-12-06. No portfolio
backtest is authorized by this draft. Freeze an approved revision before
looking at portfolio results. Record approvers, date, and the final file hash
in the approval record. Do not edit an approved version in place.

## Existing constraints

- Scope is a research prototype for U.S. equities, initially the selected
  50-stock universe. The list is not a historical universe of compliant stocks;
  selection and survivorship bias must be disclosed.
- The Phase 9 return output is a same-date rank score,
  `P(Higher) - P(Lower)`, not an expected percentage return. The risk output is
  a Low/Medium/High future-volatility class. Both packages have development
  status and uncalibrated probabilities. Do not feed their scores into a
  mean-variance optimizer as expected returns.
- Signals use after-close inputs. A trade based on them cannot execute at that
  same close. Shariah eligibility is rule-based and separate from ML. The user
  selects either Shariah-compliant or unrestricted screening mode. The latter
  may include compliant and non-compliant stocks and must be labeled as such.
- The 2024–2025 Phase 9 evaluation and viewed 2026 outcomes are development
  evidence for these models, not untouched portfolio tests. A later untouched
  claim needs a newly reserved period before its outcomes are inspected.

## Decisions to freeze before implementation

| ID | Decision | Proposed starting rule for review | Approval status |
| --- | --- | --- | --- |
| P1 | Universe and period | Use the existing 50-stock research universe. Choose the exact start/end dates only after the historical screening and execution-price coverage audit. Record dated membership and exclusions; do not present the selected universe as survivorship-free. | Open |
| P2 | Rebalance calendar | Make the portfolio decision after the close of the last trading session of each calendar month. Simulate the resulting trades at the next tradable session's open. Define the first and last rebalance dates after the historical coverage audit. | Monthly frequency and calendar rule decided; historical date range open |
| P3 | Information cutoff | Freeze market features, predictions, and screening inputs at each rebalance close. An SEC fact becomes eligible only after its documented public availability. Reject missing or unverifiable availability. | Open |
| P4 | Screening mode and Shariah eligibility | The user freely selects Shariah-compliant or unrestricted mode. Record and display each stock as pass, fail, or unknown in either mode. In compliant mode, admit only stocks passing the approved historical screen, so unknown status is ineligible. In unrestricted mode, screening status alone does not exclude a stock. No model prediction can override compliant-mode screening. | Mode choice and unknown-status display decided; methodology pending |
| P5 | Portfolio objective | Compare three methods: (1) equal weighting over mode-eligible stocks as the benchmark, (2) a modest tilt toward higher Phase 9 return ranks as the main AI strategy, and (3) constrained minimum variance as a research comparison. Use the same screening mode, risk preference, rebalance dates, stock and sector caps, cash treatment, and trade timing for each. Run minimum variance only where the historical price window supports its risk estimate; report unavailable dates and retain the first two methods for a matched comparison. Choose a final method only after reviewing return before trading costs, downside risk, turnover, concentration, and holdings. Specify the exact tilt formula and minimum-variance inputs before backtesting; never treat rank scores as expected percentage returns. | Three-method comparison decided; exact formulas and final method open |
| P6 | Risk preference | The user selects cautious, balanced, or growth. At rebalance, stocks predicted High risk may together receive at most 20% of total portfolio value for cautious, 35% for balanced, or 50% for growth. These are ceilings, not target weights or requirements to buy High-risk stocks. Measure exposure against total portfolio value including cash. Keep the model's Low, Medium, and High class definitions fixed across profiles. Define handling of missing risk predictions before backtesting and check historical feasibility. | Profiles and numerical ceilings decided; missing-prediction rule and feasibility open |
| P7 | Position and sector limits | The user selects **Keep limits firm** or **Stay invested**, independently of screening mode and risk preference. Firm limits cap each stock at 10% and each sector at 30% of total portfolio value at rebalance. Stay invested starts with those limits; only when they prevent full investment, it may raise the stock cap to at most 15% and the sector cap to at most 40%. Never exceed these relaxed caps. Apply the same selected limits to the matched benchmark. Set the sector classification/version, minimum holdings, and exact weight-allocation/tie rules before backtesting. | User choice and cap ceilings decided; implementation details and historical feasibility pending |
| P8 | Cash and total return | Under either allocation choice, hold any capital that cannot be assigned within its applicable stock and sector caps as cash, earning zero return in the research backtest. If no stocks qualify, hold 100% cash for that rebalance. Measure stock total return including dividends and account for splits without creating a gain or loss. Verify the adjusted-price, dividend, split, and spin-off accounting in the historical price audit so no event is counted twice. Apply the same conventions to the matched benchmark. Any dividend purification in Shariah-compliant mode depends on the approved methodology and historical income data. | Zero-return cash and total-return objective decided; accounting verification and purification methodology open |
| P9 | Execution prices | After each monthly after-close decision, simulate trades at the next tradable session's open. Verify usable historical open prices and their adjustment basis before implementation. Define missing-price, corporate-action, and final liquidation rules. Never use label returns as executed returns. | Next-session open decided; data and accounting rules open |
| P10 | Trading costs | Report only simulated portfolio return before trading costs. Do not insert an unsupported commission, spread, or slippage estimate. Show turnover and clearly disclose beside every return display that a real investor may pay execution costs and receive a different return. The platform does not execute trades. | Before-cost return and disclosure decided |
| P11 | Benchmark | For each user screening mode, equal-weight the same mode-eligible stocks on the same rebalance dates, with matched execution, cash, and missing-price rules. It must not use ML ranks. Compare methods within each mode. | Open |

These P5 and P6 choices are research hypotheses, not proven portfolio
improvements. The [Phase 9 handoff](../phase9/PHASE9_HANDOFF_REPORT_V1.md)
reports weak return ordering (mean daily Spearman 0.044087) on a viewed
development period. Its risk model has lower High-risk recall and more
High-to-Low errors than the trailing-volatility comparator. A small tilt
limits reliance on the return ranking; ordered High-risk exposure ceilings
express the user's preference while retaining the same model class meanings.
The 20%, 35%, and 50% ceilings are user-selected portfolio rules. Historical
feasibility and investment outcomes have not yet been evaluated.

The caps above apply to target weights at each rebalance and are measured
against total portfolio value, including cash. **Stay invested** is a target,
not a guarantee: when the 15% stock or 40% sector ceiling still prevents full
investment, the remainder stays in cash. Record the number of qualifying
stocks and sectors, the caps actually applied, cash share, and any relaxation
on every rebalance. Holdings may drift above a target cap between rebalances
as prices move; the approved rebalance rule must say how to correct that drift.
For example, with seven qualifying stocks, a 10% stock cap allows at most 70%
in stocks. A 15% cap can permit full investment only if the sector cap and
other rules also allow it. The historical input audit must check how often
either choice cannot reach full investment before this draft is frozen.

## Accounting and review rules

At each cutoff, record the selected screening mode, universe membership, each
security's screening status and mode eligibility, source dates, available
Phase 9 predictions and package identities, selected
weights, and any exclusion reason. The trade ledger must record intended
weights, simulated shares/notional, reference open price, cash, holdings,
portfolio value, and turnover. Mark unavailable predictions or prices; never
fill them with later values. The approved protocol must choose whether such a
stock is excluded or the rebalance is skipped.

Report total and annualized return, annualized volatility, Sharpe ratio with
its specified risk-free-rate convention, maximum drawdown, turnover, maximum
single-name and sector concentration, cash share, holdings over time, and
eligible-stock counts. Label all returns as **before trading costs**; show the
matched benchmark and per-period differences. Show turnover and disclose that
actual investor returns may be lower because of execution costs. Include
date-level failures. The approval record must settle the annualization
calendar, return convention, Sharpe denominator, and turnover definition.

**Acceptance criteria for the evaluation:** the frozen inputs and code reproduce
both ledgers and metrics; every compliant-mode holding passed the approved
screen using information available by its cutoff; each unrestricted-mode
holding has an honestly labeled screening status; after-close signals execute no earlier
than the next session; both portfolios share dates, eligible stocks, and
execution rules; exceptions are explicit; results and source limitations are
reported.
There is no predeclared minimum excess return in the existing project plan.
The decision is whether the system can be evaluated reproducibly and whether
the observed result supports a bounded research claim, including a negative
result. Predictive accuracy alone does not pass this gate.

## Approval record

Before Step 10.4 or a portfolio backtest, fill in: approved protocol version
and SHA-256; team and supervisor names/date; decisions P1–P11; approved
Shariah specification identity; exact metric formulas; and any changes from
this draft. Step 10.3 may inspect coverage without viewing strategy outcomes.

**Current gate:** Not approved. Step 10.1 is prepared for review, not complete.
