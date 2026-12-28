# Phase 1 v2 — Prediction and evaluation specification

## Objectives

Use the existing 50-stock research universe and make both predictions after session t closes. The horizon is 20 trading sessions on the shared exchange calendar.

| Task | Target | Primary metric | Additional checks |
| --- | --- | --- | --- |
| Return | Adjusted close at t+20 divided by adjusted close at t, minus one. Assign Lower, Middle, or Higher relative to eligible peers on date t. | Mean within-date Spearman | Macro F1, class precision and recall, ordinal error |
| Risk | Sample standard deviation of adjusted daily returns from t+1 to t+20, annualized by multiplying by √252. | Macro F1 | High-risk recall, High predicted Low, probability quality |

Reuse the current label builder. Require at least 45 eligible peers for return and exclude rows with incomplete target windows under the existing eligibility rules. Equal returns share their average rank. With n eligible outcomes, ranks up to n/3 are Lower, ranks up to 2n/3 are Middle, and higher ranks are Higher. Fit risk boundaries at the one-third and two-thirds quantiles of eligible training outcomes. Each boundary belongs to its lower band. Apply the training boundaries unchanged to validation. The return classifier's ranking score is P(Higher) − P(Lower).

## Inputs and comparison

1. **Market and SEC financials.** Run the existing [v2 notebook](../notebooks/model_evaluation_v2.ipynb) with its fixed model settings. Compare each candidate with and without the reviewed assets and cash-to-assets features on identical rows. The local filing review matched 1,472 original filings across 49 tickers. Unverified observations remain missing, and the notebook fits its imputer on training rows.
2. **Sentiment.** After checking timestamps and coverage, compare market only, market + SEC financials, market + sentiment, and market + both. Run all four on the same dates and stocks over the available common history. Use the same market-only baseline inside that comparison. Keep SEC filing tone and external news tone separate. Use the first eligible session after publication, and distinguish missing source coverage from a neutral score.
3. **Shariah screening.** The independent December 2025 evidence and the provider's December 2026 verdicts support screening and portfolio eligibility. The provider release supplies verdicts and dates, so it cannot supply missing historical SEC figures. Use neither screen as a prediction feature or to retrospectively select training rows.

The verified SEC financial observation must match the original filing, issuer, and reported period. It is eligible from the first trading session after filing. The v2 run uses log assets and the cash-to-assets ratio from the same filing. Other fundamental fields require separate verification.

## Evaluation gates

- Use the four frozen walk-forward development folds for the existing v2 notebook. Training labels must finish strictly before the next validation block begins. Keep all stocks on each date together. Fit transforms and risk thresholds inside each training fold.
- Compare return against the current Logistic Regression and momentum baselines. Compare risk against the current HistGradientBoosting and trailing-volatility baselines. The candidate must improve the primary metric on average and in at least three of four matched folds against the current learned baseline. For risk, also require no drop in average High recall and no increase in total High-to-Low errors. Apply these rules separately to each task.
- Keep the existing development cutoff of 1 July 2024 for the current notebook. The previously viewed 2024–2025 periods and the January–September 2026 benchmark evaluation cannot serve as a fresh final test. A fresh window is **pending**. Register its exact dates, eligible sources, and evaluation protocol before viewing outcomes. Lock the candidate using development evidence and access the new test once.
- Maintain the current app models while evaluating challengers. Listwise scores can be assessed for ranking. Any change to the app's three-probability output requires a separate decision.

## Branch references

The model-evaluation GitHub tip used for this update is [`1400770`](https://github.com/frager098/HalalifyAI/commit/14007701aa52e8d9ac6801ccb3a17c9b84af2e28). The local v2 baseline and challenger notebook were added in `336712f`. The Shariah worktree was updated to [`43b1094`](https://github.com/frager098/HalalifyAI/commit/43b1094), including the [separately dated provider screening report](https://github.com/frager098/HalalifyAI/blob/43b1094/reports/screening/halal_terminal_ftse_2026-12-01.md). The [frozen inference specification](../configs/phase9_inference_contract_v1.json) and [earlier Phase 1 specification](Approved%20phases%20specifications.md) retain the existing model and label definitions.
