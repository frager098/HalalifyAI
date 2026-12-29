# Phase 3 v2 — Model lock and prospective test

The [test reservation](../configs/model_evaluation_v2_final_test_v1.json) locks the following FYP research procedures. It records the exact artifact, risk cutoffs, and test window.

| Task | Locked choice | Why |
| --- | --- | --- |
| Return | Existing market-only Phase 9 Logistic Regression and its fitted scaler. Rank stocks by P(Higher) − P(Lower). | Keeps the existing three-class output. The four-way listwise challenger with sentiment had a rank correlation of 0.0083, versus 0.0076 for the same ranker with market data alone. That result gives little evidence of useful ranking. Keep the return output experimental and separate from portfolio weights. |
| Risk | Annualized sample volatility of the previous 20 daily adjusted returns. Low through 18.49%, Medium through 28.16%, then High. The manifest contains the exact cutoffs. | The trailing-volatility procedure led the four-way development comparison with macro F1 of 0.541 and 1,055 High-to-Low errors. The best learned model scored 0.531 with 1,281 such errors. Those development scores used fold-specific cutoffs. The final-test rule reuses the earlier Phase 8 training-only cutoffs without refitting. |

## Reserved test

The prediction dates are **4 January–31 March 2027**, inclusive, on XNYS trading sessions. This is the first full calendar quarter after the lock. The test must wait until the last prediction's full 20-session outcome is available. The 2024–2025 comparisons and the earlier 2026 benchmark evaluation remain previously viewed evidence.

Before scoring, verify the frozen return artifact against its checksum, confirm the audited price input, and check eligible ticker and session coverage. Use prior bars only for feature warm-up and later bars only for outcomes. Keep the 20-session labels separate from prediction inputs. Score once on the reserved window and report return ranking against momentum, plus risk macro F1, High recall, and High-to-Low errors. If coverage or input checks fail, record the blocker without moving the window. Any later tuning requires a new test period.

The local copy of the Phase 9 return artifact in `reports/generated/portfolio_demo_phase9_source/return_model.joblib` matches the published checksum. This lock records the procedures for the FYP and future evaluation. The current app still serves its existing Phase 9 configuration. No final-test data was fetched or opened.

Open the [final-test notebook](../notebooks/model_evaluation_v2_final_test.ipynb). **Setup → Preflight** checks the locked artifact and prints the precise dates needed. Once the price audit is complete and the full outcome window has closed, put the audited bars and audit record at the paths listed in the notebook. Enter the confirmation in **Evaluate** and run that cell once to save the results.

Use the [price preparation notebook](../notebooks/model_evaluation_v2_final_test_prices.ipynb) to generate those inputs. **Setup → Preflight** reads only the frozen configuration and reference universe. After preflight's download time, **Download** saves the split-adjusted and all-adjusted SIP responses under `data/raw/model_evaluation_v2_final_test_v1/`. **Audit** checks the raw files and writes `audited_market_bars.csv` and `audit.json` at the final-test input paths. The collection time includes the delay required for historical SIP on Alpaca's free plan. [Alpaca market data FAQ](https://docs.alpaca.markets/us/docs/market-data-faq)
