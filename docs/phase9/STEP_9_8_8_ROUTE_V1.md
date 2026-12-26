# Phase 9.8.8 prediction route

`POST /internal/v1/market-predictions` is registered by `src/api/main.py`.
`src/api/phase9_route.py` orchestrates schemas, panel validation, benchmark
and provenance validation, adaptation, inference, and response mapping.

Malformed request bodies and invalid panels receive the frozen error envelope
with HTTP 422 and `PREDICTION_INPUT_INVALID`. Missing approved serving-data
configuration receives HTTP 503 and `INPUT_UNAVAILABLE`. Model/package loading,
verification, or inference/output failures receive HTTP 503 and
`MODEL_UNAVAILABLE`. Responses do not contain exception text or predictions
when a failure occurs. Non-prediction validation keeps FastAPI's normal handler.

For this step, the application composition supplies two explicit state values:

- `app.state.prediction_supported_tickers`: the approved ticker collection.
- `app.state.prediction_approved_sources`: approved `(provider, feed, adjustment)` tuples.

These application-state overrides are optional; Step 9.8.9 supplies environment
configuration and Bearer authentication as documented in
[service operation](STEP_9_8_9_SERVICE_OPERATION_V1.md). Missing or empty policy
disables prediction with HTTP 503. Test policy does not approve live sources.

The focused route test submits a 61-session, 50-stock historical fixture to the
real inference service and verifies ticker coverage and ranks. Separate checks
exercise malformed contract versions, missing stock rows, missing source
configuration, and a model-unavailable failure without leaking exception text.
The historical availability timestamp in that test is illustrative shape data,
not evidence of the provider's original delivery time.
