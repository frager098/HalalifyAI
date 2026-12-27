# HalalifyAI model development phases

This roadmap covers the research prototype for U.S. equities. Its goal is to find risk and return models that work reliably on later data and support an explainable portfolio under the user's selected Shariah screening mode. No accuracy, return, or compliance result is guaranteed by this plan.

The current [model evaluation](MODEL_EVALUATION.md) provides a promising Ridge risk benchmark. Learned return models have not consistently beaten 20-day momentum. The saved 2024–2025 test labels were viewed in earlier notebooks, so that period cannot serve as a fresh blind test. The current [data review](DATA_REVIEW.md) records source-integrity, corporate-action, and historical-identity issues.

The [approved phase 1 specification](Approved%20phases%20specifications.md) sets peer-relative return classification and training-derived volatility classes for experiments. Existing absolute-return, SPY-relative, and numerical-volatility results remain named benchmarks.

## Phase 1 — Define the prediction tasks and selection rules

- Keep separate return and risk models with a 20-trading-session horizon and predictions made after session **t** closes.
- For the new return task, classify each eligible stock's future return as Lower, Middle, or Higher **relative to other eligible stocks on the same date**. Evaluate ordering across stocks as the primary stock-selection objective. Compare class quality with macro F1, per-class precision and recall, ordinal error, and a confusion matrix. Where a classifier supplies probabilities, its proposed ranking score is `P(Higher) - P(Lower)`.
- For risk, retain future annualized realized volatility as the target quantity. Define Low, Medium, and High using the pooled training outcomes' 1/3 and 2/3 quantiles. Freeze the boundaries for each fitted model or chronological fold. Make macro F1 primary and report High-risk recall, severe underestimation, ordinal error, and probability quality.
- Preserve existing absolute-return regression and classes, SPY-relative results, numerical risk forecasts, and 20-day momentum as comparisons. Report numerical errors for numerical models, but judge stock selection with ranking measures on the same dates and stocks.
- Record how eligible stocks, ties, missing future outcomes, class boundaries, prediction timing, and model selection will work. Define all choices before examining results from a new evaluation period.
- Keep user risk preference in later portfolio construction. The meaning of a model's classes should stay stable for a given model version.

**Exit evidence:** A versioned modeling specification with formulas, units, reference universe, label rules, baselines, primary metrics, and open decisions. Do not describe a rank score or class probability as a percentage return.

## Phase 2 — Repair and validate source data

Work through these steps in order. Mark a step complete only when its evidence is saved. A finding can be **resolved**, **excluded from the next dataset**, or **open with a documented limitation**; do not turn an open finding into a verified flag. Keep all original raw files and the existing modeling snapshot unchanged.

