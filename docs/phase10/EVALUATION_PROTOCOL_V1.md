# Phase 10 evaluation protocol v1

**Status:** Approved and frozen by the project owner. The project owner approved the historical replay, coverage, and benchmark amendments within
version 1 before viewing portfolio backtest results.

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

## Approved evaluation rules

| ID | Decision | Evaluation rule | Implementation or evidence status |
| --- | --- | --- | --- |
| P1 | Universe and period | Use the existing 50-stock research universe. Begin the portfolio comparison with the decision after the 2024-07-31 close, the first month-end in the saved post-training Phase 9 prediction period. Earlier market data may supply lookback features and covariance inputs but is not a performance period for this fixed-model AI portfolio comparison. Make the last decision after the 2025-11-28 close and value the final holdings at the 2025-12-31 close. Record dated membership and exclusions, and disclose survivorship bias. | Planned dates agreed; historical coverage checked in Step 10.3 |
| P2 | Rebalance calendar | Make the portfolio decision after the close of the last trading session of each calendar month. Simulate the resulting trades at the next tradable session's open. The first and last planned decisions follow the 2024-07-31 and 2025-11-28 closes, respectively. | Monthly calendar and decision dates agreed |
| P3 | Information cutoff | Freeze market features, predictions, and screening inputs at each rebalance close. An SEC fact becomes eligible only after its documented public availability. Reject missing or unverifiable availability. | Cutoff approved |
| P4 | Screening mode and Shariah eligibility | The user freely selects Shariah-compliant or unrestricted mode. Record and display each stock as pass, fail, or unknown in either mode. In compliant mode, admit only stocks passing the approved historical screen, so unknown status is ineligible. In unrestricted mode, screening status alone does not exclude a stock. No model prediction can override compliant-mode screening. | Mode choice and unknown-status display decided; methodology pending |
| P5 | Portfolio objective | Compare two selection breadths: all mode-eligible stocks and the top 30 mode-eligible stocks by Phase 9 return score. Within each breadth, compare (1) equal weighting, (2) a modest score-based AI tilt, and (3) constrained minimum variance as a research comparison. Use the same screening mode, risk preference, rebalance dates, stock and sector caps, cash treatment, and trade timing for matched comparisons. Minimum variance uses Ledoit-Wolf shrinkage covariance using at least 240 shared daily returns within the latest 252 completed trading sessions. If coverage falls below that minimum or the covariance estimate is invalid, report minimum variance unavailable for that breadth and date; retain the other two methods for a matched comparison. Choose a final selection and weighting method only after reviewing return before trading costs, downside risk, turnover, concentration, and holdings. Use the score-based tilt formula below as the proposed rule; never treat rank scores as expected percentage returns. | Both breadths, three-method comparison, 252-session window, 240-return minimum, and covariance estimator decided; historical feasibility and final method open |
| P6 | Risk preference | The user selects cautious, balanced, or growth. At rebalance, stocks predicted High risk may together receive at most 20% of total portfolio value for cautious, 35% for balanced, or 50% for growth. These are ceilings, not target weights or requirements to buy High-risk stocks. Measure exposure against total portfolio value including cash. Keep the model's Low, Medium, and High class definitions fixed across profiles. A Phase 9 request missing a required model input makes that prediction run unavailable under the current service contract; do not silently drop that stock from the panel. Check historical feasibility. | Profiles and numerical ceilings decided; historical feasibility open |
| P7 | Position and sector limits | The user selects **Keep limits firm** or **Stay invested**, independently of screening mode and risk preference. Firm limits cap each stock at 5% and each sector at 30% of total portfolio value at rebalance. Stay invested starts with those limits; only when they increase feasible investment, it may raise the stock cap to at most 10% and the sector cap to at most 40%, using the smallest common relaxation level specified below. Never exceed these relaxed caps or the risk-profile High-risk ceiling. Use the same allocation rule for matched methods. Do not impose a separate hard minimum-holdings count; report actual holdings and cash. Use a dated, versioned sector classification, preferring historical GICS if usable, as specified below. | Caps, redistribution, no separate minimum, and sector-source policy decided; historical sector coverage pending |
| P8 | Cash and total return | Under either allocation choice, hold any capital that cannot be assigned within its applicable stock, sector, and risk caps as cash, earning zero return in the research backtest. If no stocks qualify, hold 100% cash for that rebalance. Include dividends once in total return; account for splits by adjusting shares without creating a gain or loss. Verify the accounting basis for adjusted prices and corporate actions in the historical audit so no event is counted twice. For an unverifiable spin-off, merger, delisting, or other material action, mark affected results unavailable instead of inventing proceeds. Apply the same conventions to matched methods. Any dividend purification in Shariah-compliant mode depends on the approved methodology and historical income data. | Zero-return cash, total-return and corporate-action principles decided; data accounting verification and purification methodology pending |
| P9 | Execution prices | After each monthly after-close decision, simulate trades at the next tradable session's open. Verify usable historical open prices and their adjustment basis before implementation. If a required open cannot be verified after repair, do not execute that month's planned rebalance; carry positions and cash and record the missed rebalance. A required compliant-mode screening exit follows the separate rule below. At the backtest end, value holdings at the last verified close without inventing a final sale. Never use label returns as executed returns. | Next-session open, missing-open, and end-valuation rules decided; historical price and corporate-action audit pending |
| P10 | Trading costs | Report only simulated portfolio return before trading costs. Do not insert an unsupported commission, spread, or slippage estimate. Show turnover and clearly disclose beside every return display that a real investor may pay execution costs and receive a different return. The platform does not execute trades. | Before-cost return and disclosure decided |
| P11 | Benchmark | Compare both selection breadths and all three weighting methods under both risk classifiers. Add an equal-weight top-30 comparison ranked by trailing 20-session return. Use the matched comparison rules below. | Comparison design and trailing-volatility settings approved. |

