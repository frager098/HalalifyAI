import json
import logging

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from src.api.main import app
from src.api.phase9_contract import INTERNAL_PREDICTION_PATH
from src.api.phase9_operation import serving_policy


TOKEN = "test-only-service-token-" + "x" * 32


@pytest.mark.parametrize("authorization", [None, "Bearer wrong", "Basic abc", "Bearer", "Bearer wrong extra"])
def test_missing_or_invalid_auth_is_rejected_before_body(monkeypatch, authorization):
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", TOKEN)
    headers = {} if authorization is None else {"Authorization": authorization}
    response = TestClient(app).post(INTERNAL_PREDICTION_PATH, content="invalid-json", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "SERVICE_UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("token", ["", "short", " " * 40])
def test_unconfigured_auth_fails_closed(monkeypatch, token):
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", token)
    response = TestClient(app).post(INTERNAL_PREDICTION_PATH, json={})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_AUTH_UNAVAILABLE"


def test_safe_logs_and_request_id(monkeypatch, caplog):
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", TOKEN)
    with caplog.at_level(logging.INFO, logger="halalify.predictions"):
        response = TestClient(app).post(INTERNAL_PREDICTION_PATH,
            headers={"Authorization": "Bearer " + TOKEN}, json={"private_panel_marker": "never-log-this"})
    assert response.status_code == 422
    record = json.loads(next(r.message for r in caplog.records if r.name == "halalify.predictions"))
    assert record["request_id"] == response.json()["request_id"] == response.headers["x-request-id"]
    assert record["error_code"] == "PREDICTION_INPUT_INVALID"
    assert TOKEN not in caplog.text and "private_panel_marker" not in caplog.text
    assert "never-log-this" not in caplog.text


def test_openapi_documents_bearer_and_errors():
    schema = app.openapi()
    endpoint = schema["paths"][INTERNAL_PREDICTION_PATH]["post"]
    assert {"InternalServiceBearer": []} in endpoint["security"]
    assert schema["components"]["securitySchemes"]["InternalServiceBearer"]["scheme"] == "bearer"
    assert {"401", "422", "503"}.issubset(endpoint["responses"])


def test_environment_policy_is_explicit(monkeypatch):
    monkeypatch.setenv("AI_PREDICTION_TICKERS", "AAPL, MSFT")
    monkeypatch.setenv("AI_PREDICTION_APPROVED_SOURCES", '[["fixture-provider","fixture-feed","all"]]')
    from fastapi import FastAPI
    request = Request({"type": "http", "app": FastAPI()})
    assert serving_policy(request) == (frozenset({"AAPL", "MSFT"}),
        frozenset({("fixture-provider", "fixture-feed", "all")}))
    monkeypatch.setenv("AI_PREDICTION_APPROVED_SOURCES", '["bad"]')
    with pytest.raises(ValueError):
        serving_policy(request)
