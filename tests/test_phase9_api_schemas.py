from copy import deepcopy

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.api.phase9_contract import (
    CONTRACT_VERSION, INTERNAL_PREDICTION_PATH, MODEL_VALIDATION_STATUS,
    PREDICTION_INPUT_INVALID, RETURN_MODEL_ALIAS, RISK_MODEL_ALIAS,
)
from src.api.phase9_schemas import (
    PredictionRequest, PredictionResponse, PredictionErrorResponse,
)


def request_shape():
    # Structural fixture only; full panel eligibility is a later step.
    return {
        "contract_version": CONTRACT_VERSION, "as_of_session": "2024-05-30",
        "universe": {"version": "research-universe-v1", "tickers": ["AAPL"]},
        "bars": [{"ticker": "AAPL", "session_date": "2024-05-30",
                  "adjusted_close": 100, "volume": 200}],
        "benchmark": {"ticker": "SPY", "returns": [
            {"session_date": "2024-05-30", "return": None}]},
        "provenance": {"provider": "alpaca", "feed": "sip", "adjustment": "all",
                       "price_basis": "all_adjusted_close", "dataset_version": "fixture",
                       "available_at": "2024-05-30T20:15:00Z"},
    }


def test_request_parses_and_round_trips_without_mutation():
    payload = request_shape()
    original = deepcopy(payload)
    parsed = PredictionRequest.model_validate(payload)
    assert payload == original
    assert parsed.benchmark.returns[0].daily_return is None
    assert PredictionRequest.model_validate_json(parsed.model_dump_json(by_alias=True)) == parsed


@pytest.mark.parametrize("path,value", [
    (("contract_version",), "wrong"),
    (("as_of_session",), "2024-02-30"),
    (("as_of_session",), "20240530"),
    (("as_of_session",), 1717027200),
    (("provenance", "available_at"), "2024-05-30T20:15:00"),
    (("provenance", "available_at"), 1717027200),
    (("provenance", "unexpected"), True),
    (("universe", "tickers"), "AAPL"),
    (("bars", 0, "volume"), "200"),
    (("bars", 0, "volume"), True),
    (("bars", 0, "adjusted_close"), float("inf")),
    (("benchmark", "returns", 0, "return"), float("nan")),
    (("benchmark", "ticker"), "QQQ"),
])
def test_malformed_request_is_rejected(path, value):
    payload = request_shape()
    target = payload
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValidationError):
        PredictionRequest.model_validate(payload)


def test_missing_field_and_extra_top_level_field_are_rejected():
    for payload in ({}, {**request_shape(), "user_id": "unexpected"}):
        with pytest.raises(ValidationError):
            PredictionRequest.model_validate(payload)


def test_fastapi_returns_422_for_malformed_shape():
    app = FastAPI()

    @app.post(INTERNAL_PREDICTION_PATH)
    def shape_only(payload: PredictionRequest):
        return {"contract_version": payload.contract_version}

    client = TestClient(app)
    assert client.post(INTERNAL_PREDICTION_PATH, json=request_shape()).status_code == 200
    invalid = request_shape()
    invalid["as_of_session"] = "invalid"
    assert client.post(INTERNAL_PREDICTION_PATH, json=invalid).status_code == 422


def test_response_and_error_shapes():
    payload = {
        "contract_version": CONTRACT_VERSION,
        "request_id": "3ec63c74-fba2-4ba4-9748-c9df51067778",
        "generated_at": "2024-05-30T20:15:02Z", "as_of_session": "2024-05-30",
        "data_cutoff": "after_close", "horizon_trading_sessions": 20,
        "model_validation_status": MODEL_VALIDATION_STATUS,
        "models": {"return": RETURN_MODEL_ALIAS, "risk": RISK_MODEL_ALIAS},
        "universe": {"version": "fixture", "peer_count": 1},
        "predictions": [{"ticker": "AAPL", "return_class": "Middle",
                         "return_probabilities": {"Lower": 0.3, "Middle": 0.4, "Higher": 0.3},
                         "return_rank_score": 0, "return_rank": 1, "risk_class": "Low",
                         "risk_probabilities": {"Low": 0.5, "Medium": 0.3, "High": 0.2}}],
    }
    response = PredictionResponse.model_validate(payload)
    assert response.model_dump(mode="json", by_alias=True)["models"] == payload["models"]
    payload["predictions"][0]["risk_probabilities"]["High"] = 2
    with pytest.raises(ValidationError):
        PredictionResponse.model_validate(payload)
    error = {"contract_version": CONTRACT_VERSION, "request_id": None,
             "error": {"code": PREDICTION_INPUT_INVALID, "message": "Invalid request"}}
    PredictionErrorResponse.model_validate(error)
    with pytest.raises(ValidationError):
        PredictionErrorResponse.model_validate({**error, "predictions": []})
