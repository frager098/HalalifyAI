from datetime import date, datetime

import pytest

from src.api.phase9_benchmark_validation import (
    PredictionInputUnavailableError, validate_benchmark_and_provenance,
)
from src.api.phase9_contract import INPUT_UNAVAILABLE, PREDICTION_INPUT_INVALID
from src.api.phase9_panel_validation import PredictionInputError
from src.api.phase9_schemas import Benchmark, Provenance, StockBar


APPROVED = frozenset({("alpaca", "sip", "all")})  # Test policy, not production approval.


def inputs(decision="2024-05-30", available="2024-05-30T20:15:00Z"):
    benchmark = Benchmark.model_validate({"ticker": "SPY", "returns": [
        {"session_date": "2024-05-29", "return": None},
        {"session_date": decision, "return": 0.01},
    ]})
    provenance = Provenance.model_validate({
        "provider": "alpaca", "feed": "sip", "adjustment": "all",
        "price_basis": "all_adjusted_close", "dataset_version": "fixture-v1",
        "available_at": available,
    })
    bars = [StockBar(ticker="AAPL", session_date=row.session_date,
                     adjusted_close=100, volume=1) for row in benchmark.returns]
    return benchmark, provenance, bars, date.fromisoformat(decision)


@pytest.mark.parametrize("first_return", [None, 0.0])
def test_valid_inputs_are_not_mutated(first_return):
    benchmark, provenance, bars, decision = inputs()
    benchmark.returns[0].daily_return = first_return
    before = (benchmark.model_dump(), provenance.model_dump(), [b.model_dump() for b in bars])
    validate_benchmark_and_provenance(benchmark, provenance, bars, decision, APPROVED)
    assert before == (benchmark.model_dump(), provenance.model_dump(), [b.model_dump() for b in bars])


@pytest.mark.parametrize("case", [
    "ticker", "missing", "extra", "duplicate", "unordered", "null_later",
    "minus_one", "below_minus_one", "infinite", "nan", "blank_dataset",
    "price_basis", "provider", "feed", "adjustment", "before_close",
    "at_close", "naive", "wrong_decision",
])
def test_invalid_inputs_fail_with_stable_code(case):
    benchmark, provenance, bars, decision = inputs()
    if case == "ticker": benchmark = benchmark.model_copy(update={"ticker": "QQQ"})
    elif case == "missing": benchmark.returns.pop()
    elif case == "extra": benchmark.returns.append(benchmark.returns[-1].model_copy(update={"session_date": date(2024, 5, 31)}))
    elif case == "duplicate": benchmark.returns.append(benchmark.returns[-1])
    elif case == "unordered": benchmark.returns.reverse()
    elif case in ("null_later", "minus_one", "below_minus_one", "infinite", "nan"):
        values = {"null_later": None, "minus_one": -1, "below_minus_one": -1.1,
                  "infinite": float("inf"), "nan": float("nan")}
        benchmark.returns[-1] = benchmark.returns[-1].model_copy(update={"daily_return": values[case]})
    elif case == "wrong_decision": decision = date(2024, 5, 31)
    else:
        values = {
            "blank_dataset": {"dataset_version": "  "},
            "price_basis": {"price_basis": "unadjusted"},
            "provider": {"provider": "other"}, "feed": {"feed": "iex"},
            "adjustment": {"adjustment": "split"},
            "before_close": {"available_at": datetime.fromisoformat("2024-05-30T19:59:00+00:00")},
            "at_close": {"available_at": datetime.fromisoformat("2024-05-30T20:00:00+00:00")},
            "naive": {"available_at": datetime(2024, 5, 30, 20, 15)},
        }
        provenance = provenance.model_copy(update=values[case])
    with pytest.raises(PredictionInputError) as failure:
        validate_benchmark_and_provenance(benchmark, provenance, bars, decision, APPROVED)
    assert failure.value.code == PREDICTION_INPUT_INVALID
    assert failure.value.status_code == 422


def test_unconfigured_source_policy_is_unavailable():
    with pytest.raises(PredictionInputUnavailableError) as failure:
        validate_benchmark_and_provenance(*inputs(), approved_sources=())
    assert failure.value.code == INPUT_UNAVAILABLE
    assert failure.value.status_code == 503


@pytest.mark.parametrize("decision,available", [
    ("2024-11-29", "2024-11-29T18:01:00Z"),  # Early close.
    ("2024-05-30", "2024-05-31T01:15:00+05:00"),  # Same instant, other zone.
])
def test_actual_exchange_close_and_timezone_offsets(decision, available):
    validate_benchmark_and_provenance(*inputs(decision, available), approved_sources=APPROVED)
