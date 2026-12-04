import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.phase9_contract import (
    INTERNAL_PREDICTION_PATH, PREDICTION_INPUT_INVALID, INPUT_UNAVAILABLE, MODEL_UNAVAILABLE,
)
from test_phase9_adapter import historical_request


@pytest.fixture
def client(historical_request, monkeypatch):
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", "fixture-token-" + "a" * 32)
    payload, _ = historical_request
    monkeypatch.setattr(app.state, "prediction_supported_tickers", frozenset(payload.universe.tickers), raising=False)
    monkeypatch.setattr(app.state, "prediction_approved_sources", frozenset({("alpaca", "sip", "all")}), raising=False)
    return TestClient(app, headers={"Authorization": "Bearer fixture-token-" + "a" * 32}), payload.model_dump(mode="json", by_alias=True)


def test_valid_route_reaches_real_inference(client, caplog):
    import logging
    import json
    caplog.set_level(logging.INFO, logger="halalify.predictions")
    http, payload = client
    payload["bars"].sort(key=lambda row: (row["session_date"], row["ticker"]))
    response = http.post(INTERNAL_PREDICTION_PATH, json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["universe"]["peer_count"] == 50
    assert {row["ticker"] for row in body["predictions"]} == set(payload["universe"]["tickers"])
    assert [row["return_rank"] for row in body["predictions"]] == list(range(1, 51))
    record = json.loads(next(r.message for r in caplog.records if r.name == "halalify.predictions"))
    assert record["request_id"] == body["request_id"] == response.headers["x-request-id"]
    assert record["peer_count"] == 50
    assert record["session"] == payload["as_of_session"]
    assert "adjusted_close" not in caplog.text and "Authorization" not in caplog.text


@pytest.mark.parametrize("case,code,status", [
    ("shape", PREDICTION_INPUT_INVALID, 422),
    ("panel", PREDICTION_INPUT_INVALID, 422),
    ("config", INPUT_UNAVAILABLE, 503),
    ("model", MODEL_UNAVAILABLE, 503),
    ("feature_input", PREDICTION_INPUT_INVALID, 422),
])
def test_route_failures_are_safe(client, monkeypatch, case, code, status):
    http, payload = client
    payload["bars"].sort(key=lambda row: (row["session_date"], row["ticker"]))
    if case == "shape": payload["contract_version"] = "wrong"
    elif case == "panel": payload["bars"].pop()
    elif case == "config": monkeypatch.setattr(app.state, "prediction_approved_sources", frozenset())
    elif case == "feature_input":
        for row in payload["benchmark"]["returns"]:
            row["return"] = 0.0
    else:
        import src.api.phase9_route as route
        def unavailable(*args):
            raise FileNotFoundError("secret-local-package-path")
        monkeypatch.setattr(route, "predict_market_panel", unavailable)
    response = http.post(INTERNAL_PREDICTION_PATH, json=payload)
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"contract_version", "request_id", "error"}
    assert body["error"]["code"] == code
    assert "secret-local-package-path" not in response.text