**2026-10-22 status:** All 14 steps have been executed with saved evidence and dispositions. The market-only research gate is open; SEC predictors remain excluded. The 18 price checksum mismatches were recovered to their exact original digests in a separate snapshot. Event magnitudes and complete historical identities remain unverified. See [the phase 2 data decision](DATA_REVIEW.md#phase-2-decision--2026-10-22) and `reports/data_validation/v1/consolidated_review/phase2_report.json`. Checked boxes mean the stated review/evidence work is complete, including explicit exclusions and limitations; they do not mean every finding is resolved.

### Source inventory and integrity

- [x] **2.1 Identify the exact inputs.** List the versioned Alpaca SIP and SEC snapshot directories, their manifests, the interim price CSV, and the saved modeling CSV. Record request parameters and observed date coverage for each. **Done when:** one inventory names the files and versions used in every later check; the older IEX dataset is listed separately.
- [x] **2.2 Reproduce the integrity findings.** Recompute file hashes against both provider manifests, and verify the saved model CSV against its metadata. Start from the existing price audit and SEC panel reports. **Done when:** an expected-versus-actual hash table identifies every mismatch, including the previously reported 18 Alpaca pages and two AAPL SEC files, without changing their manifests.
- [x] **2.3 Check what the Alpaca mismatches mean.** Compare the affected raw pages to the normalized SIP price rows on ticker, date, split-adjusted values, fully adjusted values, and volume. Separate byte-only differences from value differences. **Done when:** every affected page has a recorded comparison result and any changed market rows are listed for review.
- [x] **2.4 Check the AAPL SEC files.** Compare the affected companyfacts and submissions files with any preserved trusted copy or a new separately versioned download. Check CIK, accessions, filing dates, concepts, and values relevant to the candidate panel. **Done when:** the mismatch is explained or AAPL remains excluded from SEC features with a recorded reason.
- [x] **2.5 Choose and verify the source version.** Recover matching original bytes if available, or collect a new immutable snapshot and generate its own manifest at collection time. Never overwrite the old snapshot or change old expected hashes merely to pass validation. **Done when:** the source version for further work is named, its hashes pass, and differences from the previous version are documented. If acquisition is unavailable, record the blocker and continue only with explicitly limited research checks.

### Market prices and historical identity

- [x] **2.6 Run the cleaner on verified inputs.** Reuse `src/data_pipeline/clean_source_data.py` and inspect its quarantine, coverage, review, and report files. Its recorded earlier run stopped at a checksum mismatch. **Done when:** a new run has a completed `report.json`, or the exact remaining failure is saved and assigned for resolution.
- [x] **2.7 Check trading-session coverage.** Compare each stock's dates with the reference sessions and its actual listing period. Record gaps, unexpected dates, and observed starts and ends, including LIN's later start. **Done when:** a per-ticker table explains each material coverage exception without claiming requested dates were received.
- [x] **2.8 Review large price moves.** Revisit the nine previously flagged moves above 25%, one event at a time, using the split and fully adjusted series and independent dated evidence where available. **Done when:** each event is classified as verified, unresolved, or excluded with its evidence; genuine moves are not automatically deleted.
- [x] **2.9 Review corporate-action differences.** Group the 92 previously flagged dates where the two price bases differ by over one percentage point. Work through groups in small batches, starting with the known GE, DHR, and HON events; reconcile split, dividend, and spin-off candidates with dated provider or issuer records. **Done when:** each batch has documented interpretations or explicit unverified flags; adjusted-return features and labels use one stated price convention.
- [x] **2.10 Build a dated ticker/issuer review.** Record current and historical identifiers, listing dates, ticker changes, and major reorganizations in batches of ten companies; start with META/FB, LIN, GE, DHR, HON, and the XOM SEC mapping exception. **Done when:** affected dates are mapped or flagged, and the current 50-stock selection and survivorship bias are documented. Do not infer a complete historical identity map from today's ticker lookup.
- [x] **2.11 Record signal availability.** State that features using session `t`'s close can be acted on no earlier than the next observed trading session. Keep missing provider delivery timestamps visibly missing. **Done when:** the timing rule and `bar_available_at` limitation are in the validation report; the close-to-close target is not described as an executable holding return.

### SEC semantics and phase exit

- [x] **2.12 Validate candidate SEC facts.** Check assets and cash one concept at a time for USD units, instant periods, 10-K/10-Q forms, filing/accession provenance, restatements, conflicts, and the conservative availability date. Confirm that `cash_to_assets` uses the same accession and period. **Done when:** accepted and quarantined facts are traceable to source filings and no market date receives a future filing.
- [x] **2.13 Keep unsupported fundamentals separate.** Review debt components, revenue durations, restricted cash, and receivables issuer by issuer before making ratios. Record which definitions and companies remain incomplete; do not fill historical gaps with current provider values. **Done when:** an approved candidate list and an unresolved-concepts list exist. Profit margin and market capitalization stay absent until their historical inputs are validated.
- [x] **2.14 Publish the phase 2 data decision.** Summarize source versions, coverage, checksums, exclusions, quality flags, the 50-stock universe limitation, and the exact rows/fields eligible for the next market-only experiment. State separately whether SEC features meet their point-in-time and provenance requirements. **Done when:** another developer can reproduce the report and tell which dataset can enter phase 3, which fields are research-only, and what evidence is still missing.

**Exit evidence:** An immutable selected source version, a reproducible validation report, an issue log with dispositions, and a clearly scoped market-data input for phase 3. SEC features require their own evidence before joining. Phase 2 may preserve documented limitations, but it must not label unresolved rows or fields as verified.

## Phase 3 — Build a saved feature and label dataset

Work through these steps in order. Keep the existing `data/processed/model_inputs/legacy_model_dataset_2026-10-09T115557Z/` snapshot and its `targets_metadata.json` unchanged; its labels are comparison benchmarks, not the approved phase 3 labels. Use the market-only `prices_clean.csv` selected by the [phase 2 decision](DATA_REVIEW.md#phase-2-decision--2026-10-22). SEC predictors remain excluded.

### Fix the dataset contract

- [x] **3.1 Confirm the input and output contract.** Read the phase 2 report to get the selected cleaned-price path and source hashes. List required source columns, one output row per `(ticker, session_date)`, intended output columns, and where a new versioned dataset will be saved. Keep SPY as a benchmark, not a modeled stock. **Done when:** a short schema and the exact selected source version are recorded before coding.
- [x] **3.2 Decide peer-group edge cases.** Record which company rows can receive a same-date return class, apply the approved minimum of 45 active reference stocks (90% of 50), including dates before LIN trades, how missing future outcomes affect a date, and a tie rule that does not split equal returns arbitrarily. Do not silently change the approved 50-stock reference universe. **Done when:** the rule is approved and can be expressed as deterministic tests; unresolved dates can remain unlabeled.
- [x] **3.3 Define the phase 3 split and label contract.** Record the chronological training dates used to derive the risk quantiles, the development split fields to save, the actual 20-session target end date, class names/codes, and the next-session signal-timing convention. Treat these as dataset-version definitions; phase 4 must still define and check each evaluation fold and refit risk boundaries using that fold's training rows. **Done when:** each saved label can be traced to its dates and, for risk, its training-only boundaries.

### Build the market-only table

- [x] **3.4 Add one reproducible build command.** Create a focused entry point that accepts the selected cleaned-price file and writes to a new versioned directory. Refuse duplicate ticker/date keys, invalid dates or prices, missing required columns, and an existing output directory. **Done when:** a single documented command builds a new table without modifying raw files or the older modeling snapshot.
- [x] **3.5 Calculate historical market features.** Reuse [`src/feature_engineering/market_features.py`](../src/feature_engineering/market_features.py) on the selected company rows and SPY benchmark. Keep the provider all-adjusted close convention for returns; use only sessions through `t` and leave incomplete rolling windows missing. Preserve input keys and row order when attaching features. **Done when:** each output feature aligns with its original ticker/date and no earlier row changes if later prices are altered.
- [x] **3.6 Calculate continuous 20-session outcomes.** For each company, calculate adjusted-close return from `t` to `t+20` and annualized sample volatility from returns `t+1` through `t+20` on the shared session calendar. Save the actual target-window end date. A missing bar anywhere in a required future window leaves the affected outcome missing. **Done when:** hand-checked windows, gaps, and final 20 sessions have the expected values or missing markers.
- [x] **3.7 Assign same-date return classes.** Apply the approved Lower/Middle/Higher rule to future returns only after step 3.2 has a recorded policy. Save peer counts and an explicit reason for dates or rows left unlabeled; keep continuous returns available for preserved numerical benchmarks. **Done when:** complete eligible dates produce reproducible classes and equal returns follow the recorded tie rule.
- [x] **3.8 Assign fixed risk classes.** Compute the 1/3 and 2/3 quantiles from eligible training outcomes only, save both numerical boundaries, then apply them unchanged to later rows. Keep the continuous volatility target for numerical risk benchmarks. **Done when:** changing validation or later outcomes cannot change the boundaries or earlier classes.
- [x] **3.9 Attach split, quality, and provenance fields.** Save the dataset split or eligibility status, `target_window_end`, selected source version, price-quality flags, and signal-availability limitations. Do not turn phase 2's unresolved corporate-action or historical-identity findings into verified flags. **Done when:** every excluded or unlabeled row has a traceable reason and the output never presents close-`t` target returns as executable trades.

### Verify and publish

- [x] **3.10 Lock the model-input allowlist.** Save explicit feature names separately from identifiers, labels, future-window dates, split/status fields, and provenance. Validate that only allowlisted columns can enter model inputs. **Done when:** tests reject an attempted target, future date, or split field as a feature; SEC columns are absent.
- [x] **3.11 Test the transformations.** Test row/key alignment, shared-session chronology, feature warm-up, incomplete future windows, peer ties and missing peers, training-only risk cutoffs, and no future influence on features. **Done when:** focused tests pass for both ordinary rows and boundary cases.
- [x] **3.12 Save metadata and reproduce the build.** Save formulas, units, class policy, split dates, source and code hashes, output hash, row/class counts, missingness by column, and the run command. Run the command again on the same input. **Done when:** the two datasets and their substantive metadata match; any differing run identifiers or timestamps are documented.

**Completed phase 3 artifact:** `data/processed/model_inputs/market_features_and_labels_v1/market_features_and_labels.csv`, with metadata and per-task eligibility flags. Two full builds matched. See `decision.md` for step reviews. Phase 4 evaluation remains pending.

**Preserved intermediate artifact:** `data/processed/model_inputs/market_features_intermediate_2026-10-23T012858Z/market_features.csv` contains market features and nominal split fields. Its missing rolling-window values are intentional; labels begin in step 3.6. Future builds use `market_features_<UTC timestamp>/market_features.csv`.

**Exit evidence:** A saved, reproducible feature/label dataset with metadata and tests for the important transformations.

## Phase 4 — Freeze chronological evaluation

Start with `data/processed/model_inputs/market_features_and_labels_v1/market_features_and_labels.csv` and its metadata. The audit found 118,987 eligible rows per task with complete allowlisted features and labels. Keep the original 124,987 rows and their missingness reasons for traceability. The saved `risk_class` uses one development training boundary; recompute risk cutoffs inside every new training fold before scoring.

### Lock the evaluation contract

- [x] **4.1 Verify the phase 3 input.** Check CSV and metadata hashes, unique `(ticker, session_date)` keys, expected class codes, allowlisted features, actual target end dates, and per-task eligibility reasons. **Done when:** one reproducible audit confirms the rows available to each task and fails on corrupted or inconsistent inputs.
- [x] **4.2 Write the bounded experiment protocol.** Name the return and risk tasks, candidate models and simple baselines from phase 5, primary and secondary metrics, feature groups, and a small parameter-search budget. Mark 2024–2025 as reused evidence and specify what would count as a later fresh test before viewing its outcomes. **Done when:** the choices are recorded and versioned before running new comparisons.
- [x] **4.3 Choose chronological development blocks.** Use shared XNYS session dates for all stocks; specify outer training/evaluation date ranges and earlier inner training/validation ranges for each outer block. Do not mix stocks from one date across a fold boundary. **Done when:** every row has at most one role per fold and all training dates precede its evaluation dates.

### Check leakage in every fold

- [x] **4.4 Purge overlapping outcomes.** For each boundary, remove a training row when its actual `target_window_end` is on or after the first evaluation date. Apply the same rule between inner training and validation. **Done when:** saved fold checks show zero training outcome windows reaching an evaluation block, including boundary and missing-end cases.
- [x] **4.5 Apply task-specific row eligibility.** Use `return_eligible` or `risk_eligible`, complete allowlisted features, and present labels for the chosen task. Retain excluded-row counts by date, ticker, and reason. **Done when:** train and evaluation matrices contain no missing required values and the coverage loss is reported.
- [x] **4.6 Refit risk classes inside each fold.** Calculate the 1/3 and 2/3 volatility quantiles from that fold's eligible, purged training outcomes only; apply those fixed cutoffs to its inner validation and outer evaluation rows. Save cutoffs and class counts for each fold. **Done when:** changing later outcomes cannot alter an earlier fold's cutoffs or labels. Treat phase 3's saved risk classes as dataset-version reference labels, not universal fold labels.
- [x] **4.7 Isolate learned preprocessing.** Fit scaling, imputation if later needed, feature selection, and probability calibration on the permitted training portion only. An inner validation used for tuning must not also be used to fit its preprocessing. **Done when:** pipeline checks fail if a fitted transform or calibration step sees evaluation dates.

### Freeze and hand off

- [x] **4.8 Check ranking groups.** For return evaluation, keep each session's eligible peers together and record their counts. Use the approved 45-stock activity and outcome quorum and tie policy; skip a date that lacks enough evaluated peers, with a recorded reason. **Done when:** within-date metrics use only valid groups and no ticker is silently substituted into the reference universe.
- [x] **4.9 Save fold definitions and tests.** Save exact dates, row counts, purged keys/counts, fold-specific risk cutoffs, dataset/code hashes, and tests for chronology, overlap, feature exclusion, missingness and peer groups. **Done when:** a second run reconstructs identical fold membership and metadata from the same inputs.
- [x] **4.10 Freeze the evaluation rule.** State how inner validation selects settings, how later outer folds estimate development performance, and when the reused 2024–2025 period may be reported. Reserve a genuinely later or prospective period for stronger final assessment. **Done when:** phase 5 can compare models without changing folds, metrics, or selection rules after seeing results.

**Exit evidence:** Reproducible fold definitions, leakage tests, a bounded experiment list, and a documented final evaluation rule. Completed in `src/model_training/chronological_evaluation_protocol.py`; the pre-rename report is preserved at `reports/model_evaluation/baseline_comparison/v1/pre_refactor_evidence/chronological_evaluation_protocol.json`. The full review is in `decision.md`.

## Phase 5 — Compare simple models fairly

Follow the frozen Phase 4 protocol at `reports/model_evaluation/baseline_comparison/v1/refactored_evidence/chronological_evaluation_protocol.json` using the current model-input dataset and its hash. Pre-rename Phase 4–5 evidence is retained under `reports/model_evaluation/baseline_comparison/v1/pre_refactor_evidence/`. Save the existing experiment's generated results under `reports/model_evaluation/baseline_comparison/v1/refactored_evidence/`; commit the reproducible code and a concise evaluator-facing report, not large generated tables. Compare models only on matched rows, dates, feature groups and fold-specific labels. Never describe the class rank score as an expected return.

**2026-10-26 path migration:** The same v1 experiment was regenerated after replacing obsolete `reports/generated/` paths. Evidence from immediately before that migration remains under `reports/model_evaluation/baseline_comparison/v1/pre_path_reorganization_evidence/`. The regenerated protocol SHA-256 is `048d82ce2ed0bedde60bd5f6215303fa86ebdab31aae5b5c330f0947372859ff`; predictions, fold selections, metrics, decisions, tables, and figures match the preserved evidence.

### Establish fair baselines

- [x] **5.1 Verify the frozen inputs.** Check dataset and protocol hashes, fold dates, feature allowlist, task eligibility, and fold-specific risk boundaries before fitting. **Done when:** the run stops on any mismatch and records the exact input versions.
- [x] **5.2 Measure simple baselines.** For return, score the training-class prior and 20-day momentum ordering. For risk, score the training-class prior and trailing volatility converted using that fold's training cutoffs. Keep numerical Ridge and other saved results clearly labeled as prior benchmarks unless rerun on matched phase 4 rows. **Done when:** every candidate will be compared against a baseline on the same eligible observations.
- [x] **5.3 Define matched feature sets.** Compare the four frozen phase 4 groups cumulatively and keep the same feature rows per fold within each comparison. Report coverage separately if a model legitimately needs fewer rows. **Done when:** the feature matrix is selected only from the allowlist and group definitions match the protocol.

### Fit and evaluate return models

- [x] **5.4 Fit the return prior and Logistic Regression.** Train on outer training dates, select any of the three recorded `C` values using that fold's inner validation only, then score the outer block once. Save class probabilities and rank `P(Higher)-P(Lower)`. **Done when:** all four outer folds have predictions and fitting logs identify only permitted training dates.
- [x] **5.5 Fit HistGradientBoosting for return.** Use the recorded three `max_leaf_nodes` values and fixed tree settings; select on inner validation and evaluate on outer dates. Compare same-date Spearman rank correlation with momentum and the training prior. **Done when:** each model has matched out-of-fold predictions and no probability or score is described as a return percentage.
- [x] **5.6 Review return results.** Report fold-level and mean Spearman, macro F1, per-class precision/recall, ordinal error, confusion matrix, and same-date top-10 research diagnostics against momentum. **Done when:** the selected return approach is supported across folds or the benchmark remains selected with the failure recorded.

### Fit and evaluate risk models

- [x] **5.7 Fit the risk prior and Logistic Regression.** Use fold-specific risk classes from phase 4; tune only the recorded `C` values on inner validation. Score macro F1 and probability metrics on the outer block. **Done when:** stored predictions use that fold's fixed cutoffs and no outer outcomes affect training or tuning.
- [x] **5.8 Fit HistGradientBoosting for risk.** Use the recorded tree settings and inner-only selection. Compare with the class prior and trailing-volatility baseline on identical rows. **Done when:** four fold predictions and class-boundary provenance are saved.
- [x] **5.9 Review risk errors.** Report macro F1, per-class precision/recall, confusion matrix, ordinal error, log-loss/Brier score when probabilities are valid, and High outcomes predicted Low. Include numerical volatility MAE/RMSE/R² only as secondary diagnostics. **Done when:** severe risk misses and fold variation are visible beside the average score.

### Prepare evaluator-facing evidence

- [x] **5.10 Produce the evaluator notebook and results package.** Create one presentation notebook that loads the frozen dataset and protocol, calls reusable functions from `src/` for fitting/scoring, and displays the research question, data/fold summary, model comparisons, fold metrics, confusion matrices, limitations, and selected model rationale. Save concise result tables and plots under the ignored `reports/model_evaluation/`; include hashes, environment and run instructions. Keep model logic in tested modules instead of copying it into notebook cells. **Done when:** restart-and-run-all reproduces the tables and plots from the recorded inputs, and an evaluator can see fold variation and failure cases beside averages.
- [x] **5.11 Freeze the Phase 5 conclusion.** Select a candidate only when it improves the predeclared primary metric across folds without unacceptable secondary failures; otherwise retain the simple benchmark. Keep the reused 2024–2025 period out of selection, and state that overlapping 20-session outcomes limit row-wise independence. **Done when:** `decision.md` records evidence, uncertainty and the next step; no claim of an untouched test or trading performance is made.

**2026-10-24 phase exit:** All Phase 5 steps are reviewed. No return approach is selected. HistGradientBoosting advances only as a risk research candidate; acceptance of High-risk errors and independent forward evaluation remain open. See `decision.md` for the frozen evidence and next gate.

Random Forest, ordinal models and listwise ranking are later challengers only if the baseline comparison identifies a specific unresolved problem. Any ranker must group by date and its raw score is not a calibrated percentage return.

**Exit evidence:** A reproducible, evaluator-ready report with fold-level return and risk comparisons, baselines, uncertainty and limitations; an evidence-based candidate choice or a documented decision to keep a benchmark. No model is selected from a single fold or reused test period.

## Phase 6 — Improve features in small groups

**Current authoritative status (2026-11-23):** The student completed the five
exact-lineage continuation comparisons and both controlled expansion groups.
The evidence has been reviewed and Phase 6 is frozen in
`configs/phase6_feature_freeze_v2.json`, with the conclusion in the canonical
`docs/PHASE6.md`. Cross-sectional relative strength is
retained for return; it is rejected for risk. The SPY regime group is
inconclusive for both tasks and is not promoted. Phase 7 may now begin using
only the frozen candidates and declared baselines. Earlier `phase6_recovery_v1`
descriptions and the v1 freeze remain historical evidence from the friend's
separately rebuilt dataset; they do not control current decisions.

**Historical recovery context:** the completed
`phase6_recovery_v1` evidence below remains historical evidence from a
separately rebuilt dataset. The exact-lineage continuation has now superseded
it for current decisions. The older per-step recovery descriptions and hashes
are retained below for audit history and must not be mistaken for continuation
results. See `docs/PHASE6.md` for the completed rerun and expansion evidence.

Use the frozen Phase 4 chronological folds and Phase 5 baselines. Run return
and risk ablations separately because the two tasks may need different
features. Within each comparison, keep the model, tuning budget, eligible
rows, dates, fold-specific labels, and evaluation code fixed; fit all
preprocessing on training rows only. A step advances only after its generated
evidence is reviewed for leakage, row matching, coverage, fold variation, and
the predeclared primary and secondary metrics. A failed or inconclusive group
is recorded rather than silently combined with later groups.

### Freeze the ablation contract

- [x] **6.1 Reconfirm inputs and research questions.** Verify the current model-input dataset and Phase 4 protocol hashes, the four development folds, the Phase 5 return/risk conclusions, feature allowlist, baselines, and task eligibility. State the exact question for each task: whether a feature group improves return ordering or risk classification on matched outer-fold rows. **Done when:** a mismatch stops the run and the ablation report records all input identities and hypotheses.

  **Completed evidence:** The student generated
  `reports/model_evaluation/feature_ablation/v1/ablation_contract.json`; it
  reports `verified`, four folds, and 14 allowlisted features. Its SHA-256 is
  `9045d719c65119b3aecd911c4d1f3a546411bb42f1c71d15560d14fbe00ece91`.

- [x] **6.2 Inventory candidate features and availability.** Map every existing feature to momentum, volatility, downside/trend, market-relative, volume, or eligible fundamentals. Document formula, lookback, earliest usable date, missingness, and information-availability rule; reject targets, identifiers, future columns, and unapproved features.

  **Completed 2026-11-20 — separately versioned recovery evidence:** The old,
  Git-ignored generated package used by the earlier Phase 5 work was unavailable
  locally. It was not silently substituted. Instead, a new market-only Phase 3
  dataset was rebuilt from the preserved verified Alpaca source, and its Phase 4
  chronological protocol was independently rebuilt and checked before the
  inventory ran. The resulting dataset is
  `data/processed/model_inputs/phase6_recovery_v1/market_features_and_labels.csv`
  (SHA-256 `3373211ab40f218413818575e8ec04654e76c12feeedb7e148e0c02cc98a5c0f`).
  The protocol is `reports/model_evaluation/phase6_recovery_v1/chronological_evaluation_protocol.json`
  (SHA-256 `764f988c93b537a18d7584c5847b7d8a1e588356a29c894bc5443992d2901c60`).

  `reports/model_evaluation/phase6_recovery_v1/feature_inventory.json` and
  `.csv` record all 56 dataset columns. Fourteen approved market candidates are
  grouped as: 3 momentum, 2 volatility, 5 downside/trend, 3 market-relative
  (including SPY), and 1 volume. The other 42 columns have an explicit exclusion
  reason. No fundamental feature is approved: the SEC point-in-time gate in
  Steps 6.10–6.11 has not passed. The inventory was rerun and reproduced with
  identical file hashes. This completes the availability inventory only; it does
  not recreate missing old Phase 5 model-comparison reports or select a model.
- [x] **6.3 Build and validate the ablation runner.** Extend reusable code under `src/` to evaluate one group at a time and in predeclared combinations. Require identical row keys for market groups, report any unavoidable coverage change, fit/tune inside each fold only, and refuse overwritten or incompatible artifacts.

  **Prepared for student execution:** `src/model_training/feature_ablation/ablation_runner.py`
  provides one experiment per call, using the frozen inner/outer roles and
  recorded hyperparameter budgets. Its plan includes single groups, cumulative
  additions, and leave-one-group-out references. Because the old Git-ignored
  Phase 3–5 package is unavailable, the recovery validation uses the separately
  named Phase 6.2 dataset and protocol. Run
  `notebooks/phase6_recovery_validation.ipynb`; it writes the no-fit plan to
  `reports/model_evaluation/phase6_recovery_v1/runner_validation.json`.
  The focused checks are in `tests/test_ablation_runner.py`. This validation
  checks 14 planned comparisons, matched-row rules, allowlisting, time order,
  and output provenance. It does **not** recreate Phase 5 comparison results,
  fit a model, or claim that any feature helps.

  **Completed 2026-11-21:** The student ran the notebook successfully. Its local
  `runner_validation.json` reports `validated`, 14 planned comparisons, return
  and risk tasks, both predeclared estimators, and `model_fitting_performed:
  false`. The report SHA-256 is
  `6b73ce25cf9a7362fe850f5a8aa4aad32b947175deb5268405c97b3c1418e27`.
  The focused runner checks also passed (8 tests). The runner is ready for the
  controlled group experiments in Steps 6.4–6.8; it has not produced a feature
  performance or accuracy result.

### Evaluate market feature groups

- [x] **6.4 Evaluate momentum features.** Test the approved trailing momentum columns against the task baseline and a feature-excluded reference while holding all other experimental choices fixed. **Done when:** return and risk fold metrics, coverage, uncertainty, and failure cases are reviewed and the group is marked retain, reject, or inconclusive per task.

  **Prepared for student execution:** `notebooks/phase6_momentum_ablation.ipynb`
  runs one paired, predeclared comparison using the verified Phase 6.2 recovery
  inputs: all 14 allowed market columns versus the same 11 non-momentum columns.
  It uses HistGradientBoosting, the recorded inner-only tuning budget, and the
  same four chronological folds for both return and risk. It writes a new-only
  local package under
  `reports/model_evaluation/phase6_recovery_v1/momentum_ablation/`. The rule is
  fixed before results: retain requires a positive mean primary-metric
  difference and improvement in at least three of four folds; reject requires a
  nonpositive mean and at least three nonpositive folds; otherwise the outcome
  is inconclusive. For risk, a primary gain is not retained if High-risk recall
  falls or High outcomes predicted Low increase.

  **Completed 2026-11-22:** The student ran the notebook successfully. Return
  rejects momentum: the mean same-date rank-correlation difference was
  `-0.00621`, and momentum helped in only one of four folds. Risk is
  inconclusive: its mean macro-F1 difference was `+0.00418`, with two improving
  and two worsening folds. Its safety checks improved (mean High-risk recall
  difference `+0.01085`; 100 fewer High-predicted-Low errors), but the gain was
  not stable enough to retain the group. The matched row keys and coverage were
  identical in every pair. Local evidence is
  `reports/model_evaluation/phase6_recovery_v1/momentum_ablation/`; the summary
  SHA-256 is `74062c9f29bec20b553a15d63d4e7ebe6e224541c61555f64af072bc5f46b8347`.
- [x] **6.5 Evaluate volatility features.** Repeat the controlled comparison for trailing volatility features, preserving fold-specific risk cutoffs and keeping future realized volatility out of the inputs. **Done when:** risk underestimation errors, return ordering, fold variation, and the keep/reject decision are recorded.

  **Prepared for student execution:** `notebooks/phase6_volatility_ablation.ipynb`
  compares all 14 approved market columns with the same 12 columns excluding
  `volatility_20d` and `volatility_60d`. It uses HistGradientBoosting, the
  saved inner-only tuning budget, and the same four chronological folds for
  both return and risk. The later future-volatility label remains an outcome,
  not an input. The run writes a new-only local package under
  `reports/model_evaluation/phase6_recovery_v1/volatility_ablation/`.

  The result rule is fixed before fitting: retain requires a positive mean
  primary-metric difference and improvement in at least three of four folds;
  reject requires a nonpositive mean and at least three nonpositive folds;
  otherwise mark it inconclusive. For risk, a primary gain is not retained if
  High-risk recall falls or the total number of High outcomes predicted Low
  rises.

  **Completed 2026-11-22:** The student ran the notebook successfully. Return
  rejects volatility: removing it improved the mean ranking score from `0.00413`
  to `0.02037`, and volatility helped in only one of four folds. Risk retains
  volatility: it improved macro F1 in all four folds (mean difference `+0.02229`),
  raised mean High-risk recall by `0.00583`, and produced 529 fewer High outcomes
  predicted Low. Matched row keys and coverage were identical in every pair.
  Local evidence is `reports/model_evaluation/phase6_recovery_v1/volatility_ablation/`;
  the summary SHA-256 is `3d63089b35e627951da1c1f184f8284301651056309dd56d04ef1b6a6f3edc3b`.
- [x] **6.6 Evaluate downside and trend features.** Test return, moving-average ratio, downside-deviation, and trailing-drawdown inputs as an approved group; distinguish related features without treating their count as independent evidence. **Done when:** matched ablations and a per-task decision are reviewed.

  **Prepared for student execution:** `notebooks/phase6_downside_trend_ablation.ipynb`
  compares all 14 approved market columns with the same nine columns excluding
  the five related downside/trend inputs: `return_1d`, `downside_dev_20d`,
  `drawdown_from_peak_60d`, `price_to_sma20`, and `price_to_sma50`. It uses
  HistGradientBoosting, the saved inner-only tuning budget, and the same four
  chronological folds for both return and risk. The group is evaluated as one
  related set, not as five independent findings. It writes a new-only local
  package under
  `reports/model_evaluation/phase6_recovery_v1/downside_trend_ablation/`.

  The result rule is fixed before fitting: retain requires a positive mean
  primary-metric difference and improvement in at least three of four folds;
  reject requires a nonpositive mean and at least three nonpositive folds;
  otherwise mark it inconclusive. For risk, a primary gain is not retained if
  High-risk recall falls or the total number of High outcomes predicted Low
  rises.

  **Completed 2026-11-22:** The student ran the notebook successfully. Return
  is inconclusive: the mean ranking score rose only `+0.00156`, with two
  improving and two worsening folds. Risk retains the related downside/trend
  group: it improved macro F1 in three of four folds (mean difference `+0.00396`),
  raised mean High-risk recall by `0.01407`, and produced 187 fewer High outcomes
  predicted Low. Matched row keys and coverage were identical in every pair.
  Local evidence is `reports/model_evaluation/phase6_recovery_v1/downside_trend_ablation/`;
  the summary SHA-256 is `95828b67118708311f46e10b9653335e57c951b3849dc5c56648d9782cf6ab95`.
- [x] **6.7 Evaluate market-relative features.** Test SPY momentum, excess momentum, and trailing beta only after confirming SPY values are available on or before each stock date. **Done:** daily alignment was verified with no missing SPY-based feature values in any checked fold row. Return **retains** the group: mean same-date rank-correlation increased by `+0.01227` and improved in 3 of 4 folds. Risk **rejects** it: macro F1 fell by `-0.00475` on average, helped in only 1 of 4 folds, mean High-risk recall fell by `0.02094`, and there were 234 more High-risk outcomes predicted Low. Exact intraday availability cannot be proven because `bar_available_at` is blank; this remains a documented limitation.

  **Prepared for student execution:** `notebooks/phase6_market_relative_ablation.ipynb`
  first checks that `spy_momentum_20d`, `excess_momentum_20d`, and
  `market_beta_60d` are present on every task/fold row. It then compares all 14
  approved market columns with the same 11 columns excluding this SPY-based
  group. The dataset decision time is after the daily session closes. Exact
  intraday source arrival cannot be proven because `bar_available_at` is blank
  in every source row; this limitation is written in the output instead of
  hidden. The run uses HistGradientBoosting, the saved inner-only tuning budget,
  and the same four chronological folds for both tasks. It writes a new-only
  local package under
  `reports/model_evaluation/phase6_recovery_v1/market_relative_ablation/`.

  The result rule is fixed before fitting: retain requires a positive mean
  primary-metric difference and improvement in at least three of four folds;
  reject requires a nonpositive mean and at least three nonpositive folds;
  otherwise mark it inconclusive. For risk, a primary gain is not retained if
  High-risk recall falls or the total number of High outcomes predicted Low
  rises. This is prepared code, not completed evidence, until the student runs
  and reviews the notebook.
- [x] **6.8 Evaluate volume features.** The student-run comparison tested all 14 market features against the same set without `volume_ratio_20d`. **Return retains volume:** mean ranking improved by `+0.00192` and it helped in 3 of 4 folds. **Risk retains volume:** macro F1 improved by `+0.00137` in all 4 folds; High-risk recall improved by `0.00339`; and there were 55 fewer serious High-risk outcomes predicted Low. The ratio is current daily volume divided by its own 20-day average. The collected historical volume is from Alpaca's IEX feed, not consolidated SIP market volume, so no result may claim full-market volume coverage. Local summary: `reports/model_evaluation/phase6_recovery_v1/volume_ablation/volume_ablation_summary.json`, SHA-256 `085723ff7a1305030d1d35745f52c1f384e65470e7ecf9df4d19bbac76cf21cf`.
- [x] **6.9 Review limited new market features.** The student completed both
  predeclared comparisons on identical rows across all four chronological
  folds. Cross-sectional relative strength is retained for return: mean daily
  Spearman improved by `+0.00760` and 3 of 4 folds improved. It is rejected for
  risk: macro F1 changed by `-0.00117`, only one fold improved, and serious
  High-to-Low errors increased by 29. The SPY market-regime group is
  inconclusive for return (`+0.00981`, 2 of 4 folds) and risk (`-0.00667`, 2 of
  4 folds); it is not promoted. The expanded dataset, metadata, protocol, and
  two summaries reproduce the frozen identities recorded in the v2 freeze.
  See `docs/PHASE6.md`.

### Gate and evaluate fundamentals

- [x] **6.10 Apply the SEC readiness gate.** **Gate result: not passed; no fundamental column is approved for Phase 6 training or Step 6.11.** The versioned SEC snapshot required by the earlier point-in-time review (`20261009T110657727507Z`) and its local audit reports are absent from this checkout. The available `data/raw/sec/` folder contains Company Facts files but not the matching full submissions files and immutable manifest needed to reproduce a complete 50-company provenance check. Existing reviewed evidence also leaves AAPL excluded because of SEC checksum mismatch and leaves historical issuer identity and as-filed historical-vintage verification false. Assets, cash, and same-filing cash-to-assets remain research-only; filing age has no approved, versioned feature definition. Debt, revenue growth, profit margin, and historical market capitalization remain excluded because their concepts, period meanings, or historical inputs are not defensible. The frozen Phase 6 dataset has 14 market features and no fundamental fields; its existing safeguard rejects any fundamental field before the gate. **Done:** `decision.md` records the exact no-columns-approved decision and the retry requirements.
- [x] **6.11 Compare market-only with market-plus-fundamentals.** **Blocked by Step 6.10; no comparison was run.** The approved fundamental feature list is empty, so there is no defensible market-plus-fundamentals dataset to compare with the 14-feature market-only dataset. Creating a second dataset by filling missing SEC values, using current values for historical dates, or treating research-only values as verified would be invalid. The market-only Phase 6 results remain the baseline. A future rerun requires Step 6.10 to pass first; then it must use identical ticker/date rows, report coverage loss and missingness, respect the next-session-after-filing rule, and fit every missing-value decision using training data only. **Done:** the blocked comparison and its required retry conditions are recorded without fabricating performance numbers.

### Freeze the Phase 6 conclusion

- [x] **6.12 Select task-specific feature sets and publish the ablation report.**
  The exact-lineage freeze is `configs/phase6_feature_freeze_v2.json` and the
  evaluator report is `docs/PHASE6.md`. Return advances with
  the exactly tested 17-feature candidate: the original 14 features plus the
  three retained peer-rank features. Risk advances with the seven-feature
  minimal candidate assembled from retained volatility and downside/trend
  groups; this exact combination was not refit in Phase 6 and must be compared
  with the original 14-feature risk candidate in Phase 7. Inconclusive groups
  are excluded without being described as harmful. SEC features remain
  excluded while Step 6.10 is blocked. The recovery-based v1 freeze and report
  remain historical evidence only.

**Exit evidence:** A reproducible ablation report showing each group's
incremental contribution, fold variation, matched-row coverage, leakage
checks, and task-specific retain/reject/inconclusive decision. Any fundamental
comparison also reports point-in-time provenance and coverage loss. No Phase 6
result is presented as untouched-test, portfolio, or trading evidence.

## Phase 7 — Tune the strongest candidates within a fixed budget

**Complete:** The frozen experiment was executed through the eight student-run
notebooks under the predeclared Phase 7 contract. The final report is
`docs/PHASE7_REPORT.md`. Neither learned return candidate passed every declared
benchmark and consistency requirement, so return retains the `momentum_20d`
benchmark. Neither learned risk candidate passed every declared benchmark,
consistency, and safety requirement, so risk retains the training-cutoff-based
`volatility_20d` benchmark. These are development decisions, not untouched-test,
portfolio, or trading results.

- [x] **7.1 Validate the handoff without fitting.** Verify source commit,
  artifact hashes, schema, rows, eligibility, features, folds, and v2 freeze.
- [x] **7.2 Freeze the experiment contract without fitting.** Record candidates,
  comparators, estimator families, parameter grids, metrics, risk guardrails,
  benchmarks, tie rules, and decision rules before results exist.
- [x] **7.3 Validate the runner without fitting.** Test allowlists, matched rows,
  purging, training-only preprocessing and risk cutoffs, inner-only tuning,
  disabled early stopping, provenance, and overwrite refusal.
- [x] **7.4 Tune/evaluate return Logistic Regression.** Compare the original 14
  features and frozen 17-feature candidate on identical rows; retain the
  momentum benchmark.
- [x] **7.5 Tune/evaluate return HistGradientBoosting.** Use only the three
  frozen leaf-node settings and fixed tree configuration.
- [x] **7.6 Review the return choice without new fitting.** Compare folds,
  feature sets, estimators, and momentum; retain a benchmark if learned gains
  are inconsistent.
- [x] **7.7 Tune/evaluate risk Logistic Regression.** Compare the original 14
  features with the frozen seven-feature candidate using fold-training risk
  cutoffs.
- [x] **7.8 Tune/evaluate risk HistGradientBoosting.** Preserve fold-level macro
  F1, High-risk recall, High-to-Low errors, probability metrics, and confusion
  matrices.
- [x] **7.9 Review the risk choice without new fitting.** Compare learned
  candidates, the 14-feature comparator, and trailing-volatility benchmark;
  do not accept a primary gain that hides unsafe High-risk errors.
- [x] **7.10 Publish the Phase 7 conclusion without extra search.** Freeze exact
  features, estimator, hyperparameters, evidence identities, limitations, and
  the Phase 8 gate.

Twenty-day future windows overlap, so daily rows are not independent trials.
These folds remain development evidence, not a fresh holdout.

**Exit evidence:** A documented risk candidate and return candidate, including a reason to retain a simple benchmark if learned alternatives fail to improve reliably.

## Phase 8 — Evaluate on a reserved later period

Phase 8 must evaluate the frozen Phase 7 decisions on a genuinely later period
whose outcomes have not already influenced model or benchmark selection. The
exact dates cannot be chosen silently: first verify available coverage and
record the reserved period before inspecting its outcomes. The previously
viewed 2024–2025 period is not eligible as an untouched test.

- [x] **8.1 Verify that an eligible later period exists without inspecting its
  outcomes.** **Complete:**
  reserve 2026-01-02 through 2026-09-30. Collect separate supporting prices
  from 2025-10-01 through 2026-10-28 for trailing-history continuity and the
  final 20-session label window. The frozen collection contract is
  `configs/phase8_market_data_collection_v1.json`; student instructions are in
  `docs/phase8/DATA_COLLECTION.md`. The snapshot passed date, symbol,
  active-company, and label-support checks, and
  the separate `configs/phase8_cleaning_v1.json` workflow must pass OHLC,
  volume, finite-value, duplicate, calendar, overlap-continuity, and hash-freeze
  gates without inspecting outcomes. Raw acquisition, cleaning, overlap review,
  and acceptance passed. The accepted clean CSV SHA-256 is
  `136ac09eee24f4e1c9a378f64fbc2ebf0009da229cf49207d1f5901f0ad5d7a8`.
- [x] **8.2 Freeze the Phase 8 evaluation contract before fitting or scoring.**
  **Complete:** `configs/phase8_evaluation_contract_v1.json` freezes the exact
  training and evaluation dates, target-window purge, row eligibility, Phase 7
  benchmark selections, final training-only risk cutoffs, applicable metrics,
  safety checks, identities, and failure rules. The evaluator summary is
  `docs/phase8/EVALUATION_CONTRACT.md`. No Phase 8 feature, label, fit, or score
  was produced while freezing the contract.
- [x] **8.3 Create and validate the reserved-period dataset.** Reuse the frozen
  feature and label definitions, confirm chronological ordering and required
  history, exclude unavailable future labels, and save dataset/code identities.
  Do not introduce SEC predictors or new market features. **Prepared for student
  execution:** `src/model_training/phase8/build_reserved_dataset.py` creates the
  original 14 market features and frozen labels under the separate
  `data/processed/phase8_model_inputs/phase8_reserved_evaluation_v1/` namespace.
  Run instructions and expected evidence are in
  `docs/phase8/DATASET_AND_NOTEBOOK_RUNBOOK.md`. **Complete:** the validated dataset contains
  9,350 rows, 50 companies, and 187 sessions from 2026-01-02 through
  2026-09-30; both tasks have 9,350 eligible rows, the final target ends on
  2026-10-28, and the dataset SHA-256 is
  `389aedcf19eca331c7eed048229deadc5c649c4def8c727c4bf0c8edb3b5a411`.
  Outcomes are materialized but remain unscored.
- [x] **8.4 Validate the final evaluation runner without examining results.**
  Test schema and feature allowlists, training/reserved separation,
  target-window purging, training-only preprocessing and cutoffs,
  deterministic behavior, provenance, and overwrite refusal. **Prepared for
  student execution:** the real dataset audit in
  `src/model_training/phase8/validate_runner.py` excludes reserved outcome
  columns, while metric functions are tested only with synthetic fixtures. The
  command and required no-score evidence are documented in
  `docs/phase8/DATASET_AND_NOTEBOOK_RUNBOOK.md`. **Complete:**
  `reports/model_evaluation/phase8_reserved_evaluation_v1/runner_validation.json`
  passed schema, allowlist, chronology, purge, training-only cutoff,
  determinism, provenance, and overwrite checks. Its runner and validator hashes
  match the current code; no reserved outcome value was read, no reserved-period
  metric was calculated, and no evaluation output was created.
- [x] **8.5 Fit the frozen return and risk selections once.** Use only rows
  available before the reserved period. Preserve the Phase 7 benchmark logic;
  do not reopen feature, model, or hyperparameter search. **Complete as a
  documented no-fit step:** Phase 7 retained deterministic simple benchmarks,
  so no estimator, scaler, calibration object, or model artifact is fitted.
  `configs/phase8_procedure_freeze_v1.json` freezes `momentum_20d` for return
  and `volatility_20d` with the two Step 8.2 training-only cutoffs for risk. Its
  identities reproduce the Step 8.4 runner gate, the frozen contract, and the
  unscored reserved dataset without reading reserved outcomes or reopening
  selection.
- [x] **8.6 Evaluate once on the reserved later period.** Produce all
  predeclared return and risk metrics, fold-independent row counts, class
  distributions, confusion matrices where applicable, and risk-safety errors.
  Preserve failures and unexpected results. **Complete:** the student executed
  `notebooks/phase8_one_time_evaluation.ipynb` once and copied the result to
  `reports/model_evaluation/phase8_reserved_evaluation_v1/one_time_evaluation.json`.
  Verification found 187 sessions, 50 companies per session, and 9,350 eligible
  rows with no exclusions. All predeclared return and risk fields are present;
  the daily, class-count, support, safety-error, and confusion-matrix totals are
  internally consistent. The frozen artifact identities match, no model was
  fitted, and model selection was not reopened. The recorded results are mean
  daily Spearman `0.013061481277002776`, mean top-10-minus-universe return
  `0.01468055223257987`, and risk macro F1 `0.5536780089009589`. Result SHA-256:
  `8d967ae09b73053a9742072f713a9f1ff94ed8045f4344b005a3c7c05af81896`.
  These values are recorded without interpretation; comparison belongs to Step
  8.7.
- [x] **8.7 Review the result without tuning.** Compare the genuinely unseen
  evidence with Phase 7 development evidence, clearly separating it from the
  reused 2024–2025 period. If coverage is inadequate or a change is proposed,
  record the limitation and reserve a different future period for that changed
  approach. **Complete:** the student ran
  `notebooks/phase8_step_8_7_review.ipynb`; the downloaded JSON and Markdown
  reports are under `reports/model_evaluation/phase8_reserved_evaluation_v1/`.
  All four input hashes and primary comparisons were checked against the
  source evidence. Reserved return Spearman is `0.013061481277002776` versus
  the Phase 7 development-fold mean `0.0005774563696639388`; reserved risk
  macro F1 is `0.5536780089009589` versus `0.5325990982925246`. The return
  signal is small, and Low-risk recall is `0.3944672131147541`. No tuning,
  fitting, selection change, or post-hoc threshold was reported. Review JSON
  SHA-256: `96cbb69d1090de28246313c88db8ab1bbc04d5f5e31a24ff5e09b8a1b83d635f`.
- [x] **8.8 Publish and freeze the Phase 8 conclusion.** Record the final
  dataset, code, contract, and output hashes; the selected benchmark behavior;
  limitations; and the evidence-based gate for Phase 9. Do not claim portfolio
  performance, trading performance, or general market validity. **Complete:**
  `docs/phase8/FINAL_CONCLUSION.md`
  records the reviewed results, SHA-256 manifest, limitations, and the Phase 9
  inference gate. Both retained procedures are deterministic simple benchmarks;
  there is no fitted model artifact or probability output to package.

**Exit evidence:** A final research comparison with dataset/code identifiers and limitations. Do not claim an untouched test result from the previously viewed period.

## Phase 9 — Experiment, fit, package, and verify AI predictors

Complete one step at a time. Each step has a separate output and can be checked
without running later steps. Phase 8 selected deterministic benchmarks, not
fitted estimators. The Kronos smoke test and development comparison are
exploratory work and do not change that selection. Do not call a benchmark a
trained model or treat its score as a return percentage.

Phase 9.1 records the team's later choice to investigate learned candidates.
Preserve the Phase 7/8 procedures, datasets, frozen contracts, and reports as
historical evidence. All new experiments and fitted artifacts use new versioned
paths. A changed model does not inherit the Phase 8 reserved evaluation score.

- [x] **9.1 Resolve the predictor handoff.** Review the frozen Phase 8
  selections and any subsequently completed development experiment. Record
  which return and risk procedures may enter Phase 9, whether the first
  user-facing release requires trained models and class probabilities, and
  which requirements remain unmet. If a new learned procedure is proposed,
  document its separate selection and evaluation status before packaging it.
  **Output:** a dated, versioned handoff decision linked from this roadmap.
  **Done when:** both tasks have named procedures and no missing approval is
  hidden by the packaging plan. This gate requires an explicit team decision.
  **Complete:** the team explicitly excluded the simple `momentum_20d` and
  `volatility_20d` procedures from Phase 9 prediction and directed it to use
  the best learned candidates from the completed comparisons. The
  [v1 predictor handoff](phase9/PREDICTOR_HANDOFF_V1.md) names the 17-feature
  Logistic Regression return candidate and the 7-feature HistGradientBoosting
  risk candidate. It preserves their failed promotion safeguards and records
  that final training-only hyperparameter selection, fitting, artifacts, and
  model-specific evaluation evidence are still required before packaging.
- [ ] **9.2 Freeze the inference contract.** For each selected procedure,
  specify required input fields and order, permitted tickers, minimum history,
  after-close prediction time, horizon, class definitions, return ranking
  semantics, risk cutoffs, missing-value behavior, and whether probabilities
  exist. **Output:** a versioned contract in `configs/` and a readable summary
  in `docs/`. **Done when:** sample valid and invalid requests have unambiguous
  expected outputs and errors. **Precondition review:** the
  [distribution and leakage audit](phase9/PRE_9_2_LEAKAGE_AND_DISTRIBUTION_AUDIT_V1.md)
  confirms chronological nested folds, target-window purging, training-only
  preprocessing/cutoffs, and inner-only tuning. It also requires the contract
  to address repeated-development overfitting, final-fit ambiguity, and the
  absence of an untouched evaluation for the selected AI candidates.
  **Specification established:** [v1 contract](../configs/phase9_inference_contract_v1.json)
  and [readable explanation](phase9/INFERENCE_CONTRACT_V1.md) fix model inputs,
  output semantics, and rejection rules. The step remains open until final-fit
  dates are frozen and the Phase 6 identity mismatch is resolved.
- [x] **9.2a Freeze the new experiment protocol.** Investigate the Step 9.3
  feature-freeze hash mismatch and record its cause without changing frozen
  evidence. Identify the exact source dataset hash, eligible dates, 20-session
  purges, chronological tuning, calibration, early-stopping, and scoring blocks.
  Predeclare a bounded grid and feature variants for Logistic Regression
  (standardization, `C`, class weighting, redundant-feature ablation,
  cross-sectional normalization, probability calibration) and
  HistGradientBoosting (learning rate, iterations, leaves, minimum leaf size,
  L2, feature ablation, controlled early stopping). Define return ranking and
  probability metrics, risk macro F1 and High-risk safety checks, and a rule
  for selecting or rejecting changes. **Output:** a new versioned experiment
  contract under `configs/` with a readable runbook. **Done when:** no outcome
  in a scoring block can influence an earlier fit, calibration, stop, or
  parameter choice; the experiment contract is frozen before execution.
  **Complete:** [experiment protocol](../configs/phase9_experiment_protocol_v1.json)
  and [runbook](phase9/EXPERIMENT_RUNBOOK_V1.md) declare bounded one-factor
  comparisons, purged chronological roles, metrics, safety and selection gates,
  and new-only output paths. Git and worktree copies of the Phase 6 freeze
  agree with each other but differ from Phase 7's recorded hash; the cause is
  not recoverable from reachable Git history. Preserve and disclose that
  discrepancy rather than rewriting earlier evidence.
- [x] **9.2b Run the student-led comparison.** Use a Local/Colab portable
  notebook as the entry point; put reusable, tested fitting and scoring logic
  in `src/`. Compare each declared option to the exact Phase 7 candidate on
  matched development rows. Keep tuning, calibration, early stopping, and
  outer scoring in their frozen chronological roles. Save fold predictions,
  metrics, parameters, hashes, and failures under a new versioned
  `reports/model_evaluation/` path. Do not overwrite prior reports or call the
  viewed 2026 period an untouched test. **Done when:** the student has run the
  notebook and reviewed results for every declared candidate and fold.
  **Implementation prepared:** `notebooks/phase9_tuning_comparison.ipynb`
  calls `src/model_training/phase9_experiment.py` and writes only to the new
  `phase9_tuning_v1` report path. **Student run received and reviewed:** the
  [result review](phase9/STEP_9_2B_RESULT_REVIEW_V1.md) records the ZIP hash,
  all factor-level metrics and the environment/protocol limitations. No change
  met the three-of-four-fold promotion gate. The small risk-baseline difference
  does not change selection; the early-stopping variant is excluded because its
  implementation differed from the declared protocol. Preserve the student's
  original ZIP as evidence.
- [x] **9.2c Select and fit the final candidates.** Review all fold results,
  including return consistency, class probabilities, risk High recall, and
  High-to-Low errors. Record an evidence-based choice even if no experiment
  improves the Phase 7 learned candidates. Freeze final fit dates and the
  training-only parameter selection rule; use a student-run notebook to fit
  the chosen estimators and save preprocessing, cutoffs, class/feature order,
  dependencies, and artifact hashes to new versioned locations. Record
  development-only status unless a new untouched period is available.
  **Done when:** both trained AI artifacts have complete provenance; no simple
  benchmark is substituted for a missing artifact. **Current status:** the
  [selection-readiness review](phase9/STEP_9_2C_SELECTION_READINESS_V1.md)
  selects the two Phase 7 AI candidate families and excludes the
  misimplemented early-stopping diagnostic. The risk-baseline difference is
  documented as an environment-sensitive reproducibility limitation, not a
  selection blocker. **Prepared for student run:**
  `configs/phase9_final_fit_v1.json` freezes fold 4 inner validation and the
  pre-2024-07-01 final-fit label cutoff; `notebooks/phase9_final_fit.ipynb`
  calls `src/model_training/phase9_final_fit.py` and saves two fitted AI
  models plus provenance at `reports/model_evaluation/phase9_final_fit_v1/`.
  **Student run reviewed:** the [result review](phase9/STEP_9_2C_RESULT_REVIEW_V1.md)
  verifies both model hashes, code and input identities, actual fitted
  estimators, training-only cutoffs, row-key hashes, date purges, eligibility,
  class counts, and zero reused-test rows. The result remains development-only.
  Codex did not refit the models. Repeat 9.3 before packaging.
- [x] **9.3 Verify the package inputs.** Check selected dataset, source-code,
  procedure or fitted-model, contract, and evaluation hashes against the
  handoff. Confirm that any fitted preprocessing or risk cutoffs came only
  from eligible training dates. **Output:** a no-fit validation report under
  `reports/model_evaluation/`. **Done when:** every identity matches or the
  package is stopped with a specific mismatch. **Complete with stopped
  status:** the no-fit validation report at
  `reports/model_evaluation/phase9_package_input_validation_v1/validation_report.json`
  records 6 passing and 6 failing checks (SHA-256
  `1c6a07b8d48d342605f47d3d79f32b6e07711a9b900b32eea4e7fd3ad27a3adb`).
  The dataset, metadata, chronological protocol, Phase 7 experiment contract,
  and both candidate reports match their expected identities. Packaging is
  stopped because Step 9.2, final fitted artifacts, training-only final-fit
  provenance, and selected-model evaluation identity are absent. In addition,
  `configs/phase6_feature_freeze_v2.json` currently hashes to
  `9f9999df278823f9d73b688439085a349d99c74ecd2eac377c0f72cde9c2b91a`,
  not the `312ec2...` identity recorded by the Phase 7 evidence. Investigate
  that mismatch without overwriting frozen evidence before packaging.
  **Repeat after 9.2a–9.2c:** write a new versioned no-fit report against the
  chosen contract and artifacts; retain this original stopped report.
  **Repeated:** the [v2 result review](phase9/STEP_9_3_REPEAT_V2.md) records
  20 passing, zero failing checks for the current market-only research inputs
  and fitted artifacts. It independently rechecked final row keys, purges,
  and training-only risk cutoffs. The historical Phase 6 freeze hash mismatch
  and unresolved source verification limits remain disclosed; v1 is preserved.
- [x] **9.4 Package the return procedure.** Save the return estimator and its
  fitted preprocessing after 9.2c and the repeated 9.3 validation pass.
  Record version, feature order,
  class order, training cutoff when applicable, and evaluation reference.
  **Output:** one versioned return package. **Done when:** it loads in a fresh
  Python process and produces the same result for a fixed fixture. **Done:**
  [package review](phase9/STEP_9_4_RETURN_PACKAGE_V1.md) records the exact
  copied model hash, full metadata, and fresh-process AAPL fixture check.
- [x] **9.5 Package the risk procedure.** Package the selected fitted AI risk
  estimator after 9.2c and the repeated 9.3 validation pass. Preserve its training-only class
  boundaries and explicit Low/Medium/High order. **Output:** one versioned risk
  package. **Done when:** a fresh process reproduces fixture risk classes,
  including exact cutoff ties. **Done:** the [package review](phase9/STEP_9_5_RISK_PACKAGE_V1.md)
  records the exact copied model hash, training-only boundaries, and fresh-process
  probability, predicted-class, and cutoff-tie checks.
- [x] **9.6 Implement historical feature reconstruction.** Given raw bars
  ending at date `t`, reproduce only the approved features available after
  that session's close. Reject insufficient history, stale bars, unknown
  tickers, duplicate dates, non-finite values, and unsupported inputs.
  **Output:** a focused inference function in `src/`. **Done when:** historical
  fixtures match the frozen modeling features and invalid fixtures fail clearly.
  **Done:** the [reconstruction review](phase9/STEP_9_6_FEATURE_RECONSTRUCTION_V1.md)
  records matching 2016, 2021, and 2024 historical dates and ten passing tests. The function
  requires a verified point-in-time ticker roster so omitted peers cannot
  silently change cross-sectional ranks; the later API must supply it.
- [x] **9.7 Verify prediction outputs.** Run both packages on fixed historical
  fixtures through the inference function. Check deterministic ranking,
  class mapping, version metadata, and probability totals only for a model
  that actually emits probabilities. **Output:** reproducibility and failure
  tests plus a compact validation report. **Done when:** every supported
  response is traceable to a package and no unavailable output is fabricated.
  **Done:** the [validation review](phase9/STEP_9_7_PREDICTION_VALIDATION_V1.md)
  records three deterministic historical fixtures, matching package
  probabilities, valid class/rank outputs, five passing tests, and a versioned
  no-fit report. No untouched predictive-performance claim is made.
- [x] **9.8 Expose the reviewed inference through FastAPI.** Implement the AI
  side in the small steps below. The
  [AI integration handoff](phase9/AI_INTEGRATION_HANDOFF_V1.md) defines the
  FastAPI work, while the
  [backend developer handoff](phase9/BACKEND_INTEGRATION_CONTRACT_V1.md)
  separately defines the Node work. Keep Shariah screening, portfolio
  construction, provider fetching, and backend persistence outside this route.

  - [x] **9.8.1 Freeze the HTTP constants and error envelope.** Define the
    accepted contract version `market-prediction-v1`, API-facing model aliases,
    validation status, internal path, and stable error-body fields/codes in one
    reusable API module. Do not rename the internal saved packages. **Output:**
    version/error constants and a short error-schema note. **Done when:** later
    route, schema, and tests import the same constants rather than repeating
    string literals. **Done:** the
    [HTTP constants and error-envelope note](phase9/STEP_9_8_1_HTTP_CONSTANTS_V1.md)
    records the shared constants, exact no-prediction error shape, and stable
    422/503 code mapping; focused tests keep the module aligned with the serving
    runtime contract.

  - [x] **9.8.2 Define strict request and response schemas.** Add Pydantic
    models for `universe`, stock bars, SPY benchmark returns, provenance,
    prediction rows, model aliases, and the complete request/response. Reject
    missing and unexpected fields and validate basic types, ISO dates, and the
    timezone-aware availability timestamp. **Output:** schema module only; no
    model call. **Done when:** one minimal shape test parses a structurally
    valid object and malformed shapes receive a 422-style validation result.
    **Done:** `src/api/phase9_schemas.py` defines strict nested request,
    response, and error models using the shared HTTP constants. Focused
    schema, contract, and health checks pass (20 tests), including a test-only
    FastAPI route returning 422 for malformed input. Panel eligibility and
    provenance checks remain Steps 9.8.3 and 9.8.4.

  - [x] **9.8.3 Validate the universe and stock panel.** Add pure validation for
    a nonempty universe version, 45–50 unique supported tickers, unique
    ticker/session keys, finite positive adjusted closes, finite nonnegative
    volumes, matching decision-date tickers, and complete history. Preserve the
    existing XNYS and 61-session checks as the final reconstruction guard.
    **Output:** focused validator and unit tests. **Done when:** valid rows pass
    without mutation and missing peers, duplicates, gaps, and invalid values
    fail with stable codes. **Done:**
    `src/api/phase9_panel_validation.py` validates the supplied approved ticker
    allowlist, version, roster, chronological unique rows, finite values, and
    complete latest 61-session XNYS history without mutation. Each declared
    active peer must have positive decision-date volume so the response roster
    stays complete. Longer panels may omit a peer's history before that window.
    Failures carry `PREDICTION_INPUT_INVALID` and HTTP 422. Panel, schema, and
    contract tests pass (42 tests).

  - [x] **9.8.4 Validate SPY and provenance.** Validate `benchmark.ticker` as
    SPY, one aligned return per supplied session, the first-session null rule,
    finite returns greater than -1, an identified dataset version,
    `all_adjusted_close`, supported provider/feed/adjustment combinations, and
    after-close availability. **Output:** benchmark/provenance validator and
    focused tests. **Done when:** misaligned dates and unsupported source bases
    fail before feature reconstruction. **Done:**
    `src/api/phase9_benchmark_validation.py` checks exact SPY date alignment,
    unique ordered returns, first-session null handling, finite returns above
    -1, dataset identity, adjusted-close basis, and availability strictly after
    the actual XNYS close (including early closes). It requires an explicitly
    configured source allowlist; an empty policy raises `INPUT_UNAVAILABLE`
    (503), while invalid declarations raise `PREDICTION_INPUT_INVALID` (422).
    The serving-source allowlist remains pending approval in the serving contract; test fixtures
    do not approve a production source. Benchmark, panel, schema, and contract
    checks pass (66 tests).

  - [x] **9.8.5 Build the compact-request adapter.** Join the separate SPY
    return series to stock bars by `session_date` and produce exactly the
    five-column Pandas input expected by `predict_phase9`: `ticker`,
    `session_date`, `adjusted_close`, `volume`, and `spy_return`. Pass
    `as_of_session` and the universe ticker set separately. **Output:** pure
    adapter function and tests. **Done when:** the verified fixture produces
    the expected sorted panel and unmatched or duplicate SPY dates fail.
    **Done:** `src/api/phase9_adapter.py` builds a fresh five-column panel
    sorted by session and ticker, with ISO dates, and separately returns the
    decision date and ticker set. Five focused tests pass, including exact
    saved 2024-05-30 fixture equivalence (3,050 rows), no request mutation,
    missing/extra/duplicate SPY rejection, and first-session null preservation.

  - [x] **9.8.6 Add the inference-service wrapper.** Call the existing
    `predict_phase9` function through a small service layer. Preserve package
    hash checks, class order, probabilities, rank score, ranking order, and
    ticker tie-break. Explicitly map internal packages to
    `return-predictor-v1` and `risk-predictor-v1`, checking the expected package
    identities before exposing those aliases. **Output:** reusable service
    function independent of FastAPI routing. **Done when:** the saved fixture
    reproduces the existing deterministic predictions without refitting.
    **Done:** `src/api/phase9_service.py` verifies manifest/model hashes against
    the serving contract, checks package identities and aliases, and delegates to `predict_phase9`.
    Two focused tests verify exact deterministic fixture equivalence and
    rejection of an unexpected alias before inference. Run with
    `OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1` for bounded test runtime.

  - [x] **9.8.7 Map the public internal-AI response.** Build the shared response
    with contract version, request ID, UTC generation time, as-of session,
    after-close cutoff, 20-session horizon, development validation status,
    model aliases, universe version/peer count, and prediction rows. **Output:**
    response mapper and tests. **Done when:** metadata agrees with the request
    and packages, ranks cover `1..N`, and all probability groups remain valid.
    **Done:** `src/api/phase9_response.py` preserves predictions and validates
    package/request metadata, ticker coverage, ordered ranks, score ties,
    probability totals, score semantics, and class mapping. It adds a UUID,
    UTC generation time, and the requested universe version. Focused response
    and schema tests pass (27 tests).

  - [x] **9.8.8 Implement the FastAPI route and failure mapping.** Register
    `POST /internal/v1/market-predictions`, connect schemas, validators,
    adapter, inference service, and response mapper, and translate failures to
    stable 422/503 responses with no prediction payload. Never fall back to
    momentum or trailing volatility. **Output:** thin route in `src/api/`.
    **Done when:** the route contains orchestration only and one valid request
    reaches the existing inference function. **Done:**
    `src/api/phase9_route.py` connects the existing components and maps failures
    to safe 422/503 envelopes. The historical route test reaches real package
    inference; focused failure tests cover invalid shapes/panels, unavailable
    configuration, and package failure. See
    [route setup and scope](phase9/STEP_9_8_8_ROUTE_V1.md).

  - [x] **9.8.9 Add internal service protection and safe observability.** Apply
    the agreed service-to-service authentication, document its environment
    configuration, and log only safe metadata such as request ID, contract
    version, session, universe version, peer count, latency, and error code.
    Ensure FastAPI OpenAPI documents the authenticated endpoint and schemas.
    **Output:** auth/configuration and API documentation. **Done when:** missing
    or invalid service credentials are rejected and full market panels are not
    logged. **Done:** service Bearer authentication runs before body validation;
    explicit environment policy fails closed when unavailable. Safe JSON logs
    use server-generated request IDs shared with responses. OpenAPI documents
    Bearer security and 401/422/503 responses. See
    [service operation instructions](phase9/STEP_9_8_9_SERVICE_OPERATION_V1.md).

  - [x] **9.8.10 Run the focused integration gate and publish the AI handoff.**
    Test one verified 61-session historical fixture plus wrong version,
    malformed dates, incomplete universe/history, missing or duplicate SPY,
    unsupported provenance, invalid numbers, and missing/changed packages.
    Provide the Node developer a sample request/response, base-URL setting,
    authentication instructions, and error schema. **Output:** focused API
    tests and updated handoff evidence. **Done when:** deterministic valid
    inference passes, every representative failure returns the documented
    status/code without fabricated output, and the Node developer has all
    connection details. **Done:** the final focused suite passes 130 tests,
    including 20 final-gate cases, authenticated deterministic fixture replay,
    saved sample integrity, and missing/changed packages. See the
    [current AI handoff](phase9/STEP_9_8_10_AI_HANDOFF_V1.md) and complete
    `backend_contract/phase9_integration_v1/` samples. Historical availability
    is illustrative; production source approval, deployment address, and Node
    integration remain outside this local AI implementation gate.
- [x] **9.9 Publish the Phase 9 handoff.** Explain which outputs are supported
  by later-period evidence, which are development-only, and which user-facing
  capabilities remain blocked. Record package/code/contract hashes and a
  restart-and-run verification procedure. **Output:** a concise Phase 9 report.
  **Done when:** another developer can reproduce inference without retraining
  and cannot mistake a research rank for an expected return or a risk class for
  Shariah compliance. **Done:** the
  [Phase 9 handoff report](phase9/PHASE9_HANDOFF_REPORT_V1.md) summarizes
  reused later-period model results, engineering verification, supported output
  meanings, and remaining product limits. The versioned
  `configs/phase9_handoff_manifest_v1.json` records package/code/contract
  identities; the report supplies restart and no-retraining verification steps.

For fitting, experimentation, or evaluation added to Phase 9, use a student-run
notebook as the entry point and keep reusable logic in `src/`. Local and Colab
notebooks must share the same cells, use a small required-input bundle in Colab,
and download generated evidence in the final cell. Do not rerun the viewed 2026
period as an untouched test of a changed model.

**Exit evidence:** Named and versioned return/risk predictors, reproducible
inference, clear input/output contracts, tests, an API handoff, and an honest
account of remaining model-quality and product limitations.

## Phase 10 — Evaluate the complete portfolio system

Complete each step as a separately reviewable deliverable. The user chooses
Shariah-compliant or unrestricted screening mode. A blocked data or
methodology gate stops dependent compliant-mode backtesting; record the blocker instead of
substituting present-day eligibility or assumed prices. Keep Shariah screening
separate from ML and retain Phase 9 predictions as development evidence.

- [x] **10.1 Freeze the evaluation protocol.** Record the historical universe,
  period, rebalance dates, prediction cutoff, portfolio objective, risk-profile
  mapping, position and sector limits, cash treatment, execution timing,
  trading-cost reporting, benchmark, metrics, and acceptance criteria. Obtain project owner
  approval for the final protocol. **Done when:** a
  versioned protocol identifies every rule before backtest results are viewed.
  The project owner approved and froze [evaluation protocol v1](phase10/EVALUATION_PROTOCOL_V1.md)
  on 2026-12-23. SHA-256: `229eb96e09563a441b3fe8a2da4a3717d686a6a18bb1d94dee7470478284ec19`.
- [x] **10.2 Approve the Shariah methodology.** The project owner approved
  [Shariah screening policy v1](phase10/SHARIAH_SCREENING_POLICY_V1.md),
  including the provider verdict mapping, evidence cutoff, and historical
  coverage rule. Step 10.3 verifies coverage for the planned backtest.
- [x] **10.3 Audit historical inputs.** Inventory market prices, corporate
  actions, security identities, SEC facts and filing availability, market-cap
  inputs, and their coverage on proposed rebalance dates. Record source hashes,
  gaps, delistings, and survivorship limits. **Done when:** an input report
  identifies which dates and stocks are supportable and which requirements
  block a valid screen or return calculation.
  See the [historical input audit v1](phase10/HISTORICAL_INPUT_AUDIT_V1.md).
  The unrestricted comparison has numeric coverage but still requires price
  accounting and security-identity verification. The compliant comparison
  is unavailable with the approved historical screening evidence on hand.
  The owner selected [SEC SIC divisions](phase10/SEC_SIC_SECTOR_POLICY_V1.md)
  for the historical sector panel. The verified panel classifies all 850
  ticker-decision pairs across 17 rebalances.
- [ ] **10.4 Build the point-in-time eligibility panel.** For each rebalance,
  apply the approved screen using only information available by its cutoff;
  save each stock's status, source dates, values, and compliant-mode exclusion reason. **Done
  when:** a reviewable panel and checks show that no later filing or current
  compliance status determines a historical holding.
  **Next implementation step.** Use the verified historical sector panel.
  Record Unknown where approved screening evidence is unavailable by the
  cutoff. Unknown status excludes a stock in compliant mode and is displayed
  without excluding it on screening grounds in unrestricted mode.
- [ ] **10.5 Freeze the portfolio input contract.** Align eligible stocks with
  Phase 9 return ranks and risk classes at each cutoff. Define missing or stale
  prediction handling and verify model/package identities; never interpret a
  rank score as a percentage return. **Done when:** each proposed holding has
  traceable mode eligibility, screening status, and prediction provenance, or a recorded exclusion.
- [ ] **10.6 Implement portfolio construction.** Apply the approved objective,
  constraints, risk preference, screening mode, and cash rule to mode-eligible stocks. Save
  target weights and a plain-language reason for each selection or exclusion.
  **Done when:** weight, screening-mode, concentration, and risk-profile checks
  pass on representative rebalance dates.
- [ ] **10.7 Implement execution and accounting.** Convert target weights to
  trades at the next tradable session under the frozen price rules;
  track positions, cash, turnover, and simulated portfolio value. **Done
  when:** an auditable trade ledger reconciles to holdings and period returns,
  with no same-close execution from after-close signals.
- [ ] **10.8 Build matched benchmarks.** For each screening mode, form an equal-weight
  portfolio from the same mode-eligible stocks and rebalance dates, using the same
  execution and missing-data rules. **Done when:** benchmark holdings
  and trades can be reconciled independently of the AI portfolio.
- [ ] **10.9 Run and review the backtest.** Using the frozen protocol, report
  return, volatility, Sharpe ratio, maximum drawdown, turnover, concentration,
  holdings, and differences from the matched benchmark. Inspect date-level
  failures and disclose that returns exclude trading costs. **Done when:** a
  student-run notebook and versioned outputs reproduce the results; reused
  periods are identified as development evidence, not untouched tests.
- [ ] **10.10 Publish the limitations and decision.** Explain survivorship,
  selected-universe, corporate-action, filing-timing, missing-data, model,
  and execution limitations. State whether the evidence supports a research
  prototype, which claims remain unsupported, and any specific model or data
  improvement justified by the results. **Done when:** a reviewer can trace
  the conclusion to the protocol, inputs, ledger, and benchmark.
- [ ] **10.11 Integrate reviewed outputs.** After the AI service contract and
  research results are accepted, agree on backend/frontend response fields,
  explanations, status labels, and failure behavior; implement and verify the
  application flow. **Done when:** the UI presents screened holdings and
  research limitations consistently with the reviewed API contract.

**Exit evidence:** An explainable research prototype and a reproducible, historically constrained backtest. Model accuracy alone does not establish portfolio usefulness.

## Immediate working order

Phases 1–8 remain frozen research evidence. Phase 9.1 nominated learned
candidates despite their recorded promotion-rule failures. Phase 9.2a has
frozen the new experiment plan and documented the unresolved historical hash
discrepancy. The student's 9.2b result ZIP has been reviewed. Keep the small
risk-baseline difference disclosed, exclude the invalid early-stopping
variant, and retain the reviewed 9.2c student-run artifacts. Repeat 9.3
against those artifacts. The current 9.2 inference contract is a draft and the original
9.3 report remains stopped. Do not substitute simple comparators for
missing AI artifacts. Keep SEC predictors excluded until their point-in-time
gate passes. Existing evidence does not establish portfolio or trading results.
