# Phase 9 final handoff

Date: 2026-12-04. Scope: market-only research prediction service for U.S.
equities. Phase 9's local inference and API engineering deliverables are
complete. This is not production approval or a complete portfolio system.
Implementation baseline: commit `d529aa4` (full identity in the manifest).

## Delivered predictors and output meaning

| Task | Frozen package / HTTP alias | Implementation | Supported output |
| --- | --- | --- | --- |
| Return | `phase9_return_v1` / `return-predictor-v1` | StandardScaler + Logistic Regression, 17 features, C=0.1 | Lower/Middle/Higher relative to same-date peers; probabilities and rank |
| Risk | `phase9_risk_v1` / `risk-predictor-v1` | HistGradientBoosting, seven features, 31 leaf nodes | Low/Medium/High future realized-volatility class and probabilities |

Both use 20 trading sessions and after-close inputs. Return rank score is
`P(Higher)-P(Lower)`, **not an expected percentage return**. Risk classes are
price-volatility categories, **not Shariah-compliance decisions**. Probabilities
are uncalibrated. Responses remain `model_validation_status: development`.

Final fitting used 101,087 eligible rows per task, feature dates 2016-03-31
through 2024-05-30; the latest training outcome ends 2024-06-28. The fitted
scaler and risk boundaries were derived from permitted training rows. Frozen
risk cutoffs are 0.18147671306250138 and 0.27948690312156266, in annualized
volatility units. Low includes the first cutoff; Medium includes the second.

## What the evidence supports

The saved reused-period report evaluates these exact packages on 17,900 rows,
50 tickers and 358 sessions from 2024-07-01 through 2025-12-02 (outcomes through
2025-12-31). Its recorded fitting/evaluation separation is strict. The period
was viewed previously: **this is reused development evidence, not an untouched
test**, despite being chronologically later than final fitting.

| Measure | Fitted AI package | Same-cohort comparator |
| --- | ---: | ---: |
| Return mean daily Spearman | 0.044087 | -0.012249 (20-day momentum) |
| Return macro F1 | 0.333477 | 0.169154 (training-class prior) |
| Risk macro F1 | 0.516792 | 0.495776 (trailing volatility) |
| High-risk recall | 0.552221 | 0.577881 (trailing volatility) |
| Actual High predicted Low | 613 | 574 (trailing volatility) |

Return ranking association is weak and Lower-class recall is only 0.085719.
The risk model improves macro F1 in this cohort but misses more High-risk cases
than its comparator and has more severe High-to-Low errors. These descriptive
results do not establish reliable forecasts, calibrated confidence, or trading
profitability. No new model fitting or performance evaluation was run for this
handoff; these values come from the preserved student-run report.

Earlier Phase 7 candidates failed parts of the original promotion criteria
(return consistency and risk High-recall safety). The team selected learned
models for research packaging; that choice does not rewrite those gates. The
reserved 2026 Phase 8 scores belong to simple benchmarks, not these AI packages.

Engineering evidence is separate: the final API gate passed **130 tests**,
including deterministic authenticated inference, package fixture equivalence,
sample replay, invalid requests, missing history/SPY, source rejection, changed
packages, authentication, safe logs, and OpenAPI. These establish interface
behavior and reproducibility, not additional predictive accuracy.

## Artifact and code identity

The machine-readable [handoff manifest](../../configs/phase9_handoff_manifest_v1.json)
records SHA-256 identities for both packages/manifests, runtime metadata,
contracts, logging config, requirements, API modules, prediction and feature
code, reused evaluation report, and complete historical JSON samples. It omits
its own hash. Each entry states exact-byte or UTF-8/LF hashing explicitly.

`phase9_serving_contract_v1.json` controls serving permission, versions, aliases,
and artifact checks. The legacy-named `phase9_inference_contract_v1.json` remains
the immutable feature specification and training provenance. Both are required;
the service verifies feature-specification, metadata, package manifest and model
hashes before inference. See [contract roles](SERVING_CONTRACT_ROLES.md).

The model packages, runtime metadata, dataset, and generated evaluation report
are Git-ignored. A clone alone is insufficient. Deliver the two package
directories and metadata at their recorded paths using a controlled artifact
bundle/image and verify the manifest. The training CSV and evaluation report
are needed for full evidence/test reproduction, but not normal API serving.
The standalone JSON samples are tracked in `backend_contract/phase9_integration_v1/`.

## Restart and verify without retraining

From the repository root in Bash/UCRT64:

```bash
source .venv-phases/Scripts/activate
python -m pip install -r requirements.txt
python -m pip check
```

Use Python 3.12.10 and the recorded dependency versions. If starting from a
fresh clone, create `.venv-phases` first with `python -m venv .venv-phases`.
Restore missing artifacts from the trusted bundle; do not retrain to replace
missing evidence. Verify identities using this read-only command:

```bash
python - <<'PY'
import hashlib, json
from pathlib import Path
manifest = json.loads(Path('configs/phase9_handoff_manifest_v1.json').read_text())
for item in manifest['files']:
    path = Path(item['path'])
    data = (path.read_text(encoding='utf-8').encode('utf-8')
            if item['hash_mode'] == 'utf8_lf' else path.read_bytes())
    assert hashlib.sha256(data).hexdigest() == item['sha256'], item['path']
print('All handoff identities match')
PY
```

Run the complete test command in the [AI integration handoff](STEP_9_8_10_AI_HANDOFF_V1.md).
Expected result for this baseline: 130 passed, with one existing dependency
deprecation warning. The tests use fixture-only policy and never modify original
packages. Their historical availability timestamp is illustrative, not original
provider arrival evidence.

Configure private `.env` values as described in
[service operation](STEP_9_8_9_SERVICE_OPERATION_V1.md): token, supported tickers,
and explicitly approved source triples. Do not invent production source approval.
Stop the existing server with Ctrl+C, then restart:

```bash
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --env-file .env --log-config configs/api_logging.json
```

In another terminal, `/health` should return 200; an unauthenticated POST to
`/internal/v1/market-predictions` should return 401 `SERVICE_UNAUTHORIZED` once
the server token is valid. Missing server auth configuration gives 503
`SERVICE_AUTH_UNAVAILABLE`; missing serving policy gives authenticated requests
503 `INPUT_UNAVAILABLE`. `/docs` describes the authenticated endpoint. Request
JSON and response schemas, sample files, safe error codes, backend base URL and
timeout settings are in the integration handoff. Never paste or commit tokens.

## Remaining product and research limits

- Node historical ingestion, authenticated Node-to-AI networking, public backend
  responses, and frontend behavior still need backend/team acceptance.
- Production source approval, deployed address, and runtime artifact delivery
  remain deployment decisions; local fixtures do not verify a live provider feed.
- SEC features remain excluded. Source corporate-action verification, full
  historical security identities, provider arrival times, selection/survivorship
  bias, and the earlier Phase 6 feature-freeze identity discrepancy remain
  disclosed in [Step 9.3](STEP_9_3_REPEAT_V2.md).
- No untouched final-model test, calibrated probabilities, or expected-return
  percentage forecast is delivered. Reused evidence cannot support those claims.
- Shariah methodology approval, screening integration, portfolio optimization,
  execution assumptions, costs, and complete-system backtesting remain later
  work. Risk preference belongs in portfolio construction.

Phase 9 therefore hands over a reproducible **development prediction API**.
Phase 10 must evaluate the complete historically constrained portfolio system
after its methodology and assumptions are approved.
