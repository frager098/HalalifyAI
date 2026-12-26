"""Thin orchestration for the internal market-prediction endpoint."""

from uuid import uuid4, UUID

from fastapi import APIRouter, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.api.phase9_adapter import adapt_prediction_request
from src.api.phase9_benchmark_validation import (
    PredictionInputUnavailableError, validate_benchmark_and_provenance,
)
from src.api.phase9_contract import (
    CONTRACT_VERSION, ERROR_STATUS_BY_CODE, INTERNAL_PREDICTION_PATH,
    INPUT_UNAVAILABLE, MODEL_UNAVAILABLE, PREDICTION_INPUT_INVALID,
)
from src.api.phase9_panel_validation import PredictionInputError, validate_universe_and_panel
from src.api.phase9_response import map_prediction_response
from src.api.phase9_schemas import PredictionErrorResponse, PredictionRequest, PredictionResponse
from src.api.phase9_service import predict_market_panel
from src.model_training.phase9_prediction import FeatureInputError
from src.api.phase9_operation import bearer_scheme, serving_policy


router = APIRouter()


def error_response(code: str, message: str, request_id: str | None = None) -> JSONResponse:
    return JSONResponse(status_code=ERROR_STATUS_BY_CODE[code], headers={"X-AI-Error-Code": code}, content={
        "contract_version": CONTRACT_VERSION, "request_id": request_id or str(uuid4()),
        "error": {"code": code, "message": message},
    })


async def prediction_validation_error(request: Request, exc: RequestValidationError):
    if request.url.path == INTERNAL_PREDICTION_PATH:
        return error_response(PREDICTION_INPUT_INVALID, "Malformed prediction request",
                              getattr(request.state, "prediction_request_id", None))
    from fastapi.exception_handlers import request_validation_exception_handler
    return await request_validation_exception_handler(request, exc)


@router.post(INTERNAL_PREDICTION_PATH, response_model=PredictionResponse,
             responses={422: {"model": PredictionErrorResponse},
                        401: {"model": PredictionErrorResponse},
                        503: {"model": PredictionErrorResponse}})
def market_predictions(payload: PredictionRequest, request: Request,
                       credentials=Security(bearer_scheme)):
    request_id = getattr(request.state, "prediction_request_id", None)
    request.state.prediction_log_metadata = {
        "session": payload.as_of_session.isoformat(),
        "universe_version": payload.universe.version[:128],
        "peer_count": len(payload.universe.tickers),
    }
    def fail(code, message):
        return error_response(code, message, request_id)
    try:
        supported, sources = serving_policy(request)
    except (ValueError, TypeError):
        return fail(INPUT_UNAVAILABLE, "Approved serving-data configuration is unavailable")
    if not supported or not sources:
        return fail(INPUT_UNAVAILABLE, "Approved serving-data configuration is unavailable")
    try:
        validate_universe_and_panel(payload.universe, payload.bars, payload.as_of_session, supported)
        validate_benchmark_and_provenance(
            payload.benchmark, payload.provenance, payload.bars, payload.as_of_session, sources,
        )
        bars, decision, tickers = adapt_prediction_request(payload)
    except PredictionInputError:
        return fail(PREDICTION_INPUT_INVALID, "Invalid or incomplete prediction inputs")
    except PredictionInputUnavailableError:
        return fail(INPUT_UNAVAILABLE, "Verified serving-data basis is unavailable")
    try:
        result = predict_market_panel(bars, decision, tickers)
        response = map_prediction_response(payload, result)
        if request_id:
            response.request_id = UUID(request_id)
        return response
    except FeatureInputError:
        return fail(PREDICTION_INPUT_INVALID, "Inputs cannot produce the required model features")
    except Exception:
        # Never expose package paths, deserialization details, or tracebacks.
        return fail(MODEL_UNAVAILABLE, "Prediction models are unavailable")
