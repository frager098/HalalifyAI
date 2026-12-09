# SPUS portfolio comparison using return and risk predictions

On **30 October 2025**, the simulation put **$10,000** into each strategy and held through **31 December 2025**. Both stock portfolios used the same 29 SPUS stocks. SPY was the broad-market comparison. All three use the same 43 closing dates and audited adjusted prices as the original demo.

| Strategy | Ending value | Period return | Largest drop from an earlier closing peak |
| --- | ---: | ---: | ---: |
| Prediction-weighted | $10,233.14 | +2.33% | 2.57% |
| Equal weight | $10,173.54 | +1.74% | 3.05% |
| SPY | $10,060.37 | +0.60% | 4.51% |

Prediction weighting ended $59.60 above equal weight. This shows what happened during this single, previously viewed historical window. The results are gross of trading costs. The simulation assumes fractional holdings and omits taxes and purification. A 20-session forecast set the starting weights once, and the portfolios held for 42 close-to-close intervals. A longer study would need additional dated universes and a policy for refreshing predictions.

## How predictions set the weights

The models used the 29 October 2025 after-close features from the frozen Phase 6 dataset. Its peer features used the 50-stock roster before filtering to the 29 eligible demo stocks. The two models used 101,087 training rows each with a latest target-window end of 28 June 2024.

The starting score multiplies two factors. The first is `1 + 0.5 × (P(Higher return) − P(Lower return))`. The second is `1 + 0.5 × (P(Low risk) − P(High risk))`. Each stock’s score is divided by the total, so all 29 get positive weights and the weights add up to 100%. The probability differences guide allocation and are distinct from a forecast of percentage returns. The strength of 0.5 is a fixed demo choice.

## Model and source evidence

The final Phase 9 packages were absent from this checkout. The documented training rows and selected settings reproduced the **exact return-model file**. The reconstructed **risk model** used the same rows, training cutoffs and settings. Its verification probabilities match the published fixture exactly, while the serialized file has a different checksum. Both are development-only models. [Phase 9 return package documentation](https://github.com/frager098/HalalifyAI/blob/feature/model-evaluation/docs/phase9/STEP_9_4_RETURN_PACKAGE_V1.md) · [Phase 9 risk package documentation](https://github.com/frager098/HalalifyAI/blob/feature/model-evaluation/docs/phase9/STEP_9_5_RISK_PACKAGE_V1.md)

A cross-check rebuilt the entry features using the separately audited valuation prices and found small differences from the frozen model-input feature values for some tickers. The published entry forecasts use the frozen feature values. The JSON records the affected tickers, both model hashes for each task, fixture outputs, training-row identities and all 29 probability sets. [Entry predictions](entry_predictions.json) · [Weights and daily values](results.json) · [Original FTSE Yasaar screen](../screening/ftse_yasaar_2025_v10/results.csv)

## Rerun the portfolio comparison

From the repository root, with the existing cleaning dependencies installed and the registered audited price file in place, run:

```bash
python -m src.portfolio_prediction_demo --out reports/generated/spus_phase9
```

The command uses the saved entry predictions and original demo inputs, checks the prior-session timing, and independently rebuilds both comparison paths. It prints the performance summary and writes the results, daily values and holding weights to `results.json`. For an audited price file elsewhere, pass `--prices PATH`.