### Portfolio selection breadths (P5 and P11)

The Phase 9 prediction request still uses its valid declared active universe of
45-50 stocks; portfolio selection follows the prediction coverage check below and the selected
screening mode. At each rebalance, sort the
mode-eligible stocks by descending Phase 9 return score, breaking exact ties by
ticker as in Phase 9. The **all-eligible** breadth considers every eligible
stock. The **top-30** breadth considers the first `min(30, eligible_count)`
stocks; do not fill its remaining places with screen-ineligible stocks. Apply
the same risk and concentration rules to both breadths. A top-30 candidate may
receive zero final weight when limits bind, so report both candidate count and
actual holdings count. Report cash and the number of eligible stocks excluded
by top-30 selection at every rebalance. Neither breadth is declared the final
product choice before the matched backtest is reviewed.

### Benchmark comparisons (P11)

For each screening mode, risk profile, and cap setting, compare the 12
combinations of two selection breadths (all eligible or Phase 9 top 30),
three weighting methods (equal weight, modest AI tilt, or constrained minimum
variance), and two risk class sources (Phase 9 or trailing volatility).
Apply the same High-risk ceiling to either classifier. For the trailing
volatility classifier, use the latest 20 completed one-session total
returns through the decision close. Calculate their sample standard
deviation multiplied by `sqrt(252)`. Apply the frozen Phase 9 cutoffs
in annualized decimal units: Low at or below `0.18147671306250138`,
Medium above that through `0.27948690312156266`, and High above the
second cutoff. Use the existing cutoffs without recalibration.

If a stock lacks a complete verified 20-return window, exclude it from
both arms of the matched risk-classifier comparison for that date and
record the reason. Apply this check after validating the saved predictions
and before screening or ranking. If fewer than 45 usable stocks remain,
skip that rebalance for both arms and carry holdings and cash under the
existing screening-exit rules. Apply the same candidate pool to the
matched ranking comparison using trailing-volatility classes.

For the additional comparison, rank candidates by their completed trailing
20-session total return through the decision close, descending with ticker
ascending for ties. Select up to 30, start with equal weights, and use the
trailing-volatility risk classes. Compare with the Phase 9 top-30 equal-weight
variant using the same trailing-volatility classes. Both arms start from a
common eligible candidate pool before ranking.

Compare methods by changing one choice at a time. Keep dates, candidate
eligibility rules, caps, execution, and cash treatment matched. Use the same
prediction coverage gate for these research comparisons. Where a control
needs extra historical data, record its coverage and use shared uninterrupted
valuation periods for direct comparisons. Report any missed rebalances.

Review return, drawdown, turnover, concentration, cash, and holding counts
within each risk profile. Prefer the simpler method if the observed differences
are small. Report the strongest candidate among the tested methods as development
evidence. A separate reserved period can check whether the choice holds up.

