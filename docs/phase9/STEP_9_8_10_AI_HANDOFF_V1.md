# Phase 9.8.10 AI service integration handoff

This is the current implementation handoff. The earlier AI and backend v1
handoff documents remain design snapshots (their hashes are recorded in the
serving contract). Their statements that the AI route is unimplemented are
historical. Node ingestion, the Node client, and the public backend route still
require backend implementation and verification.

## Connection settings

The implemented endpoint is `POST /internal/v1/market-predictions`.
Use `contract_version: market-prediction-v1`. The Node developer should configure
`AI_SERVICE_BASE_URL`, for example `http://127.0.0.1:8000` only when both services
run locally on the same host. For containers or deployed hosts, use the actual
reachable service address. A deployed URL has not been assigned here.

Send `Authorization: Bearer <token>` using the private token shared with
the AI service's `AI_INTERNAL_SERVICE_TOKEN`. Do not send credentials to the
browser or log them. Use a bounded client timeout (a suggested starting value
is `AI_SERVICE_TIMEOUT_MS=30000`; validate it against deployment measurements).
Do not substitute fallback predictions on timeout or service failure.

See [service configuration](STEP_9_8_9_SERVICE_OPERATION_V1.md) for startup,
logging, credentials, and explicit ticker/source policy. There is no default
production source approval. The serving contract is
`configs/phase9_serving_contract_v1.json`; the legacy-named inference v1 JSON is
the frozen feature specification, verified before inference.

## Complete historical samples

The files under `backend_contract/phase9_integration_v1/` contain:

- `request.json`: 3,050 stock bars for 50 tickers, 61 SPY returns, ending
  2024-05-30. Rows are chronological by session then ticker.
- `response.json`: the full 50-stock response produced by the authenticated
  in-process HTTP route using the real saved packages. Request ID and generation
  time are illustrative run metadata and change on replay; predictions match.
- `manifest.json`: dataset identity, scope, counts, and sample SHA-256 digests
  calculated from UTF-8 text with LF line endings.

The source dataset's frozen SHA-256 is checked before constructing the fixture.
The request's `available_at` is an illustrative after-close timestamp; original
provider arrival evidence is unavailable. This sample tests the interface and
reproducibility, not historical arrival provenance, live serving compatibility,
or predictive accuracy. The source triple in the test is a fixture-only policy.

For an isolated local historical replay, configure the sample's ticker list and
its source triple explicitly as **fixture policy**, with a test service token.
Do not replace a live deployment policy with test settings. Submit the JSON
file as the request body with `Content-Type: application/json` and the private
Authorization header. Compare prediction rows, not request IDs or timestamps.

The Node client must verify the contract/date/universe, exact ticker coverage,
peer count, ranks `1..N`, class names, finite probabilities and their totals.
Preserve ranking and scores. `P(Higher)-P(Lower)` is not a percentage return;
probabilities are uncalibrated and status remains `development`.

## Error envelope

```json
{
  "contract_version": "market-prediction-v1",
  "request_id": "server-generated-UUID",
  "error": {"code": "PREDICTION_INPUT_INVALID", "message": "Safe summary"}
}
```

| Status | Code | Action |
| --- | --- | --- |
| 401 | `SERVICE_UNAUTHORIZED` | Check Node credentials; no prediction. |
| 422 | `PREDICTION_INPUT_INVALID` | Repair the request/panel; includes features that cannot be calculated. |
| 503 | `INPUT_UNAVAILABLE` | Approved serving-data configuration is absent or unavailable. |
| 503 | `MODEL_UNAVAILABLE` | Package/specification/metadata check or model/output operation failed. |
| 503 | `SERVICE_AUTH_UNAVAILABLE` | AI server credential configuration is unavailable. |

Failures contain no prediction payload. `X-Request-ID` matches the body;
`X-AI-Error-Code` identifies failures. Never expose service configuration or
raw errors in the frontend. Authentication and schemas are described at `/docs`
and `/openapi.json`. `/health` checks the process, not serving readiness.

## Gate verification and scope

`tests/test_phase9_integration_gate.py` covers repeated real inference,
package fixture agreement, published sample replay, invalid versions/dates,
missing peers/history, duplicate bars, missing/duplicate SPY, unsupported
provenance, invalid values, unavailable features, and missing/changed return
and risk artifacts. Package faults are injected into real filesystem reads;
original model files are never changed. Existing operation tests cover auth,
configuration, logging, and OpenAPI. No model fitting occurs.

Run from the repository root in Bash with the virtual environment active:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m pytest tests/test_phase9_integration_gate.py tests/test_phase9_operation.py tests/test_api_logging_config.py tests/test_phase9_route.py tests/test_phase9_service.py tests/test_phase9_adapter.py tests/test_phase9_response.py tests/test_phase9_api_schemas.py tests/test_phase9_api_contract.py tests/test_phase9_panel_validation.py tests/test_phase9_benchmark_validation.py tests/test_api_health.py -q -p no:cacheprovider
```

The full test suite needs the frozen local dataset and model packages; normal
API serving and published sample replay need only the runtime artifacts.
Deliver both model package directories, both contracts, and required metadata
at the locations recorded in the serving contract. Their distribution channel
and production serving-source approval remain deployment decisions. Shariah
screening and portfolio construction are outside this endpoint.

## Execution and inspection result — 2026-12-04

The combined command above completed with **130 passed**, including 20 cases
in the final-gate module. One existing Starlette/AnyIO deprecation warning
remains. `git diff --check` passed. Published sample hashes were verified and
their prediction rows reproduced through the authenticated real inference
route. The frozen feature-specification and both original model SHA-256 values
remain unchanged. Sample JSON contains no service credentials.

The verification uses FastAPI TestClient and fixture-only policy. It does not
claim Node-to-AI network integration or a deployment test with live provider
data. No additional implementation fault was found in this gate. Keep the
production source allowlist unapproved until its serving-data basis is checked.
