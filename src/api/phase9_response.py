"""Map checked inference output to the shared internal HTTP response."""

from datetime import datetime, timezone
from math import isclose
from uuid import uuid4

from src.api.phase9_contract import (
    CONTRACT_VERSION, MODEL_VALIDATION_STATUS, RETURN_PACKAGE_VERSION,
    RISK_PACKAGE_VERSION, RETURN_MODEL_ALIAS, RISK_MODEL_ALIAS,
)
from src.api.phase9_schemas import PredictionRequest, PredictionResponse


def map_prediction_response(request: PredictionRequest, result: dict) -> PredictionResponse:
    """Validate agreement and preserve the exact service ranking and values."""
    aliases = {"return": RETURN_MODEL_ALIAS, "risk": RISK_MODEL_ALIAS}
    if (result["session_date"] != request.as_of_session.isoformat()
            or result["decision_time"] != "after_close"
            or result["horizon_trading_sessions"] != 20
            or result["evidence_status"] != "development_only"
            or result["return_model_version"] != RETURN_PACKAGE_VERSION
            or result["risk_model_version"] != RISK_PACKAGE_VERSION
            or result["models"] != aliases):
        raise ValueError("Inference metadata does not match the response contract")
    rows = result["predictions"]
    tickers = [row["ticker"] for row in rows]
    if (len(tickers) != len(set(tickers)) or set(tickers) != set(request.universe.tickers)
            or len(tickers) != len(request.universe.tickers)):
        raise ValueError("Prediction tickers do not match the requested universe")
    if ([row["return_rank"] for row in rows] != list(range(1, len(rows) + 1))
            or rows != sorted(rows, key=lambda row: (-row["return_rank_score"], row["ticker"]))):
        raise ValueError("Invalid prediction ranking")
    response = PredictionResponse.model_validate({
        "contract_version": CONTRACT_VERSION,
        "request_id": uuid4(), "generated_at": datetime.now(timezone.utc),
        "as_of_session": request.as_of_session, "data_cutoff": "after_close",
        "horizon_trading_sessions": 20,
        "model_validation_status": MODEL_VALIDATION_STATUS,
        "models": aliases,
        "universe": {"version": request.universe.version, "peer_count": len(rows)},
        "predictions": rows,
    })
    for row in response.predictions:
        ret = row.return_probabilities.model_dump()
        risk = row.risk_probabilities.model_dump()
        if (not isclose(sum(ret.values()), 1.0, rel_tol=0, abs_tol=1e-12)
                or not isclose(sum(risk.values()), 1.0, rel_tol=0, abs_tol=1e-12)
                or not isclose(row.return_rank_score, ret["Higher"] - ret["Lower"],
                               rel_tol=0, abs_tol=1e-12)):
            raise ValueError("Inconsistent prediction probabilities or score")
        if (row.return_class != max(ret, key=ret.get)
                or row.risk_class != max(risk, key=risk.get)):
            raise ValueError("Prediction classes disagree with probabilities")
    return response
