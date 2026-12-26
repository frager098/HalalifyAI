import pandas as pd
import pytest

from src.api.phase9_adapter import adapt_prediction_request
from src.api.phase9_contract import CONTRACT_VERSION, PREDICTION_INPUT_INVALID
from src.api.phase9_panel_validation import PredictionInputError
from src.api.phase9_schemas import PredictionRequest


@pytest.fixture
def historical_request():
    from pathlib import Path
    from src.model_training.phase9_return_package import sha256
    dataset = Path("data/processed/model_inputs/phase6_expanded_features_v1/market_features_and_labels.csv")
    assert sha256(dataset) == "99957129c288d90f63539577f707f0e04d9ad1be3a847e929b9e54e51e2ba9b0"
    frame = pd.read_csv(
        dataset,
        usecols=["ticker", "session_date", "adjusted_close", "volume", "spy_return"],
    )
    decision = "2024-05-30"
    sessions = sorted(frame.loc[frame.session_date.le(decision), "session_date"].unique())[-61:]
    expected = frame.loc[frame.session_date.isin(sessions)].sort_values(
        ["session_date", "ticker"]).reset_index(drop=True)
    benchmark = expected[["session_date", "spy_return"]].drop_duplicates()
    payload = {
        "contract_version": CONTRACT_VERSION, "as_of_session": decision,
        "universe": {"version": "historical-fixture", "tickers": sorted(set(expected.ticker))},
        "bars": expected.drop(columns="spy_return").iloc[::-1].to_dict("records"),
        "benchmark": {"ticker": "SPY", "returns": benchmark.rename(
            columns={"spy_return": "return"}).to_dict("records")},
        "provenance": {"provider": "alpaca", "feed": "sip", "adjustment": "all",
                       "price_basis": "all_adjusted_close", "dataset_version": "fixture",
                       "available_at": "2024-05-30T20:15:00Z"},
    }
    # The availability timestamp illustrates shape only; it is not source evidence.
    return PredictionRequest.model_validate(payload), expected


def test_historical_panel_matches_saved_input_without_mutation(historical_request):
    request, expected = historical_request
    before = request.model_dump()
    panel, decision, tickers = adapt_prediction_request(request)
    pd.testing.assert_frame_equal(panel, expected[
        ["ticker", "session_date", "adjusted_close", "volume", "spy_return"]])
    assert decision == "2024-05-30"
    assert tickers == set(expected.ticker)
    assert request.model_dump() == before


@pytest.mark.parametrize("case", ["missing", "extra", "duplicate"])
def test_bad_benchmark_join_fails(historical_request, case):
    request, _ = historical_request
    if case == "missing": request.benchmark.returns.pop()
    elif case == "duplicate": request.benchmark.returns.append(request.benchmark.returns[0])
    else:
        from datetime import date
        request.benchmark.returns.append(request.benchmark.returns[0].model_copy(
            update={"session_date": date(2024, 5, 31)}))
    with pytest.raises(PredictionInputError) as failure:
        adapt_prediction_request(request)
    assert failure.value.code == PREDICTION_INPUT_INVALID


def test_first_session_null_is_preserved(historical_request):
    request, _ = historical_request
    request.benchmark.returns[0].daily_return = None
    panel, _, _ = adapt_prediction_request(request)
    assert panel.loc[panel.session_date.eq(panel.session_date.min()), "spy_return"].isna().all()
