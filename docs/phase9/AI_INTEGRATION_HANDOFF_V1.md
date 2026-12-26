# AI team handoff: prediction service integration v1

## Scope and ownership

This file is for the HalalifyAI team implementing the Python/FastAPI side of
the integration. The companion [backend developer contract](BACKEND_INTEGRATION_CONTRACT_V1.md)
defines the Node team's work and the shared JSON shapes. Keep both documents
aligned. The HTTP route described here is not implemented yet.

The AI team owns request validation, reconstruction of the model features,
loading and checking the two saved packages, prediction, response mapping,
internal service authentication, API documentation, and AI-side tests. The
Node team owns historical data ingestion, the dated universe, SPY data,
provenance generation, its AI client, and the public frontend endpoint.

## Existing inference boundary

`src/model_training/phase9_prediction.py::predict_phase9` already predicts
from a Pandas table containing `ticker`, `session_date`, `adjusted_close`,
`volume`, and a repeated `spy_return`, plus a decision date and expected ticker
set. It reconstructs 17 return and seven risk features and returns a ranked
list. Keep its package hash checks, class order, and tie rule. The HTTP route
adapts the new compact JSON format to this existing function; it does not
retrain either model.

The saved return package is `phase9_return_v1` and the saved risk package is
`phase9_risk_v1`. These internal identities remain in package manifests. The
HTTP response uses product aliases `return-predictor-v1` and
`risk-predictor-v1`; the mapping must be explicit and checked against the
loaded package identities.

## Internal endpoint

Implement `POST /internal/v1/market-predictions`. Accept only
`contract_version: "market-prediction-v1"`. The request has these top-level
fields:

| Field | Expected value |
| --- | --- |
| `as_of_session` | Latest completed exchange session used for prediction. |
| `universe` | `version` and 45–50 unique approved `tickers`. |
| `bars` | One stock record per ticker and session: `ticker`, `session_date`, `adjusted_close`, `volume`. |
| `benchmark` | `ticker: "SPY"` and one `{session_date, return}` per session. |
| `provenance` | `provider`, `feed`, `adjustment`, `price_basis`, `dataset_version`, `available_at`. |

The full illustrative JSON request and response are in the backend developer
contract. That example has only two tickers and one bar, so it must fail real
inference validation.

## Request validation and adaptation

Before calling `predict_phase9`, the route should:

1. Reject unsupported contract versions and unexpected or missing required
   fields. Validate ISO dates and the timezone-aware `available_at` timestamp.
2. Validate `universe.tickers`: unique supported symbols, 45–50 active peers,
   and a nonempty dated version. Do not silently remove missing tickers.
3. Validate bars: unique ticker/date keys, chronological sessions, positive
   finite adjusted closes, finite nonnegative volumes, exactly the required
   universe on the decision date, and complete 61-session history for each
   active peer. Use the existing exchange-calendar checks in feature
   reconstruction as the final guard.
4. Validate `benchmark.ticker == "SPY"`. Require one dated return per supplied
   exchange session. Reject duplicates, gaps, nonfinite returns, and returns
   at or below -1. Only the first supplied date may have a null return when
   its previous SPY close is unavailable.
5. Validate provenance against an agreed allowlist of supported provider,
   feed, adjustment, and price-basis combinations. Require
   `price_basis == "all_adjusted_close"` and an identified dataset version.
   Check that `available_at` follows the close of `as_of_session`. Do not
   treat the sender's declaration alone as independent proof of its source.
6. Join `benchmark.returns` to `bars` on `session_date`, rejecting unmatched
   dates. Create the five-column Pandas table expected by `predict_phase9`.
   Pass `as_of_session` as the decision date and `universe.tickers` as a set.

Do not fetch provider market data inside the prediction route. The Node
backend supplies the historical panel. Do not accept intraday prices in place
of completed daily adjusted closes.

## Response mapping

Wrap the existing prediction result in the shared `market-prediction-v1`
response. Echo `as_of_session` and the universe version, include the actual
`peer_count`, and generate a `request_id` and UTC `generated_at`. Preserve all
class names, probabilities, rank scores, and ranks returned by the existing
inference function. The output must remain sorted by return rank; exact score
ties use ascending ticker.

Use `data_cutoff: "after_close"`, `horizon_trading_sessions: 20`, and
`model_validation_status: "development"`. The latter reflects existing
development evidence, not a live accuracy guarantee. Keep this mapping tied
to package metadata: do not silently upgrade the status when a model file or
API alias changes. Probabilities are uncalibrated. The rank score
`P(Higher) - P(Lower)` is not a percentage-return forecast.

Do not add Shariah compliance, portfolio weights, user risk preference, or
expected percentage returns to this route.

## Failures and service operation

Return a stable, safe error code and no prediction payload when validation
fails. Use 422 for malformed, incomplete, or inconsistent inputs; 503
`INPUT_UNAVAILABLE` when a required verified data basis is unavailable; and
503 `MODEL_UNAVAILABLE` for absent or mismatched model packages. Agree on
the exact error-body schema with the Node developer before the client is
finalized. Do not fall back to momentum or trailing volatility.

Protect the internal route with an agreed service-to-service authentication
method. Keep the AI service URL and credentials in environment configuration,
not in the request body or repository. Avoid logging full market panels;
log the request ID, contract version, session, universe version, peer count,
latency, and safe error code. Document the endpoint in FastAPI's generated
OpenAPI schema.

## Verification and delivery to the Node team

The AI-side work is ready for handoff when:

- [ ] A valid, verified historical 61-session fixture produces the expected
      stock set and deterministic model outputs.
- [ ] The response matches the shared contract, with correct product aliases,
      metadata, and 1-through-N ranks.
- [ ] Missing stock bars, missing SPY dates, duplicate rows, invalid values,
      wrong versions, and unsupported provenance fail with documented codes.
- [ ] Missing or modified model packages fail without fallback predictions.
- [ ] Internal authentication and the FastAPI OpenAPI schema are documented.
- [ ] The Node developer receives a valid sample request, sample response,
      base URL configuration, authentication instructions, and error schema.

Historical fixtures test interface and reproducibility. They do not establish
new predictive accuracy. Live integration also depends on the Node team
providing a compatible adjusted-price panel, SPY series, dated universe, and
truthful source and availability metadata.
