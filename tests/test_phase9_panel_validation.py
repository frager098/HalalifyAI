from datetime import date

import exchange_calendars as xc
import pytest

from src.api.phase9_contract import PREDICTION_INPUT_INVALID
from src.api.phase9_panel_validation import (
    PredictionInputError, validate_universe_and_panel,
)
from src.api.phase9_schemas import StockBar, Universe


SUPPORTED = frozenset(f"STOCK{i:02d}" for i in range(50))


def panel(count=45, session_count=61):
    universe = Universe(version="fixture-v1", tickers=sorted(SUPPORTED)[:count])
    sessions = xc.get_calendar("XNYS").sessions_in_range("2024-01-01", "2024-05-30")[-session_count:]
    bars = [StockBar(ticker=ticker, session_date=session.date(), adjusted_close=100, volume=200)
            for session in sessions for ticker in universe.tickers]
    return universe, bars, sessions[-1].date()


@pytest.mark.parametrize("count", [45, 50])
def test_valid_panel_is_not_mutated(count):
    universe, bars, decision = panel(count)
    before = (universe.model_dump(), [bar.model_dump() for bar in bars])
    assert validate_universe_and_panel(universe, bars, decision, SUPPORTED) is None
    assert before == (universe.model_dump(), [bar.model_dump() for bar in bars])


@pytest.mark.parametrize("case", [
    "blank_version", "small", "large", "duplicate_ticker", "unknown_ticker",
    "empty", "duplicate_bar", "missing_peer", "one_peer_gap", "whole_session_gap",
    "short_history", "unordered", "future", "weekend", "outside_universe",
    "zero_close", "negative_volume", "infinite_close", "nan_volume", "inactive_peer",
])
def test_invalid_panels_have_stable_failure(case):
    universe, bars, decision = panel()
    if case == "blank_version": universe = universe.model_copy(update={"version": "  "})
    elif case == "small": universe = universe.model_copy(update={"tickers": universe.tickers[:-1]})
    elif case == "large": universe = universe.model_copy(update={"tickers": [*sorted(SUPPORTED), "EXTRA"]})
    elif case == "duplicate_ticker": universe = universe.model_copy(update={"tickers": [*universe.tickers, universe.tickers[0]]})
    elif case == "unknown_ticker": universe = universe.model_copy(update={"tickers": [*universe.tickers[:-1], "UNKNOWN"]})
    elif case == "empty": bars = []
    elif case == "duplicate_bar": bars.insert(0, bars[0])
    elif case == "missing_peer": bars = [bar for bar in bars if bar.ticker != universe.tickers[0]]
    elif case == "one_peer_gap": bars.pop(0)
    elif case == "whole_session_gap": bars = bars[45:]
    elif case == "short_history": universe, bars, decision = panel(session_count=60)
    elif case == "unordered": bars.reverse()
    elif case == "future": decision = date(2024, 5, 29)
    elif case == "weekend":
        bars = [bar.model_copy(update={"session_date": date(2024, 3, 9)})
                if bar.session_date == date(2024, 3, 8) else bar for bar in bars]
    else:
        changes = {
            "outside_universe": {"ticker": sorted(SUPPORTED)[-1]},
            "zero_close": {"adjusted_close": 0},
            "negative_volume": {"volume": -1},
            "infinite_close": {"adjusted_close": float("inf")},
            "nan_volume": {"volume": float("nan")},
            "inactive_peer": {"volume": 0},
        }
        bars[-1] = bars[-1].model_copy(update=changes[case])
    with pytest.raises(PredictionInputError) as failure:
        validate_universe_and_panel(universe, bars, decision, SUPPORTED)
    assert failure.value.code == PREDICTION_INPUT_INVALID
    assert failure.value.status_code == 422


def test_longer_panel_allows_missing_history_before_required_window():
    universe, bars, decision = panel(session_count=65)
    bars = [bar for bar in bars if not (
        bar.ticker == universe.tickers[0] and bar.session_date == bars[0].session_date)]
    validate_universe_and_panel(universe, bars, decision, SUPPORTED)