For minimum variance, use the latest 252 completed trading sessions through
the decision close as the lookback window. Keep only dates with a verified
one-session return for every candidate. A return needs valid prices at the
closes of that session and the immediately preceding trading session. Drop
a date for all candidates if any candidate lacks that return. Do not fill
gaps, use multi-session returns, or extend the window to replace missing dates.

Require at least 240 shared return dates. Estimate covariance using
Ledoit-Wolf shrinkage on those aligned returns. Minimize estimated portfolio
variance at the same invested share and under the same stock, sector, and risk
caps determined below.

With fewer than 240 shared returns or an invalid covariance estimate, record
the reason and skip the minimum-variance rebalance for that breadth and date.
Carry its holdings and cash forward, subject to required Shariah exits. If
it has never invested, remain in cash. Equal weight and AI tilt can rebalance
when their inputs are valid. Keep the missed rebalance in the comparison
when all portfolios can be valued. Report valuation gaps and compare over
shared uninterrupted periods. The separate 45-stock prediction coverage
check still applies before portfolio selection.

### Proposed modest AI score tilt (P5)

At each monthly decision, let `N` be the number of candidate stocks in the
selected breadth. For each candidate stock `i`, use the Phase 9 return score
`s_i = P_i(Higher) - P_i(Lower)` from the same valid prediction run. Let `s_bar`
be the arithmetic mean of those `N` scores. Its unconstrained starting weight
as a fraction of total portfolio value is:

`w_i = (1 / N) * [1 + 0.10 * (s_i - s_bar)]`.

`1 / N` is the equal-weight starting point; `s_i - s_bar` measures the stock's
score relative to that breadth's candidate group; `0.10` is the proposed tilt-strength
coefficient. The Phase 9 score is between -1 and +1 and is a relative class
score, not a predicted percentage return. Centering scores makes the starting
weights sum to 100%; each starts between 80% and 120% of its equal weight.
Stocks with identical scores get identical starting weights. If all scores are
equal, the method reduces to equal weight. If `N = 1`, start at 100% for that
stock before applying portfolio caps; if `N = 0`, hold 100% cash.

For example, with 20 candidate stocks, equal weight is 5%. If a stock scores
`0.40` and the group's average is `0.10`, its starting weight is
`5% * [1 + 0.10 * (0.40 - 0.10)] = 5.15%`. If the average score is zero,
scores of `-1`, `-0.5`, `0`, `0.5`, and `1` correspond to starting weights of
`4.50%`, `4.75%`, `5.00%`, `5.25%`, and `5.50%` respectively. The group average
cannot be zero if all stocks score 1 or all score -1.

These are starting weights, not final holdings. Apply the selected stock and
sector caps and the risk-profile High-risk ceiling afterward, using the same
allocation rules for the matched equal-weight benchmark; any unallocatable
share remains zero-return cash. Unlike the earlier ordinal-rank proposal,
this rule responds to score differences: nearly equal scores give nearly equal
weights. The `0.10` coefficient is a design choice, not a published optimum or
a validated portfolio result. Mathematical checks of sums, positivity, order,
and bounds passed for generated probability panels; historical portfolio
performance and suitability of the coefficient remain untested.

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
not a guarantee: when the 10% stock or 40% sector ceiling still prevents full
investment, the remainder stays in cash. Record the number of qualifying
stocks and sectors, the caps actually applied, cash share, and any relaxation
on every rebalance. Holdings may drift above a target cap between rebalances
as prices move; the approved rebalance rule must say how to correct that drift.
For example, with seven qualifying stocks, a 5% stock cap allows at most 35%
in stocks; a relaxed 10% cap allows at most 70%. Full investment under a 5%
stock cap needs at least 20 holdings, and under a 10% cap at least 10, even
before sector and High-risk constraints. With exactly 20 candidates, a firm
5% cap can also remove the AI tilt if the allocation maximizes invested capital,
because all 20 must be held at 5% to invest fully. The historical input audit
must check how often either choice cannot reach full investment before this
draft is frozen.

### Constrained allocation and sector classification (P7)

For each breadth and method, use only its selected candidate stocks. Let
`C(a)` be the largest feasible invested share under all constraints when the
stock cap is `5% + 5% * a` and the sector cap is `30% + 10% * a`, for
`0 <= a <= 1`; the selected risk-profile High-risk ceiling never changes.
For **Keep limits firm**, set `a = 0`. For **Stay invested**, choose the
smallest `a` for which `C(a) = C(1)`; this reaches full investment when it is
possible and otherwise reaches the maximum possible invested share without
relaxing farther than needed. If relaxing cannot increase the invested share,
this selects `a = 0`. Record `a`, the resulting caps, and any residual cash.

