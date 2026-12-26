# Backend developer handoff: AI prediction integration v1

## Audience and status

This document is for the **HalalifyAPI Node/Express backend developer**. It
lists the backend changes required to integrate with the HalalifyAI prediction
service.

Status: **contract prepared; integration is not implemented**. The AI team owns
the Python inference code, saved models, feature reconstruction, and internal
FastAPI prediction route. The backend developer owns market-data preparation,
the Node-to-AI client, public backend routes, response mapping, persistence or
caching, errors, Swagger documentation, and backend tests.

The target flow is:

`Frontend → HalalifyAPI → HalalifyAI → HalalifyAPI → Frontend`

The frontend must never send the 61-session model input panel. It requests a
prediction from HalalifyAPI. HalalifyAPI builds the internal AI request from
trusted backend data.

## Model purpose and prediction time

This is a daily, market-data-only research service for a fixed reference
universe of 50 U.S. stocks. For each eligible stock, it predicts two separate
outcomes over the **next 20 trading sessions** after `as_of_session`:

- **Return selection:** `Lower`, `Middle`, or `Higher` means predicted
  performance relative to the same-date peer group. The service calculates
  `return_rank_score = P(Higher) - P(Lower)` and sorts it descending, with ticker
  ascending on exact ties, to assign unique `return_rank` values. Rank 1 is the
  highest-ranked candidate. The score is not an expected percentage return.
- **Risk classification:** `Low`, `Medium`, or `High` means a predicted future
  realized-volatility class based on the saved model's training-derived
  boundaries. It is separate from return ranking and user risk preference.

The decision point is **after the close of a completed XNYS trading session**,
once complete adjusted stock bars and aligned SPY data have arrived and been
verified. Historical data through that session predicts the *future* 20-session
outcome; future bars are not inputs. During today's trading session, the latest
usable daily data is normally from the **previous completed trading session**
(often called "yesterday," except around weekends and market holidays). After
today's complete daily bars are verified, today may be `as_of_session`. Never
use an incomplete intraday bar as a completed daily close.

The 50 stocks are a research reference universe, not a Shariah-approved list.
Compliance screening and portfolio construction are separate. These outputs
have development evidence only and are not calibrated confidence percentages
or verified investment forecasts.

## AI service deployment and artifact handoff

The AWS deployer needs the `HalalifyAI` repository for FastAPI code, feature
code, `requirements.txt`, and tracked contracts. A Git clone alone does **not**
include these Git-ignored runtime artifacts. Deliver them separately and place
them at these exact paths relative to the `HalalifyAI` repository root:

| Separate delivery | Required repository-relative path |
| --- | --- |
| Complete return package, including manifest and model | `reports/model_evaluation/phase9_return_package_v1/` |
| Complete risk package, including manifest and model | `reports/model_evaluation/phase9_risk_package_v1/` |
| Frozen reference-universe metadata | `data/processed/model_inputs/phase6_expanded_features_v1/dataset_metadata.json` |

The model files are `return_model.joblib` and `risk_model.joblib` inside those
package directories. Preserve both accompanying `manifest.json` files. The
tracked `configs/phase9_serving_contract_v1.json` records their paths and
SHA-256 identities; the tracked `configs/phase9_inference_contract_v1.json` is
also required. The service verifies packages, specification, and metadata
before inference. Do not rename, regenerate, or retrain missing artifacts.
The training CSV and evaluation reports are not needed for normal serving.
Use Python 3.12 and the pinned `requirements.txt` dependencies.

Configure the AI service privately with:

| Setting | Meaning |
| --- | --- |
| `AI_INTERNAL_SERVICE_TOKEN` | Same private bearer token in the AI service and Node client; at least 32 characters without whitespace. |
| `AI_PREDICTION_TICKERS` | Comma-separated approved ticker symbols; use the 50-symbol research roster below for the first full-universe integration. |
| `AI_PREDICTION_APPROVED_SOURCES` | JSON list of approved `[provider, feed, adjustment]` triples matching actual backend data; `[]` disables prediction. |

