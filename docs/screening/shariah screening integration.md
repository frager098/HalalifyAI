# Shariah screening integration

HalalifyAPI serves the browser's screening requests. It calls one HalalifyAI endpoint per request for the registered universe. HalalifyAI reads the validated monthly snapshot from SQLite. A separate watcher on the AI host refreshes it even when nobody opens the Screening page.

The AI endpoint and watcher are implemented and tested locally. The HalalifyAPI route below is the backend implementation handoff. The prediction route retains its existing contract. Portfolio eligibility follows the portfolio branch's approved methodology and historical evidence requirements.

## Delivery checklist

Deploy an integrated HalalifyAI revision containing the following paths. The integration owner should supply the exact Git revision or deployment image. For a pre-merge rollout, request the selective transfer patch against the intended receiving branch rather than deploying the entire screening branch.

| Path | Purpose |
| --- | --- |
| `src/api/main.py` | Registers the screening router alongside the prediction router on the integration branch |
| `src/api/halal_terminal_screening.py` | Authenticated FastAPI endpoint |
| `src/screening/halal_terminal.py` | GitHub refresh, CSV validation, SQLite cache and FTSE verdicts |
| `configs/screening_universe.json` | Approved ticker list, currently 50 stocks |
| `requirements.txt` | Existing dependency pins from the receiving branch |
| `tests/test_screening_halal_terminal.py` | Screening regression tests for the pre-deployment check |
| `docs/screening/shariah screening integration.md` and `docs/screening/halal_terminal.md` | Backend handoff and source methodology |

The backend developer also needs the actual reachable AI base URL, the existing prediction service bearer secret through the project's secret manager, and access to the HalalifyAPI stock catalog for metadata enrichment. Use the existing service settings where configured. The Phase 9 handoff calls the base URL setting `AI_SERVICE_BASE_URL`. The AI process reads the secret from `AI_INTERNAL_SERVICE_TOKEN`, which must contain at least 32 characters without whitespace. The browser uses normal HalalifyAPI authentication. Keep the AI service URL and bearer secret in server configuration.