First fix the invested share at `C(a)`. For equal weighting and the AI tilt,
select feasible stock weights that minimize the sum of squared differences
from their respective unconstrained starting weights. This redistributes
blocked weight among selected stocks with remaining capacity while keeping
their weights as close as possible to the intended method. For minimum
variance, minimize `w' Sigma w` using the Ledoit-Wolf covariance estimate
`Sigma` at the same fixed invested share and under the same caps. Define
nonnegative stock weights; cash is `1 - sum(stock weights)`. Exact return-score
ties at the top-30 selection boundary use ticker ascending, consistent with
Phase 9. Record any numerical solver failure as an unavailable allocation;
never publish weights that violate a cap.

Do not force a minimum number of holdings beyond the selected breadth and
caps. Report candidate count, positive-weight holding count, sectors, and cash
at each rebalance, and flag reduced diversification when fewer than 20 stocks
receive positive weight. Holdings may drift above a target cap as prices move
between monthly decisions; report the drift and restore caps at the next
successful monthly rebalance. The separate Shariah screening exit still applies
between rebalances.

Use one dated, versioned sector classification for all methods. Prefer a
historical GICS sector assignment if its dated source and permitted use can be
verified in Step 10.3; otherwise approve and freeze a documented historical
alternative before backtesting. A current or undated sector label cannot be
silently substituted for a historical label. If a candidate's sector cannot
be verified at its cutoff, exclude it from portfolio allocation, record the
exclusion, and use the same remaining candidates for matched methods.

### Corporate-action accounting (P8)

Use one reconciled price and event basis for trading and valuation. Count each
cash dividend once in total return; adjust share count for a split so the
split itself creates no gain or loss. Never add a dividend as cash when the
chosen total-return price series already includes it. For a spin-off, merger,
delisting, or other material event, use documented event terms and dates.
If those facts cannot be verified, mark the affected portfolio result
unavailable instead of inventing cash proceeds, a new security, or a return.
Step 10.3 must verify the available open prices, closes, adjustment factors,
and event records before the specific accounting implementation is frozen.

### Historical prediction replay and portfolio coverage

The backtest simulates how the portfolio rules would operate on historical
dates. Read the saved Phase 9 predictions from
[predictions.csv](../../reports/model_evaluation/phase9_reused_period_evaluation_v1/predictions.csv).
Validate each monthly set against the decision session, frozen model identities,
and declared active roster. Use saved return rank scores and predicted risk
classes. The backtest can replay these results without calling FastAPI.

Require at least 45 distinct stocks from a valid Phase 9 ranking with both a
valid return score and risk class before screening or top-30 selection. If an
individual saved prediction is missing or invalid, exclude that stock from the
new allocation and log the ticker and reason. Give all matched methods the
same remaining inputs and preserve their saved scores. The final portfolio
may hold fewer than 45 stocks after screening and allocation.

If fewer than 45 usable stocks remain or no valid ranking exists, create no
new target weights and record **portfolio update unavailable** with the reason.
The live FastAPI contract still requires a complete response for its declared
active universe. A rejected API request supplies no predictions to reuse.

In the backtest, keep the failed month in the performance timeline. Subject to
the screening-exit rule below, carry existing holdings and zero-return cash
forward, valuing holdings with verified historical prices and recording their
actual value changes. If no portfolio has been established yet, remain in cash.
Record the failed rebalance, reason, and carried positions; do not treat
carrying positions as a successful new allocation.

### Screening exit independent of prediction availability

In Shariah-compliant mode, if an existing holding changes from pass to fail or
unknown under the approved point-in-time screen, record the status change and
simulate an exit at the next session's verified open after the result became
available. This exit is required even if the AI prediction run fails. If that
open is unavailable, do not record a sale or treat the holding as part of a
valid compliant portfolio. Mark the compliant-mode backtest unavailable from
the missed exit until a verified exit can be simulated, recording the unresolved
holding and reason rather than silently counting its returns as compliant.
The screen's effective-date rule and source availability are specified in
Step 10.2.

For the non-trading application, display the current status and indicate that
the stock should be removed from a Shariah-compliant portfolio. The application
does not execute or claim that the user sold any real shares.

### Missing trade price and end of test

