"""Structural HTTP schemas; panel and provenance rules belong to validators."""

from datetime import date, datetime
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field

from src.api.phase9_contract import (
    CONTRACT_VERSION, INPUT_UNAVAILABLE, MODEL_UNAVAILABLE,
    MODEL_VALIDATION_STATUS, PREDICTION_INPUT_INVALID,
    RETURN_MODEL_ALIAS, RISK_MODEL_ALIAS,
    SERVICE_UNAUTHORIZED, SERVICE_AUTH_UNAVAILABLE,
)


def _iso_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return date.fromisoformat(value)
    raise ValueError("Expected an ISO date in YYYY-MM-DD format")


def _iso_timestamp(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and re.match(r"^\d{4}-\d{2}-\d{2}T", value):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise ValueError("Expected an ISO timestamp with timezone")


SessionDate = Annotated[date, BeforeValidator(_iso_date)]
Timestamp = Annotated[AwareDatetime, BeforeValidator(_iso_timestamp)]
FiniteNumber = Annotated[float, Field(allow_inf_nan=False)]
Probability = Annotated[FiniteNumber, Field(ge=0, le=1)]


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Universe(StrictSchema):
    version: str
    tickers: list[str]


class StockBar(StrictSchema):
    ticker: str
    session_date: SessionDate
    adjusted_close: FiniteNumber
    volume: FiniteNumber


class BenchmarkReturn(StrictSchema):
    session_date: SessionDate
    daily_return: FiniteNumber | None = Field(alias="return")


class Benchmark(StrictSchema):
    ticker: Literal["SPY"]
    returns: list[BenchmarkReturn]


class Provenance(StrictSchema):
    provider: str
    feed: str
    adjustment: str
    price_basis: str
    dataset_version: str
    available_at: Timestamp


class PredictionRequest(StrictSchema):
    contract_version: Literal[CONTRACT_VERSION]
    as_of_session: SessionDate
    universe: Universe
    bars: list[StockBar]
    benchmark: Benchmark
    provenance: Provenance


class ReturnProbabilities(StrictSchema):
    Lower: Probability
    Middle: Probability
    Higher: Probability


class RiskProbabilities(StrictSchema):
    Low: Probability
    Medium: Probability
    High: Probability


class PredictionRow(StrictSchema):
    ticker: str
    return_class: Literal["Lower", "Middle", "Higher"]
    return_probabilities: ReturnProbabilities
    return_rank_score: Annotated[FiniteNumber, Field(ge=-1, le=1)]
    return_rank: Annotated[int, Field(ge=1)]
    risk_class: Literal["Low", "Medium", "High"]
    risk_probabilities: RiskProbabilities


class ModelAliases(StrictSchema):
    return_model: Literal[RETURN_MODEL_ALIAS] = Field(alias="return")
    risk: Literal[RISK_MODEL_ALIAS]


class ResponseUniverse(StrictSchema):
    version: str
    peer_count: Annotated[int, Field(ge=1)]


class PredictionResponse(StrictSchema):
    contract_version: Literal[CONTRACT_VERSION]
    request_id: UUID = Field(strict=False)
    generated_at: Timestamp
    as_of_session: SessionDate
    data_cutoff: Literal["after_close"]
    horizon_trading_sessions: Literal[20]
    model_validation_status: Literal[MODEL_VALIDATION_STATUS]
    models: ModelAliases
    universe: ResponseUniverse
    predictions: list[PredictionRow]


class PredictionError(StrictSchema):
    code: Literal[PREDICTION_INPUT_INVALID, INPUT_UNAVAILABLE, MODEL_UNAVAILABLE,
                  SERVICE_UNAUTHORIZED, SERVICE_AUTH_UNAVAILABLE]
    message: str


class PredictionErrorResponse(StrictSchema):
    contract_version: Literal[CONTRACT_VERSION]
    request_id: UUID | None = Field(strict=False)
    error: PredictionError