The backend also needs the actual deployed HTTPS base URL and a bounded
timeout. The AI service does not fetch provider data or need Alpaca credentials.
The saved fixture's `[["alpaca","sip","all"]]` source is suitable for its
isolated replay only; verify the backend's live feed before approving it.
See [service operation](STEP_9_8_9_SERVICE_OPERATION_V1.md) for authentication
and configuration details.

## What the AI team will provide

Before live Node-to-AI integration can be completed, the AI team must provide:

1. an internal `POST /internal/v1/market-predictions` FastAPI route;
2. the accepted request and response schema defined below;
3. a verified historical fixture containing a valid 61-session panel;
4. stable validation and service error codes;
5. the API-facing model aliases `return-predictor-v1` and
   `risk-predictor-v1`; and
6. the AI service base URL and internal service-authentication method.

The backend developer does not train models, calculate the 17/7 model features,
load Python model packages, or reproduce model logic in JavaScript.

## Current backend blockers

The current HalalifyAPI checkout cannot yet construct a valid AI request:

| Required input | Current backend state | Required backend fix |
| --- | --- | --- |
| 61 consecutive XNYS sessions for 45–50 stocks | `market_data` stores rows per stock, while the existing refresh service fetches only latest bars | Add historical ingestion/backfill and a full-universe panel query. |
| Verified adjusted close | `market_data.close` does not record whether it is all-adjusted | Store an explicit adjusted-close value or prove and persist the adjustment basis. Never rename an unverified `close`. |
| SPY history | No SPY benchmark series exists in the inspected ingestion flow | Ingest SPY on the same provider/feed/adjustment basis and derive one daily SPY return per session. |
| Dated universe | `stocks.is_active` represents current database state | Store or load the approved universe version and exact ticker list. Do not build the list from whichever provider responses succeeded. |
| Serving-data provenance | Rows do not persist provider, feed, adjustment, price basis, or dataset version | Persist these values per ingestion batch or another traceable source. |
| AI service client | No AI client exists under `src/services` | Add a bounded-timeout HTTP client and internal authentication when supplied by the AI team. |
| Public prediction route | No prediction route/controller/service exists | Add a protected backend route, response mapping, errors, Swagger schema, and tests. |

The selected training snapshot uses Alpaca SIP data. The current backend latest
bar request does not explicitly record a feed or adjustment setting. The backend
must report the source it actually uses; it must not claim `sip` or `all` unless
the request and stored metadata establish those values. The AI team must assess
any training-versus-serving source difference before live predictions are
enabled.

## Required backend implementation

### 1. Store compatible historical market data

Add a backend ingestion path that can supply at least the latest 61 consecutive
XNYS sessions for every supported ticker. The query used for inference must
return:

- `ticker`;
- `session_date`;
- verified `adjusted_close`; and
- `volume`.

For 50 stocks and 61 sessions, the normal request contains about 3,050 stock
rows. Open, high, low, and unadjusted close are not model inputs and should not
be sent to the AI service.

The backend must reject the prediction operation if an expected active ticker
is missing any required session. It must not silently remove that ticker to make
the request pass.

### 2. Ingest and derive the SPY benchmark

Store SPY adjusted closes using the same provider, feed, adjustment setting,
and exchange-session calendar used for the stock panel. Calculate the decimal
daily return:

`spy_return[t] = adjusted_close[t] / adjusted_close[t-1] - 1`

Send SPY once per date in `benchmark.returns`. Do not repeat the same SPY return
inside every stock row. The first supplied session may have `null` return when
the prior SPY close is unavailable; every later supplied session requires a
finite return greater than `-1`.

### 3. Maintain the prediction universe

The backend needs a versioned source for the approved 45–50 ticker universe.
For the first live version, it may load the frozen universe supplied by the AI
team as `research-universe-v1`. The backend must keep:

