from copy import deepcopy

import pytest

from src.api.phase9_contract import RETURN_MODEL_ALIAS, RISK_MODEL_ALIAS, RETURN_PACKAGE_VERSION, RISK_PACKAGE_VERSION
from src.api.phase9_response import map_prediction_response
from src.api.phase9_schemas import PredictionRequest
from test_phase9_api_schemas import request_shape


def fixture():
    request = PredictionRequest.model_validate(request_shape())
    result = {
        "session_date": "2024-05-30", "decision_time": "after_close",
        "horizon_trading_sessions": 20, "evidence_status": "development_only",
        "return_model_version": RETURN_PACKAGE_VERSION, "risk_model_version": RISK_PACKAGE_VERSION,
        "models": {"return": RETURN_MODEL_ALIAS, "risk": RISK_MODEL_ALIAS},
        "predictions": [{"ticker": "AAPL", "return_class": "Middle",
            "return_probabilities": {"Lower": 0.3, "Middle": 0.4, "Higher": 0.3},
            "return_rank_score": 0.0, "return_rank": 1, "risk_class": "Low",
            "risk_probabilities": {"Low": 0.5, "Medium": 0.3, "High": 0.2}}],
    }
    return request, result


def test_response_preserves_predictions_and_adds_metadata():
    request, result = fixture()
    before = deepcopy(result)
    response = map_prediction_response(request, result)
    assert response.model_dump(mode="json", by_alias=True)["predictions"] == result["predictions"]
    assert response.universe.version == request.universe.version
    assert response.universe.peer_count == 1
    assert response.generated_at.utcoffset().total_seconds() == 0
    assert response.request_id.version == 4
    assert result == before


@pytest.mark.parametrize("case", ["date", "version", "alias", "ticker", "rank", "probabilities", "score", "class"])
def test_inconsistent_output_is_rejected(case):
    request, result = fixture()
    row = result["predictions"][0]
    if case == "date": result["session_date"] = "2024-05-31"
    elif case == "version": result["risk_model_version"] = "wrong"
    elif case == "alias": result["models"]["return"] = "wrong"
    elif case == "ticker": row["ticker"] = "MSFT"
    elif case == "rank": row["return_rank"] = 2
    elif case == "probabilities": row["risk_probabilities"]["Low"] = 0.4
    elif case == "score": row["return_rank_score"] = 0.1
    else: row["return_class"] = "Higher"
    with pytest.raises(ValueError):
        map_prediction_response(request, result)


def test_exact_score_ties_require_ticker_order_and_unique_roster():
    request, result = fixture()
    request.universe.tickers.append("MSFT")
    second = deepcopy(result["predictions"][0])
    second.update(ticker="MSFT", return_rank=2)
    result["predictions"].append(second)
    assert map_prediction_response(request, result).universe.peer_count == 2
    result["predictions"].reverse()
    for rank, row in enumerate(result["predictions"], 1):
        row["return_rank"] = rank
    with pytest.raises(ValueError, match="ranking"):
        map_prediction_response(request, result)
    result["predictions"][0]["ticker"] = "AAPL"
    with pytest.raises(ValueError, match="tickers"):
        map_prediction_response(request, result)
