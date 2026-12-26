"""Pure validation of a parsed universe and stock panel (no model or I/O)."""

from datetime import date, timedelta
from math import isfinite
from collections.abc import Collection, Sequence

import exchange_calendars as xc

from src.api.phase9_contract import ERROR_STATUS_BY_CODE, PREDICTION_INPUT_INVALID
from src.api.phase9_schemas import StockBar, Universe


class PredictionInputError(ValueError):
    """Safe validation failure for the later HTTP failure mapper."""

    code = PREDICTION_INPUT_INVALID
    status_code = ERROR_STATUS_BY_CODE[PREDICTION_INPUT_INVALID]


def validate_universe_and_panel(
    universe: Universe,
    bars: Sequence[StockBar],
    as_of_session: date,
    supported_tickers: Collection[str],
) -> None:
    """Validate without mutation; caller supplies the approved ticker allowlist.

    Every declared active peer needs all of the latest 61 XNYS sessions.
    Longer panels may omit earlier history for a later-listed peer, matching
    the reconstruction boundary. Every supplied session must still be valid.
    """
    tickers = set(universe.tickers)
    if not universe.version.strip():
        raise PredictionInputError("A nonempty universe version is required")
    if len(tickers) != len(universe.tickers) or not 45 <= len(tickers) <= 50:
        raise PredictionInputError("Universe must contain 45 to 50 unique tickers")
    if not tickers.issubset(supported_tickers):
        raise PredictionInputError("Universe contains an unsupported ticker")
    if not bars:
        raise PredictionInputError("A nonempty stock panel is required")

    keys = set()
    dates = set()
    by_ticker = {ticker: set() for ticker in tickers}
    current_tickers = set()
    previous_date = None
    for bar in bars:
        if bar.ticker not in tickers:
            raise PredictionInputError("Stock panel contains a ticker outside the universe")
        key = (bar.ticker, bar.session_date)
        if key in keys:
            raise PredictionInputError("Duplicate ticker/session key")
        keys.add(key)
        if previous_date is not None and bar.session_date < previous_date:
            raise PredictionInputError("Stock panel must be chronological by session")
        previous_date = bar.session_date
        if (not isfinite(bar.adjusted_close) or bar.adjusted_close <= 0
                or not isfinite(bar.volume) or bar.volume < 0):
            raise PredictionInputError("Stock prices and volumes must be finite and valid")
        dates.add(bar.session_date)
        by_ticker[bar.ticker].add(bar.session_date)
        if bar.session_date == as_of_session:
            if bar.volume <= 0:
                raise PredictionInputError("Each decision-date peer must have positive volume")
            current_tickers.add(bar.ticker)

    if max(dates) != as_of_session or current_tickers != tickers:
        raise PredictionInputError("Decision-date ticker roster is incomplete or misaligned")
    try:
        calendar = xc.get_calendar(
            "XNYS", start=min(dates) - timedelta(days=10),
            end=as_of_session + timedelta(days=10),
        )
        sessions = [session.date() for session in
                    calendar.sessions_in_range(min(dates), as_of_session)]
    except (ValueError, OverflowError) as exc:
        raise PredictionInputError("Unsupported exchange-session date range") from exc
    if len(sessions) < 61 or set(sessions) != dates:
        raise PredictionInputError("Panel needs at least 61 consecutive XNYS sessions")
    window = set(sessions[-61:])
    if any(not window.issubset(history) for history in by_ticker.values()):
        raise PredictionInputError("An active peer has incomplete 61-session history")