- the universe version;
- its exact ticker symbols; and
- the date or effective period for which it is valid.

The frozen `research-universe-v1` reference roster is, in metadata order:

```text
AAPL, MSFT, NVDA, AMD, AVGO, ORCL, ADBE, CRM, CSCO, INTC,
GOOGL, META, NFLX, AMZN, TSLA, HD, LOW, NKE, SBUX, MCD,
COST, WMT, JNJ, LLY, ABBV, MRK, TMO, ABT, DHR, CAT,
DE, HON, UPS, UNP, GE, XOM, CVX, COP, SLB, JPM,
BAC, GS, MS, V, MA, PG, KO, PEP, LIN, NEE
```

This is the `reference_universe` in the separately delivered
`data/processed/model_inputs/phase6_expanded_features_v1/dataset_metadata.json`.
The serving contract permits 45-50 active peers on a dated decision, but the
backend needs an explicit, evidenced dated membership rule before sending fewer
than 50. A missing bar or failed provider fetch does not make a stock inactive.
For the first full-universe integration, send all 50.

`stocks.is_active` alone is insufficient because it can change independently
of the model universe. Provider availability is also insufficient: a failed
download does not remove a stock from the expected universe.

### 4. Record input provenance

The backend must be able to populate these values from stored evidence:

- provider, such as `alpaca`;
- feed, such as `sip` or `iex`;
- adjustment setting, such as `all`;
- price basis, which must be `all_adjusted_close` for this model;
- a dataset or ingestion-batch version; and
- `available_at`, the timestamp when the backend had verified the complete
  after-close input panel.

`available_at` must not be copied from the session date or invented for a
historical row. For a live run, it should be based on the completed provider
response and backend verification after the session close.

### 5. Determine the latest eligible prediction session

When a user requests the latest prediction, the backend must select the latest
completed XNYS trading session for which all required stock and SPY data has
been verified. During an open trading session, this will normally be the
previous completed session. That date becomes `as_of_session`.

The backend must not use an incomplete intraday bar as the current session's
daily close.

### 6. Add the Node-to-AI client

Add a service such as `src/services/aiPrediction.service.js` that:

1. reads the AI base URL from validated environment configuration;
2. assembles the exact internal request below;
3. applies the agreed internal authentication;
4. uses a bounded timeout;
5. verifies the AI response contract version;
6. maps AI errors into stable backend errors; and
7. never invents predictions or substitutes a simple fallback.

Do not log model request bodies in production because they are large. Log the
request ID, contract version, as-of session, universe version, peer count,
latency, and error code.

## Node-to-AI request contract

The backend sends:

`POST /internal/v1/market-predictions`

```json
{
  "contract_version": "market-prediction-v1",
  "as_of_session": "2024-05-30",
  "universe": {
    "version": "research-universe-v1",
    "tickers": ["AAPL", "MSFT"]
  },
  "bars": [
    {
      "ticker": "AAPL",
      "session_date": "2024-03-01",
      "adjusted_close": 179.66,
      "volume": 73574400
    }
  ],
  "benchmark": {
    "ticker": "SPY",
    "returns": [
      {
        "session_date": "2024-03-01",
        "return": 0.0095
      }
    ]
  },
  "provenance": {
    "provider": "alpaca",
    "feed": "sip",
    "adjustment": "all",
    "price_basis": "all_adjusted_close",
    "dataset_version": "alpaca-sip-adjusted-2024-05-30-v1",
    "available_at": "2024-05-30T20:15:00Z"
  }
}
```

This JSON shows the shape only. Its prices and timestamps are illustrative, and
the two-ticker universe is invalid for real inference. A valid request has:

- contract version exactly `market-prediction-v1`;
- 45–50 approved tickers;
- at least 61 consecutive XNYS sessions ending on `as_of_session`;
- one unique bar for every ticker/session pair;
- one SPY return entry for every supplied session;
- positive finite adjusted closes;
- finite, nonnegative volumes; and
- truthful provenance matching the submitted data.