For a scheduled monthly rebalance, first repair or independently verify a
missing next-session open. If a required open remains unverifiable, mark the
planned rebalance unavailable, make no rebalance trades, and carry the existing
positions and cash through that month only where those holdings remain eligible
under the selected mode. Keep the month in the performance and failure records.
If a compliant holding now fails or becomes unknown, apply the screening-exit
rule above; an unverified required exit makes compliant-mode results unavailable.
If a price needed to value an existing holding is missing, mark that valuation
and its return unavailable until the price is repaired; do not treat a missing
day as zero return or join returns across the gap. At the test's final date,
report holdings and cash at the last verified close; do not simulate a final
liquidation solely for reporting.

## Accounting and review rules

At each cutoff, record the selected screening mode, universe membership, each
security's screening status and mode eligibility, source dates, available
Phase 9 predictions and package identities, selected
weights, and any exclusion reason. The trade ledger must record intended
weights, simulated shares/notional, reference open price, cash, holdings,
portfolio value, and turnover. Mark unavailable predictions or prices; never
fill them with later values. Apply the historical prediction coverage, screening
exit, and missing-price rules above.

Report total and annualized return, annualized volatility, Sharpe ratio with
its specified risk-free-rate convention, maximum drawdown, turnover, maximum
single-name and sector concentration, cash share, holdings over time, and
eligible-stock counts. Label all returns as **before trading costs**; show the
matched benchmark and per-period differences. Show turnover and disclose that
actual investor returns may be lower because of execution costs. Include
date-level failures. Use the following frozen calculation conventions for the
research prototype; an unavailable daily valuation prevents a continuous
performance calculation across that gap.

### Performance calculation conventions

Use daily portfolio net asset value (`V_t`) after valuing stock holdings and
zero-return cash, including dividends and verified corporate actions. Assume
no external deposits or withdrawals and report returns before trading costs.
For `D` consecutive valid trading-day returns:

- Daily return: `r_t = V_t / V_(t-1) - 1`.
- Total return: `V_end / V_start - 1`, equivalently
  `product(1 + r_t) - 1` over the same uninterrupted period.
- Annualized compounded return: `(V_end / V_start)^(252 / D) - 1`;
  `252` is the stated approximate trading-day year convention.
- Annualized volatility: `sample_std(r_t) * sqrt(252)`.
- Sharpe ratio with a 0% research risk-free reference rate:
  `mean(r_t) / sample_std(r_t) * sqrt(252)`. The reference-rate
  assumption is separate from the zero-return cash rule. If there are fewer
  than two valid returns, report volatility and Sharpe as undefined. If daily
  standard deviation is zero, report volatility as zero and Sharpe as
  undefined rather than dividing by zero.
- One-way turnover at each executed rebalance: `0.5 * sum_j
  abs(w_post,j - w_pre,j)`, where `j` includes every stock and cash,
  `w_pre` uses values immediately before trades, and `w_post` uses values
  immediately after trades. For example, selling 20% of portfolio value in
  one stock and buying 20% in another gives 20% turnover. An unexecuted
  rebalance has zero executed turnover; report its intended orders separately.
- Maximum drawdown: the largest decline from a prior daily portfolio-value
  peak, `max_t(1 - V_t / max_(u <= t) V_u)`, over an uninterrupted valuation
  period.

Report the observed period length beside annualized figures; do not interpret
them as a forecast. The 252-day annualization convention is distinct from the
252-session lookback used to estimate minimum-variance weights.

**Acceptance criteria for the evaluation:** the frozen inputs and code reproduce
both ledgers and metrics; every compliant-mode holding passed the approved
screen using information available by its cutoff; each unrestricted-mode
holding has an honestly labeled screening status; after-close signals execute no earlier
than the next session; methods compared within one breadth share dates,
candidate stocks, and execution rules; cross-breadth comparisons use the same
screening mode and dates; exceptions are explicit; results and source limitations are
reported.
There is no predeclared minimum excess return in the existing project plan.
The decision is whether the system can be evaluated reproducibly and whether
the observed result supports a bounded research claim, including a negative
result. Predictive accuracy alone does not pass this gate.

## Approval record

The project owner approved and froze version 1. The approval date and file
checksum are recorded in the Phase 10 roadmap. Step 10.2 supplies the approved
screening specification. Step 10.3 verifies coverage for the planned dates.
Run compliant-mode comparisons only when those prerequisites are satisfied.