Screening can bootstrap its own cache from GitHub with outbound HTTPS access to `api.github.com` and `raw.githubusercontent.com`. The same release can also be seeded from a pinned CSV when outbound access is unavailable. The screening runtime uses the existing dependencies and the generated SQLite cache. If the same service deployment serves predictions, retain its existing return and risk packages, frozen dataset metadata, and approved ticker and source configuration. Those belong to the Phase 9 deployment. [Phase 9 backend integration contract](https://github.com/frager098/HalalifyAI/blob/develop/docs/phase9/BACKEND_INTEGRATION_CONTRACT_V1.md)

## Deploy and operate HalalifyAI

1. From the integrated repository root, use the receiving branch's Python 3.12 environment and install its pinned requirements.

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Mount a persistent directory at `data/interim/screening/` relative to the repository root. Both processes must see the same `halal_terminal.sqlite3` file. The watcher needs write access. Give the API read access. Keep the SQLite file on local persistent storage shared by the two processes on the same AI host. The endpoint reads the default path. The CLI's `--cache` option is useful for isolated tests.
3. Set `AI_INTERNAL_SERVICE_TOKEN` for the AI service through the existing secret manager. Start the API with the existing service manager and deploy it behind the AI HTTPS endpoint. If the deployment already runs this FastAPI app, redeploy that app with the screening router registered. This example assumes a reverse proxy on the same host. For containers, use the existing private listener configuration.

   ```bash
   python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
   ```

4. Check or seed the cache, then supervise one long-running watcher in the same environment as the API. Configure the service manager to restart it after failures and host reboots.

   ```bash
   python -m src.screening.halal_terminal --latest
   python -m src.screening.halal_terminal --watch
   ```

   The one-time command is an optional deployment check. The watcher runs a check at startup, then every 24 hours. It retries a failure in one hour. The watcher looks up the latest Git commit touching the CSV and reads the file pinned to that commit. A rejected or missing release leaves the previous validated snapshot available. Monitor both the watcher and the authenticated screening endpoint. `GET /health` checks the FastAPI process.

### Optional pinned seed

For an offline seed, place the original CSV under the ignored `data/raw/screening/` directory. The following example uses the verified 1 December 2026 release. Use the listed digest to check the downloaded bytes. For the November release, use the corresponding date, revision and digest in the [verified source test](halal_terminal.md). [Pinned December CSV](https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/5db6f3ccd4149516fa50073655ad873e80b3ff87/data/sp500-compliance.csv)

```bash
python -m src.screening.halal_terminal --published-on 2026-12-01 --revision 5db6f3ccd4149516fa50073655ad873e80b3ff87 --csv data/raw/screening/sp500-compliance-2026-12-01.csv --sha256 c8dca7438380b2ce7d77f5d889825b51215ae35a173a18851db57c81f332ae00
```

A seed makes that release available immediately. Start the watcher once the host can reach GitHub. The API reports whether the selected release is current, older, or unavailable. The publisher controls its release timing and path.

## Implement the HalalifyAPI route

| Caller | Method and path | Authentication |
| --- | --- | --- |
| Browser to HalalifyAPI | `GET /api/v1/screening` | Existing application authentication |
| HalalifyAPI to HalalifyAI | `GET /fyp/screening/halal-terminal` | `Authorization: Bearer <AI_INTERNAL_SERVICE_TOKEN>` |

1. Mount the screening handler under the existing `/api/v1` router and use the backend's existing authentication, query validation, and error middleware. Accept optional `as_of=YYYY-MM-DD`. Validate that the supplied value is a calendar date. Omit the query parameter for the current UTC date.
2. Make one server-side request to the configured AI base URL using the fixed AI path. Forward only the validated `as_of` parameter, and add the server-side bearer token. Use a bounded timeout from the existing service client configuration.
3. Validate the AI response shape before returning it. The successful AI response is the `data` object shown below before catalog enrichment. The AI returns one row per registered ticker, in configured order. Preserve the snapshot metadata and every company field, including the full `provider_record`.
4. Join the stock catalog by ticker in one lookup. Add `stock_id` and `sector`. Use the catalog's display name when available, then the AI-supplied name. Preserve the CSV name under `provider_record.name`. Keep the company's position and row even if the catalog has no match, with null for missing catalog fields.
5. Use the existing `ApiResponse` success envelope and send `Cache-Control: no-store`. The screening response's lookup date and the prediction response's trading session should each be labelled when shown together. Treat provider text as plain text when rendering it.

### Success response

HTTP `200`. This captured Intel example shows one company from the 50-row response. The stock ID, sector and display name use the supplied prediction response's catalog metadata. The snapshot and raw fields use the verified December CSV.

```json
{
  "success": true,
  "statusCode": 200,
  "message": "Screening results retrieved successfully",
  "data": {
    "as_of": "2026-12-15",
    "provider": "Halal Terminal",
    "methodology": "Halal Terminal FTSE",
    "published_on": "2026-12-01",
    "release_revision": "5db6f3ccd4149516fa50073655ad873e80b3ff87",
    "release_state": "current_month",
    "source_url": "https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/5db6f3ccd4149516fa50073655ad873e80b3ff87/data/sp500-compliance.csv",
    "provider_url": "https://www.halalterminal.com/",
    "dataset_url": "https://github.com/goww7/sp500-shariah-compliance",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
    "refresh": {
      "status": "never_checked",
      "last_attempted_at": null,
      "last_successful_check_at": null
    },
    "companies": [
      {
        "stock_id": "aa8e8330-ab85-4fa9-8fdc-b5c255236e15",
        "ticker": "INTC",
        "name": "Intel Corporation Common Stock",
        "sector": "Semiconductors",
        "methodology": "Halal Terminal FTSE",
        "status": "Compliant",
        "provider_verdict": "compliant",
        "provider_record": {
          "symbol": "INTC",
          "name": "Intel Corporation",
          "overall_status": "compliant",
          "aaoifi": "compliant",
          "djim": "compliant",
          "ftse": "compliant",
          "msci": "compliant",
          "sp": "compliant",
          "purification_rate": "1.91",
          "as_of_date": "2026-12-01"
        },
        "screened_on": "2026-12-01",
        "published_on": "2026-12-01",
        "source_url": "https://raw.githubusercontent.com/goww7/sp500-shariah-compliance/5db6f3ccd4149516fa50073655ad873e80b3ff87/data/sp500-compliance.csv"
      }
    ]
  }
}
```

| Field | Meaning |
| --- | --- |
| `as_of` | Lookup date used to select the release |
| `provider`, `methodology` | Halal Terminal and Halal Terminal FTSE |
| `published_on`, `release_revision`, `source_url` | Release date in UTC, pinned Git revision, and exact source URL. All three are null when no release qualifies. Use the revision to identify same-day corrections. |
| `release_state` | `current_month`, `older_release`, or `unavailable`, relative to `as_of` |
| `provider_url`, `dataset_url`, `license_url` | Attribution links |
| `refresh` | Latest watcher state, also returned for historical lookups. Status is `never_checked`, `checking`, `checked`, or `failed`. Both timestamps are UTC or null. A successful check may find the same release. |
| `companies[].status` | `Compliant`, `Non-compliant`, or `Needs review`, based on FTSE. `questionable`, `insufficient_data`, and missing ticker results display `Needs review`. |
| `companies[].provider_verdict`, `provider_record` | Raw FTSE verdict and entire parsed CSV row. Both are null if the ticker has no provider row. CSV values are strings, including `purification_rate` when present. |
| `companies[].screened_on` | The stock's CSV screening date, or null when there is no provider row. The company also carries the selected `published_on` and `source_url`. |

Display the method and dated release alongside the verdicts. Show this attribution with links from the response. ?Screening data from Halal Terminal, S&P 500 Shariah Compliance Dataset, licensed under CC BY 4.0. Halalify filtered the dataset to its stock list.? Describe any additional changes made for display. [Source methodology and attribution](halal_terminal.md)

### Failure and fallback behavior

| Condition | HalalifyAPI behavior |
| --- | --- |
| Current month unavailable, or refresh fails after a validated release was cached | Return `200` with the selected release and original dates. Use the AI's `release_state` and `refresh.status` to show freshness. |
| No release qualifies for the requested date | Return `200` with `release_state: unavailable` and all registered stocks as `Needs review`. |
| Invalid browser query or missing browser credentials | Use the backend's existing validation or authentication error. |
| AI returns `401` | Check the server-to-server secret. Log the internal authentication failure without the token. Return a sanitized `503` to the browser. |
| AI returns `422` | Treat this as an integration error after local query validation. Log the upstream status and return a sanitized `503`. |
| AI returns `503`, times out, returns an invalid payload, or is unreachable | Return a sanitized `503` through the existing backend error middleware. |

For example, the backend can return the following body for an upstream outage without including AI exception details.

```json
{
  "success": false,
  "statusCode": 503,
  "message": "Screening service is temporarily unavailable"
}
```

The AI route's own errors use FastAPI's `detail` field. They include HTTP `401` with `WWW-Authenticate: Bearer` for missing or invalid credentials and HTTP `503` for unreadable data or unavailable server authentication. HalalifyAPI should log the upstream status and avoid exposing upstream error bodies, credentials, or cache paths.

## Acceptance checks

- Smoke-test the AI from the backend host with the configured bearer token. Check HTTP `200`, `Cache-Control: no-store`, the expected ticker count and release revision. Verify an unauthenticated request returns `401` when the AI token is configured.
- Call HalalifyAPI with a normal app login. Verify the success envelope, a catalog metadata match, and retention of an uncovered ticker or unmatched catalog row. Confirm malformed dates use the backend validation error.
- Replay a prior `as_of` date and check both the screening and publication dates. In staging, exercise an old release, an empty cache and an AI outage. Confirm only the outage becomes a service error.
- Restart the AI processes and confirm the watcher starts again and the same persisted snapshot is readable. Monitor stale or missing `refresh.last_attempted_at`. Escalate a recent successful check with `release_state: older_release` once the agreed publication grace period has elapsed.
- Confirm the prediction route still works with its existing contract and that portfolio eligibility uses the separate approved process.