No user ID, risk preference, screening mode, SEC field, Finnhub fundamental,
Shariah result, or portfolio weight belongs in this internal request.

## AI-to-Node response contract

The AI service returns:

```json
{
  "contract_version": "market-prediction-v1",
  "request_id": "3ec63c74-fba2-4ba4-9748-c9df51067778",
  "generated_at": "2024-05-30T20:15:02Z",
  "as_of_session": "2024-05-30",
  "data_cutoff": "after_close",
  "horizon_trading_sessions": 20,
  "model_validation_status": "development",
  "models": {
    "return": "return-predictor-v1",
    "risk": "risk-predictor-v1"
  },
  "universe": {
    "version": "research-universe-v1",
    "peer_count": 50
  },
  "predictions": [
    {
      "ticker": "AAPL",
      "return_class": "Middle",
      "return_probabilities": {
        "Lower": 0.31622179352795793,
        "Middle": 0.3631592128539408,
        "Higher": 0.3206189936181012
      },
      "return_rank_score": 0.004397200090143272,
      "return_rank": 36,
      "risk_class": "Low",
      "risk_probabilities": {
        "Low": 0.4478840178147259,
        "Medium": 0.4014692467767355,
        "High": 0.15064673540853857
      }
    }
  ]
}
```

The backend must validate at least:

- response `contract_version` matches the request;
- `as_of_session` matches the submitted date;
- `universe.version` matches the submitted universe;
- `peer_count` equals the number of predictions;
- every requested ticker appears exactly once;
- ranks are unique and cover `1..peer_count`;
- every probability is finite, in `[0,1]`, and each class group sums to one;
- return classes are `Lower`, `Middle`, or `Higher`; and
- risk classes are `Low`, `Medium`, or `High`.

The backend must preserve the AI classes, scores, and ranks. It must not
recalculate rankings or treat `return_rank_score` as an expected percentage
return.

`model_validation_status: development` tells the application that the models
have development evidence but no untouched evaluation of the final fitted
artifacts. The model does not use this field. The backend should map it to
clear product wording rather than presenting the raw enum as financial
confidence.

The probabilities are uncalibrated. Keep them available internally, but do not
label them as verified confidence percentages in the public API or frontend.

## Public backend endpoint

Add a protected public route such as:

`GET /api/v1/predictions/latest`

The route should:

1. resolve the latest eligible completed session;
2. load the approved universe, stock bars, and SPY returns;
3. assemble and send the internal request;
4. validate the AI response;
5. map each ticker to the backend stock UUID, name, sector, and other frontend
   metadata already owned by HalalifyAPI;
6. return the existing `ApiResponse` envelope; and
7. return an unavailable response when data or the AI service is unavailable.

Example public response shape:

```json
{
  "success": true,
  "statusCode": 200,
  "message": "Market predictions retrieved successfully",
  "data": {
    "as_of_session": "2024-05-30",
    "data_cutoff": "after_close",
    "horizon_trading_sessions": 20,
    "validation_label": "Experimental model",
    "models": {
      "return": "return-predictor-v1",
      "risk": "risk-predictor-v1"
    },
    "predictions": [
      {
        "stock_id": "backend-stock-uuid",
        "ticker": "AAPL",
        "name": "Apple Inc.",
        "return_class": "Middle",
        "return_rank": 36,
        "risk_class": "Low"
      }
    ]
  }
}
```

The public shape may include `return_rank_score` or raw probabilities later if
the frontend has a reviewed use for them. They are not required for the first
user-facing integration.

Shariah compliance remains a separate backend result. Do not add a compliance
field to the AI request or infer compliance from return/risk predictions. User
`risk_preference` affects later portfolio construction rather than these model
class definitions.

## Error mapping

