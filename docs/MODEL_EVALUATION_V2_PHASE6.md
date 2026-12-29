# Phase 6 — Tuning and overfitting checks

Use the four frozen development folds from the [Phase 5 comparison](PHASE5_WEIGHTED_COMPARISON_V1.md).

- **Return.** Tune market-only Logistic Regression and the leading GRU blend with 30% market and 70% sentiment. Compare with the original Phase 5 configurations and the 20-day momentum benchmark.
- **Risk.** Tune Logistic Regression with market only and an 80% market and 20% sentiment blend. Compare with Phase 5 market-only Logistic Regression and trailing 20-day volatility on the same validation rows.

The Logistic Regression grid uses `C = 0.01, 0.1, 1.0`. The GRU checks epochs 3, 5 and 10 with and without dropout and weight decay. The inner validation block chooses the epoch count and settings. The chosen model is then fitted on the whole permitted outer training block before scoring the outer validation dates.

Every inner fit excludes rows whose 20-day outcomes reach the tuning block. Every outer fit excludes rows whose outcomes reach outer validation. Imputers, scalers and risk thresholds use only the respective fitting rows. Return uses rank correlation. Risk uses macro F1, High-risk recall and the count of High-risk cases predicted Low.

Report training-to-validation gaps, changes against the original Phase 5 scores on matched rows, and gains by fold. A large gap can indicate overfitting or changing market conditions. These folds informed the Phase 5 shortlist, so any gain is development evidence. The locked procedure is outside the tuning workflow.

## Run

Open [the Phase 6 notebook](../notebooks/model_evaluation_v2_phase6_tuning.ipynb) and run these cells in order.

1. **Setup** finds the local repository or clones `feature/model-evaluation-v2` in Colab. It prints the active environment and location.
2. **Preflight** verifies the shared development CSV, manifest and the original Phase 5 and four-way reports. Expect **54,500 rows and 16 fold roles**. In Colab upload one `phase6_tuning_inputs.zip` containing the missing files at the repository-relative paths it prints. If the Phase 6 code is still local, include the listed Phase 6 module as well.
3. **Tune** searches the earlier blocks and scores the selected candidates on the four outer folds. Expect eight completion messages and 12 candidate/fold results in `reports/model_evaluation/model_evaluation_v2/phase6_tuning_v1.json`. If the report already exists, the cell displays it.
4. **Review** shows the settings, scores, training gaps and Phase 5 changes for each fold.

## Results

All 12 candidate/fold results used the same stock dates as Phase 5. Each candidate was scored on 48,400 validation rows across the four folds.

| Task and candidate | Training | Later validation | Original Phase 5 | Simple benchmark |
| --- | ---: | ---: | ---: | ---: |
| Return, market-only Logistic Regression | 0.14238 | −0.00306 | −0.00188 | 0.00058 |
| Return, GRU with 30% market / 70% sentiment | 0.21231 | 0.01773 | 0.01602 | 0.00058 |
| Risk, Logistic Regression | 0.58296 | 0.51993 | 0.51981 | 0.54083 |

**Return.** Both models scored much higher on training dates than on later dates. The tuned GRU gained 0.00171 on average over the Phase 5 GRU. It improved two folds, tied one and fell in the fourth. This shows weak out-of-sample ranking on these development dates. The gap is consistent with overfitting and may also reflect changes across market periods.

**Risk.** Tuning made little difference to Logistic Regression. Risk macro F1 averaged 0.51993 versus 0.54083 for trailing volatility. Tuned Logistic Regression found a higher share of actual High-risk cases on average (52.9% versus 46.4%), while classifying 1,458 High-risk cases as Low versus 1,055 for trailing volatility.

The locked return and risk procedures stayed in place. The reserved final test remained unopened.

Report SHA-256 `240408d591643cf9a626b6e6170f9e685a5670a3a7fbdedbe661e86da2303e65`.
