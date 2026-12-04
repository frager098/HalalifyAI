# Phase 9.8.9 service authentication and operation

The internal prediction endpoint requires `Authorization: Bearer <service-token>`.
Only the Node backend holds the client copy of this credential. Never send it
to the browser, put it in a request body, or commit it to Git. Use HTTPS outside
local development. Generate a random token of at least 32 characters and set
`AI_INTERNAL_SERVICE_TOKEN` to the same value in the AI service and backend
secret configuration. Restart/reconfigure both services when rotating it.

Missing or invalid client credentials return 401 `SERVICE_UNAUTHORIZED` with
`WWW-Authenticate: Bearer`. An absent, short, or whitespace-containing server
token disables prediction with 503 `SERVICE_AUTH_UNAVAILABLE`. Authentication
runs before body validation. The existing error envelope is preserved.

## Environment configuration

The AI service reads:

- `AI_INTERNAL_SERVICE_TOKEN`: private shared Bearer token, at least 32 characters.
- `AI_PREDICTION_TICKERS`: explicit approved comma-separated ticker symbols.
- `AI_PREDICTION_APPROVED_SOURCES`: JSON array of `[provider, feed, adjustment]`
  triples approved for serving. An empty list grants no source approval.

Use `.env.example` as the template. The process must receive exported variables,
or start from the repository root with:

```powershell
.\.venv-phases\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --env-file .env --log-config configs/api_logging.json
```

Plain `.env` files are not loaded automatically by this module. Keep source
approval truthful: do not populate the allowlist merely because a test used
a source triple. The route still checks the submitted 45–50 ticker roster
against the configured supported symbols; actual dated membership remains a
backend provenance responsibility. Empty policy returns 503 `INPUT_UNAVAILABLE`.
Malformed source JSON also fails closed with that code.

Set the backend's private AI base URL to the deployment's actual address.
No deployment URL is invented here. Provider data fetching remains in Node.

## Safe observability and OpenAPI

The startup command loads `configs/api_logging.json`, which enables
`halalify.predictions` at INFO and writes JSON events to stdout. Propagation is
disabled for this logger to avoid duplicate events. Uvicorn's server and access
logs remain enabled, while unrelated loggers inherit a WARNING root level.
Use the same application logger settings in any replacement hosting logging
configuration to capture the JSON event per completed prediction request.
It includes a server-generated request ID, accepted contract version, latency,
HTTP status and error code. After schema parsing, it also includes session,
universe version (limited to 128 characters), and declared peer count. Values
are JSON-escaped. No request body, bars, SPY series, probabilities, credentials,
or raw exception text is logged by this logger.

`X-Request-ID` matches the response body's request ID. Failed responses also
include `X-AI-Error-Code`. Configure any reverse proxy, tracing, and error
reporting tools to avoid capturing request bodies or authorization headers.

FastAPI `/docs` and `/openapi.json` describe the Bearer security scheme,
request and response schemas, and 401/422/503 error envelopes. `/` and `/health`
remain available without a service credential; `/health` is a process check,
not proof of model or serving-data readiness.

The token mechanism is implemented. The production provider/feed/adjustment
allowlist and artifact delivery channel remain explicit deployment decisions.