| Situation | AI/backend handling | Public backend result |
| --- | --- | --- |
| Unsupported request/response contract | Reject; do not retry with another shape | 502 `AI_CONTRACT_MISMATCH` |
| Missing, duplicate, nonfinite, stale, or misaligned market input | Do not call AI, or map AI 422 | 422 `PREDICTION_INPUT_INVALID` |
| Adjusted price basis, universe, or after-close availability cannot be verified | Do not call AI | 503 `PREDICTION_INPUT_UNAVAILABLE` |
| AI returns 422 | Preserve safe validation detail for logs | 422 `PREDICTION_INPUT_INVALID` |
| Model artifact unavailable or hash/version check fails | No fallback prediction | 503 `MODEL_UNAVAILABLE` |
| AI timeout or connection failure | Bounded retry only if the operation is configured as safe; never invent output | 502/503 `AI_SERVICE_UNAVAILABLE` |
| AI response fails backend validation | Reject the whole response | 502 `AI_RESPONSE_INVALID` |

Do not return a partial ranked list because ranking depends on the complete
same-date peer group.

## Suggested backend file changes

Exact filenames may follow the repository's conventions, but the backend work
should include equivalents of:

- database migration(s) for verified adjusted-close/source metadata and any
  universe or ingestion-batch records;
- `src/services/marketData.service.js`: historical all-adjusted panel and SPY
  ingestion;
- `src/services/aiPrediction.service.js`: AI client, request assembly, timeout,
  authentication, and response validation;
- `src/services/prediction.service.js`: latest-session selection and stock
  metadata mapping, if kept separate from the AI client;
- `src/controllers/prediction.controller.js`;
- `src/routes/prediction.routes.js`;
- `src/validations/prediction.validation.js` where applicable;
- `src/config/env.js`: validated AI base URL, timeout, and service credential;
- `src/config/swagger.js` and route OpenAPI comments; and
- focused tests for request assembly, missing data, AI errors, response
  validation, and the public response envelope.

Register the prediction router under `/api/v1/predictions` using the existing
route structure and `ApiResponse` conventions.

## Recommended operational behavior

The first implementation may call the AI service on demand. To avoid repeating
the same 3,050-row request for every user, the backend should then cache or
persist a successful prediction set keyed by:

- `as_of_session`;
- universe version;
- return model version;
- risk model version; and
- contract version.

Invalidate or create a new result when any key changes. Never mix predictions
from different runs into one ranked response.

## Backend acceptance checklist

The backend part of integration is complete when all items below pass:

- [ ] Historical adjusted-close and volume data exists for every approved
      ticker across at least 61 consecutive sessions.
- [ ] SPY data uses the same source basis and produces one aligned return per
      session.
- [ ] The universe version and exact 45–50 symbols are stored or loaded from an
      approved artifact.
- [ ] Provider, feed, adjustment, price basis, dataset version, and availability
      time are traceable.
- [ ] The latest eligible completed session is selected without using an
      incomplete intraday bar.
- [ ] The Node client sends exactly `market-prediction-v1`.
- [ ] The Node client has a bounded timeout and internal authentication.
- [ ] The backend validates the AI response before exposing it.
- [ ] The public endpoint uses the standard `ApiResponse` envelope and maps
      tickers to backend stock metadata.
- [ ] No fallback or partial ranking is fabricated when input or AI inference
      is unavailable.
- [ ] Swagger documents the public route, fields, enums, and errors.
- [ ] Focused backend tests cover one verified fixture plus missing-history,
      source-basis, timeout, contract-mismatch, and malformed-response failures.

## Evidence limits the backend must preserve

The API-facing models are `return-predictor-v1` and `risk-predictor-v1`.
Internally, the AI packages retain their research artifact identities for hash
verification. The current models use market data only and have development
evidence. They do not produce expected percentage returns, Shariah compliance,
portfolio weights, or guaranteed outcomes.
