"""Final HTTP gate; historical inference evidence, not a performance test."""

from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.phase9_contract import INTERNAL_PREDICTION_PATH
from src.api.phase9_schemas import PredictionResponse
from test_phase9_adapter import historical_request


@pytest.fixture(scope="module")
def gate_payload():
    request, _ = historical_request.__wrapped__()
    payload = request.model_dump(mode="json", by_alias=True)
    payload["bars"].sort(key=lambda row: (row["session_date"], row["ticker"]))
    return payload


@pytest.fixture
def gate_client(gate_payload, monkeypatch):
    token = "fixture-only-" + "z" * 40
    monkeypatch.setenv("AI_INTERNAL_SERVICE_TOKEN", token)
    monkeypatch.setattr(app.state, "prediction_supported_tickers", frozenset(gate_payload["universe"]["tickers"]), raising=False)
    monkeypatch.setattr(app.state, "prediction_approved_sources", frozenset({("alpaca", "sip", "all")}), raising=False)
    return TestClient(app, headers={"Authorization": "Bearer " + token})


def test_complete_endpoint_is_deterministic_and_matches_package_fixtures(gate_client, gate_payload):
    first = gate_client.post(INTERNAL_PREDICTION_PATH, json=gate_payload)
    second = gate_client.post(INTERNAL_PREDICTION_PATH, json=gate_payload)
    assert first.status_code == second.status_code == 200
    body = first.json()
    PredictionResponse.model_validate_json(first.content)
    assert body["predictions"] == second.json()["predictions"]
    assert body["request_id"] != second.json()["request_id"]
    assert body["universe"] == {"version": gate_payload["universe"]["version"], "peer_count": 50}
    aapl = next(row for row in body["predictions"] if row["ticker"] == "AAPL")
    for task in ("return", "risk"):
        expected = json.loads(Path(f"reports/model_evaluation/phase9_{task}_package_v1/fixture_expected.json").read_text())
        np.testing.assert_allclose(list(aapl[f"{task}_probabilities"].values()),
                                   expected["probabilities"], atol=1e-12, rtol=0)


def test_published_samples_are_intact_and_reproduce_predictions(gate_client):
    import hashlib
    root = Path("backend_contract/phase9_integration_v1")
    manifest = json.loads((root / "manifest.json").read_text())
    for name, digest in manifest["files"].items():
        # Hash canonical UTF-8/LF text so Windows Git checkout conversion is harmless.
        content = (root / name).read_text(encoding="utf-8")
        assert hashlib.sha256(content.encode("utf-8")).hexdigest() == digest
    payload = json.loads((root / "request.json").read_text())
    expected = json.loads((root / "response.json").read_text())
    actual = gate_client.post(INTERNAL_PREDICTION_PATH, json=payload)
    assert actual.status_code == 200, actual.text
    PredictionResponse.model_validate_json(actual.content)
    assert actual.json()["predictions"] == expected["predictions"]
    assert len(payload["bars"]) == manifest["stock_rows"] == 3050
    assert len(payload["benchmark"]["returns"]) == manifest["sessions"] == 61


@pytest.mark.parametrize("case", [
    "wrong_version", "malformed_date", "missing_peer", "history_gap",
    "duplicate_bar", "missing_spy", "duplicate_spy", "unsupported_feed",
    "wrong_basis", "before_close", "negative_volume", "zero_price",
    "nonfinite_number", "invalid_features",
])
def test_representative_bad_inputs_fail_without_predictions(gate_client, gate_payload, case):
    payload = deepcopy(gate_payload)
    if case == "wrong_version": payload["contract_version"] = "wrong"
    elif case == "malformed_date": payload["as_of_session"] = "2024-02-30"
    elif case == "missing_peer": payload["bars"] = [row for row in payload["bars"] if row["ticker"] != "AAPL"]
    elif case == "history_gap": payload["bars"].pop(0)
    elif case == "duplicate_bar": payload["bars"].insert(0, payload["bars"][0])
    elif case == "missing_spy": payload["benchmark"]["returns"].pop()
    elif case == "duplicate_spy": payload["benchmark"]["returns"].append(payload["benchmark"]["returns"][0])
    elif case == "unsupported_feed": payload["provenance"]["feed"] = "not-approved"
    elif case == "wrong_basis": payload["provenance"]["price_basis"] = "unadjusted"
    elif case == "before_close": payload["provenance"]["available_at"] = "2024-05-30T19:00:00Z"
    elif case == "negative_volume": payload["bars"][0]["volume"] = -1
    elif case == "zero_price": payload["bars"][0]["adjusted_close"] = 0
    elif case == "nonfinite_number": payload["bars"][0]["adjusted_close"] = float("inf")
    elif case == "invalid_features":
        for row in payload["benchmark"]["returns"]: row["return"] = 0.0
    # Send raw JSON to exercise non-standard Infinity rejection by the schema.
    response = gate_client.post(INTERNAL_PREDICTION_PATH,
        content=json.dumps(payload), headers={"Content-Type": "application/json"})
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "PREDICTION_INPUT_INVALID"
    assert set(response.json()) == {"contract_version", "request_id", "error"}


@pytest.mark.parametrize("task", ["return", "risk"])
@pytest.mark.parametrize("case", ["missing", "changed"])
def test_missing_or_changed_artifact_fails_before_loading(gate_client, gate_payload, monkeypatch, task, case):
    original = Path.read_bytes
    def read_bytes(path):
        if path.name == f"{task}_model.joblib":
            if case == "missing": raise FileNotFoundError("private-package-location")
            return original(path) + b"simulated-corruption"
        return original(path)
    # Inject the filesystem condition into the real hash-check path. Originals
    # remain untouched and no deserialization of corrupt data is attempted.
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    response = gate_client.post(INTERNAL_PREDICTION_PATH, json=gate_payload)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"
    assert set(response.json()) == {"contract_version", "request_id", "error"}
    assert "private-package-location" not in response.text
