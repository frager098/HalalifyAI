# Phase 5 — Market and sentiment weighting

The [four-way study](PHASE2_MODEL_EVALUATION_V2.md) tests the additional SEC financial inputs. This experiment follows the screenshot's two-source weighting plan on the same four development folds and preserves the earlier results.

| Version | Market | Sentiment |
| --- | ---: | ---: |
| V1 | 100% | 0% |
| V2 | 0% | 100% |
| V3 | 50% | 50% |
| V4 | 70% | 30% |
| V5 | 30% | 70% |
| V6 | 80% | 20% |
| V7 | 20% | 80% |
| V8 | Chosen from 0% to 100% in steps of 10% | Remainder |

Weights blend the two models' three-class probabilities. Multiplying feature columns would change the experiment and can be canceled by standardization. Sentiment uses the verified daily SEC 8-K and GDELT scores and coverage fields. SEC cash and assets stay in the separate four-way study.

The candidates are Logistic Regression, Random Forest, XGBoost, LSTM, GRU, and a hybrid combining market XGBoost with sentiment GRU. The recurrent models use the current session and nine preceding sessions for the same stock, padding unavailable history explicitly. Settings and seeds are fixed. Models only use earlier rows when fitting. Each V8 weight is chosen on the last 20% of development dates within the outer training block, with overlapping 20-session training outcomes purged. The model then refits on the permitted outer training rows and keeps the selected weight for that fold's scoring block. Imputation, scaling, and risk cutoffs come from the applicable training role.

Run the [notebook](../notebooks/phase5_weighted_comparison_v1.ipynb) in order.

1. **Setup** locates the repository and prints the active environment and folder.
2. **Preflight** reads the development CSV and manifest under `data/processed/model_inputs/phase2_four_way_development_v1/`. It verifies the 54,500 development rows and lists any files that need to be included in the Colab input ZIP.
3. **Compare** trains on the permitted rows for each fold or loads the existing report. A new run saves 384 results to `reports/model_evaluation/model_evaluation_v2/phase5_weighted_v1.json`.
4. **Review** shows all eight versions per model and the V8 weights picked inside each fold. The report also contains High-risk recall, High-to-Low errors, and every V8 trial.

The final test is outside the input. The existing model lock governs the prospective evaluation.

## Development results

The run produced all 384 results. Each task scored 48,400 matched validation rows across four folds. The table gives the strongest model for each version, using mean daily rank correlation for return and macro F1 for risk. Scores are averages across the four folds.

| Version | Best return model | Rank correlation | Best risk model | Macro F1 |
| --- | --- | ---: | --- | ---: |
| V1 | GRU | 0.01216 | Logistic Regression | 0.51981 |
| V2 | Logistic Regression | 0.00259 | Random Forest | 0.35019 |
| V3 | GRU | 0.01551 | Logistic Regression | 0.51472 |
| V4 | GRU | 0.01264 | Logistic Regression | 0.51879 |
| V5 | GRU | 0.01602 | Logistic Regression | 0.50463 |
| V6 | GRU | 0.01226 | Logistic Regression | 0.51909 |
| V7 | GRU | 0.01158 | Logistic Regression | 0.49049 |
| V8 | GRU | −0.00411 | Logistic Regression | 0.51982 |

**Return.** The 30% market / 70% sentiment GRU led on average. Its rank correlation stayed close to zero and the blend improved over market-only GRU in two of four folds. The best return scores for XGBoost, LSTM and the hybrid were 0.00222, 0.00377 and 0.00089.

**Risk.** The 20-day volatility benchmark from the matched four-way report scored 0.54083 macro F1 with 1,055 High-to-Low errors. V8 Logistic Regression chose 100%, 80%, 90% and 100% market by fold. It scored 0.51982 and had 1,464 High-to-Low errors. Some candidates traded overall performance for fewer severe errors. For example, the V4 hybrid had 947 High-to-Low errors and 0.49417 macro F1.

The fixed model settings and four-fold averages support an exploratory comparison. The GRU blend's small and inconsistent development gain leaves the locked Logistic Regression return model and 20-day volatility risk procedure in place. The reserved 2027 test stayed unopened.

Report SHA-256 `3c35be2cb57dd17e340642060029115a27e60d21d557b66c64ba9966149ef0fe`.
