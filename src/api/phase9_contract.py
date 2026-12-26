"""Frozen HTTP constants for the Phase 9 prediction integration.

The API schemas, route, service wrapper, and tests must import these values
instead of repeating integration-facing string literals.
"""

from types import MappingProxyType
from typing import Final, Mapping


CONTRACT_VERSION: Final = "market-prediction-v1"
INTERNAL_PREDICTION_PATH: Final = "/internal/v1/market-predictions"
MODEL_VALIDATION_STATUS: Final = "development"

# Internal package identities remain the names recorded in package manifests.
RETURN_PACKAGE_VERSION: Final = "phase9_return_v1"
RISK_PACKAGE_VERSION: Final = "phase9_risk_v1"

# These aliases are the only model names exposed by the HTTP response.
RETURN_MODEL_ALIAS: Final = "return-predictor-v1"
RISK_MODEL_ALIAS: Final = "risk-predictor-v1"

PREDICTION_INPUT_INVALID: Final = "PREDICTION_INPUT_INVALID"
INPUT_UNAVAILABLE: Final = "INPUT_UNAVAILABLE"
MODEL_UNAVAILABLE: Final = "MODEL_UNAVAILABLE"
SERVICE_UNAUTHORIZED: Final = "SERVICE_UNAUTHORIZED"
SERVICE_AUTH_UNAVAILABLE: Final = "SERVICE_AUTH_UNAVAILABLE"

ERROR_CODES: Final = (
    PREDICTION_INPUT_INVALID,
    INPUT_UNAVAILABLE,
    MODEL_UNAVAILABLE,
    SERVICE_UNAUTHORIZED,
    SERVICE_AUTH_UNAVAILABLE,
)

ERROR_STATUS_BY_CODE: Final[Mapping[str, int]] = MappingProxyType(
    {
        PREDICTION_INPUT_INVALID: 422,
        INPUT_UNAVAILABLE: 503,
        MODEL_UNAVAILABLE: 503,
        SERVICE_UNAUTHORIZED: 401,
        SERVICE_AUTH_UNAVAILABLE: 503,
    }
)

# Frozen JSON envelope:
# {
#   "contract_version": "market-prediction-v1",
#   "request_id": "<UUID string or null>",
#   "error": {"code": "<stable code>", "message": "<safe message>"}
# }
ERROR_BODY_FIELDS: Final = ("contract_version", "request_id", "error")
ERROR_OBJECT_FIELDS: Final = ("code", "message")
