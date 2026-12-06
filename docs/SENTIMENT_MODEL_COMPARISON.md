# Does sentiment improve predictions?

The experiment compares three versions of the same 20-session models.

| Version | Inputs |
| --- | --- |
| Market | The existing market features |
| Market + SEC | Market features and SEC 8-K tone and document count |
| Market + SEC + GDELT | The same inputs plus GDELT article tone and document count |

Logistic regression predicts relative return classes. Histogram gradient
boosting predicts risk classes. Each version uses the same frozen Phase 7
parameters and the same stocks and dates within each comparison. Training
starts on January 2, 2020 for all three versions. Each fold uses earlier
training rows whose 20-session outcomes end before the evaluation period.
Risk cutoffs are recalculated from that fold's shared training rows.

Sentiment joins on the stock and exact eligible trading session. A missing
score enters as zero with a zero document count. A genuine neutral score
with articles has a positive count. The model sees the log of one plus the
count. No article carries forward into a later session. The experiment
tests each source's combined tone and activity signal.

The four development evaluation periods cover eligible sessions from
June 26, 2020 through May 30, 2024. Return ranking is measured with within-day Spearman correlation.
Risk classification is measured with macro F1. Higher values are better for
both measures. A feature addition must improve the primary metric in at
least three of the four periods and improve the mean. For risk, it must
also maintain average high-risk recall and avoid increasing high-risk cases
predicted as low. These are development comparisons on previously used
dates.

## Results

Each version predicted the same 48,400 stock sessions for each task. The
table shows means across the four folds, with severe risk errors summed.

| Version | Return ranking | Risk macro F1 | High-risk cases predicted as low |
| --- | ---: | ---: | ---: |
| Market | −0.00201 | 0.49409 | 1,038 |
| Market + SEC | −0.00244 | 0.49205 | 1,010 |
| Market + SEC + GDELT | −0.00498 | 0.49478 | 1,058 |

SEC reduced average performance on both primary metrics. GDELT improved
risk macro F1 over the SEC version in three of four folds, but it
increased severe risk errors from 1,010 to 1,058. The combined version's
risk F1 gain over market alone was about 0.07 percentage points and
appeared in two of four folds. Neither sentiment addition met the
development rule. Return ranking was close to zero for all three versions.
The experiment supports keeping the current market-only setup.
[Per-fold results and input checksums](../data/samples/sentiment/model_comparison_run_v1.json)

## Reproduce

Locally, open [the notebook](../notebooks/sentiment_model_comparison.ipynb)
from the repository in a Python environment with pandas, NumPy, SciPy,
scikit-learn, and exchange-calendars. In Colab, open the same notebook in
a fresh runtime. Its first cell clones the sentiment branch and installs
the scoring dependencies.

1. Run the setup cell to select the repository and Python environment.
2. Run the preflight cell. In Colab, upload
   `sentiment_comparison_inputs.zip`. It contains the six frozen
   market, sentiment, fold, and model specification files listed in
   [the comparison config](../configs/sentiment_model_comparison_v1.json),
   under their repository-relative paths. Expect all checksums to match.
3. Run the comparison cell. Expect six rows of mean metrics and
   `reports/model_evaluation/sentiment_comparison_v1/comparison.json`.
   The report has per-fold results and the exact matched row counts.
   Use a new output path in the config to preserve a previous run.
