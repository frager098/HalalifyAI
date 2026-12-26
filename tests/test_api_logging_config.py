"""Exercise the actual startup config without changing pytest's own loggers."""

import json
import subprocess
import sys


def test_startup_logging_emits_one_safe_prediction_event():
    script = '''
import json
import logging
import os
from uvicorn import Config
from fastapi.testclient import TestClient
from src.api.main import app
from src.api.phase9_contract import INTERNAL_PREDICTION_PATH

Config(app, log_config="configs/api_logging.json").configure_logging()
assert logging.getLogger("halalify.predictions").isEnabledFor(logging.INFO)
assert not logging.getLogger("unrelated.library").isEnabledFor(logging.INFO)
assert logging.getLogger("uvicorn.error").isEnabledFor(logging.INFO)
token = "test-only-token-" + "x" * 40
os.environ["AI_INTERNAL_SERVICE_TOKEN"] = token
response = TestClient(app).post(INTERNAL_PREDICTION_PATH,
    headers={"Authorization": "Bearer " + token},
    json={"private_body_marker": "never-log-this"})
assert response.status_code == 422
print(json.dumps({"response_request_id": response.json()["request_id"]}))
'''
    result = subprocess.run([sys.executable, "-c", script], capture_output=True,
                            text=True, timeout=60, check=True)
    lines = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    events = [line for line in lines if "error_code" in line]
    assert len(events) == 1
    assert events[0]["error_code"] == "PREDICTION_INPUT_INVALID"
    assert events[0]["request_id"] == lines[-1]["response_request_id"]
    output = result.stdout + result.stderr
    assert "private_body_marker" not in output
    assert "never-log-this" not in output
    assert "test-only-token-" not in output
