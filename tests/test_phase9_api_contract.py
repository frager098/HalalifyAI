import json
from pathlib import Path

from src.api.phase9_contract import (
    CONTRACT_VERSION,
    ERROR_BODY_FIELDS,
    ERROR_CODES,
    ERROR_OBJECT_FIELDS,
    ERROR_STATUS_BY_CODE,
    INPUT_UNAVAILABLE,
    INTERNAL_PREDICTION_PATH,
    MODEL_UNAVAILABLE,
    MODEL_VALIDATION_STATUS,
    PREDICTION_INPUT_INVALID,
    RETURN_MODEL_ALIAS,
    RETURN_PACKAGE_VERSION,
    RISK_MODEL_ALIAS,
    RISK_PACKAGE_VERSION,
    SERVICE_UNAUTHORIZED, SERVICE_AUTH_UNAVAILABLE,
)


CONTRACT_PATH = Path("configs/phase9_serving_contract_v1.json")


def test_phase9_http_constants_match_runtime_contract() -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert CONTRACT_VERSION == contract["contract_version"]
    assert INTERNAL_PREDICTION_PATH == contract["http"]["path"]
    assert MODEL_VALIDATION_STATUS == contract["http"]["model_validation_status"]

    assert RETURN_PACKAGE_VERSION == contract["packages"]["return"]["internal_model_version"]
    assert RISK_PACKAGE_VERSION == contract["packages"]["risk"]["internal_model_version"]
    assert RETURN_MODEL_ALIAS == contract["packages"]["return"]["product_alias"]
    assert RISK_MODEL_ALIAS == contract["packages"]["risk"]["product_alias"]


def test_phase9_error_envelope_and_codes_are_frozen() -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert ERROR_BODY_FIELDS == ("contract_version", "request_id", "error")
    assert ERROR_OBJECT_FIELDS == ("code", "message")
    assert ERROR_CODES == (
        PREDICTION_INPUT_INVALID,
        INPUT_UNAVAILABLE,
        MODEL_UNAVAILABLE,
        SERVICE_UNAUTHORIZED, SERVICE_AUTH_UNAVAILABLE,
    )
    assert list(ERROR_CODES) == contract["errors"]["required_codes"]
    assert dict(ERROR_STATUS_BY_CODE) == {
        PREDICTION_INPUT_INVALID: contract["errors"]["validation_status"],
        INPUT_UNAVAILABLE: contract["errors"]["input_unavailable_status"],
        MODEL_UNAVAILABLE: contract["errors"]["model_unavailable_status"],
        SERVICE_UNAUTHORIZED: contract["errors"]["service_unauthorized_status"],
        SERVICE_AUTH_UNAVAILABLE: contract["errors"]["service_auth_unavailable_status"],
    }
    assert contract["errors"]["error_body_schema"] == {
        "top_level_fields": list(ERROR_BODY_FIELDS),
        "error_fields": list(ERROR_OBJECT_FIELDS),
        "request_id": "UUID string when available; otherwise null",
        "prediction_payload_allowed": False,
        "unexpected_fields_allowed": False,
    }
