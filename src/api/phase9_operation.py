"""Internal authentication, explicit serving policy, and safe request logging."""

import json
import logging
import os
import secrets
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.security import HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from src.api.phase9_contract import INTERNAL_PREDICTION_PATH, CONTRACT_VERSION


bearer_scheme = HTTPBearer(auto_error=False, scheme_name="InternalServiceBearer")
logger = logging.getLogger("halalify.predictions")


def serving_policy(request: Request):
    """Load explicit environment policy; test/application overrides remain supported."""
    tickers = getattr(request.app.state, "prediction_supported_tickers", None)
    sources = getattr(request.app.state, "prediction_approved_sources", None)
    if tickers is None:
        tickers = frozenset(t.strip() for t in os.getenv("AI_PREDICTION_TICKERS", "").split(",") if t.strip())
    if sources is None:
        raw = json.loads(os.getenv("AI_PREDICTION_APPROVED_SOURCES", "[]"))
        if not isinstance(raw, list) or any(
            not isinstance(row, list) or len(row) != 3
            or any(not isinstance(value, str) or not value.strip() for value in row)
            for row in raw
        ):
            raise ValueError("Invalid source policy")
        sources = frozenset(tuple(row) for row in raw)
    return tickers, sources


class PredictionOperationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path != INTERNAL_PREDICTION_PATH:
            return await call_next(request)
        from src.api.phase9_route import error_response
        from src.api.phase9_contract import SERVICE_AUTH_UNAVAILABLE, SERVICE_UNAUTHORIZED

        started = perf_counter()
        request.state.prediction_request_id = str(uuid4())
        token = os.getenv("AI_INTERNAL_SERVICE_TOKEN", "")
        authorization = request.headers.get("authorization", "").split()
        if len(token) < 32 or any(char.isspace() for char in token):
            response = error_response(SERVICE_AUTH_UNAVAILABLE, "Service authentication is unavailable",
                                      request.state.prediction_request_id)
        elif (len(authorization) != 2 or authorization[0].lower() != "bearer"
              or not secrets.compare_digest(authorization[1].encode(), token.encode())):
            response = error_response(SERVICE_UNAUTHORIZED, "Invalid service credentials",
                                      request.state.prediction_request_id)
            response.headers["WWW-Authenticate"] = "Bearer"
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.prediction_request_id
        logger.info(json.dumps({
            "request_id": request.state.prediction_request_id,
            "contract_version": CONTRACT_VERSION,
            **getattr(request.state, "prediction_log_metadata", {}),
            "status": response.status_code,
            "error_code": response.headers.get("X-AI-Error-Code"),
            "latency_ms": round((perf_counter() - started) * 1000, 3),
        }))
        return response
