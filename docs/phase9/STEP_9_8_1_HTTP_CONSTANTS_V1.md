# Phase 9.8.1 HTTP constants and error envelope

The frozen integration constants are defined once in
`src/api/phase9_contract.py`. Later Phase 9 API schemas, routing, service code,
and tests must import these constants instead of repeating their string values.

The accepted contract version is `market-prediction-v1`; the internal route is
`POST /internal/v1/market-predictions`; and every successful response reports
the model validation status as `development`. The internal package identities
remain `phase9_return_v1` and `phase9_risk_v1`. Only their API-facing aliases
are `return-predictor-v1` and `risk-predictor-v1`.

## Frozen error schema

An error response contains no prediction payload and has exactly this shape:

```json
{
  "contract_version": "market-prediction-v1",
  "request_id": "UUID string when available, otherwise null",
  "error": {
    "code": "PREDICTION_INPUT_INVALID",
    "message": "Safe human-readable summary"
  }
}
```

The stable code and status mappings are:

| HTTP status | Code | Meaning |
| --- | --- | --- |
| 422 | `PREDICTION_INPUT_INVALID` | The submitted shape or values are malformed, incomplete, or inconsistent. |
| 503 | `INPUT_UNAVAILABLE` | A required verified serving-data basis is unavailable. |
| 503 | `MODEL_UNAVAILABLE` | A required package is absent, modified, incompatible, or cannot be loaded. |

The message must be safe for the backend caller and must not contain a market
panel, credential, local filesystem path, traceback, or serialized model
content. Step 9.8.9 extends the code set with 401 `SERVICE_UNAUTHORIZED` and
503 `SERVICE_AUTH_UNAVAILABLE`, preserving the same envelope. See
[service operation](STEP_9_8_9_SERVICE_OPERATION_V1.md).
