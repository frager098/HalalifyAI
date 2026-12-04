"""Validate parsed SPY inputs and declared provenance before reconstruction."""

from collections.abc import Collection, Sequence
from datetime import date, timedelta
from math import isfinite

import exchange_calendars as xc

from src.api.phase9_contract import ERROR_STATUS_BY_CODE, INPUT_UNAVAILABLE
from src.api.phase9_panel_validation import PredictionInputError
from src.api.phase9_schemas import Benchmark, Provenance, StockBar


class PredictionInputUnavailableError(ValueError):
    """The service has no approved serving-data basis configured."""

    code = INPUT_UNAVAILABLE
    status_code = ERROR_STATUS_BY_CODE[INPUT_UNAVAILABLE]


def validate_benchmark_and_provenance(
    benchmark: Benchmark,
    provenance: Provenance,
    bars: Sequence[StockBar],
    as_of_session: date,
    approved_sources: Collection[tuple[str, str, str]],
) -> None:
    """Validate without mutation or provider calls.

    Call after stock-panel validation. Approved source tuples are exact
    (provider, feed, adjustment) values supplied by service configuration.
    Checking declarations does not independently prove their source truth.
    """
    if benchmark.ticker != "SPY":
        raise PredictionInputError("The benchmark must be SPY")
    stock_dates = {bar.session_date for bar in bars}
    spy_dates = [row.session_date for row in benchmark.returns]
    if (not stock_dates or not spy_dates or len(set(spy_dates)) != len(spy_dates)
            or spy_dates != sorted(spy_dates) or set(spy_dates) != stock_dates
            or max(stock_dates) != as_of_session):
        raise PredictionInputError("SPY dates must uniquely align with the stock sessions")
    for index, row in enumerate(benchmark.returns):
        if row.daily_return is None:
            if index != 0:
                raise PredictionInputError("Only the first SPY return may be null")
        elif not isfinite(row.daily_return) or row.daily_return <= -1:
            raise PredictionInputError("SPY returns must be finite and greater than minus one")

    if not provenance.dataset_version.strip():
        raise PredictionInputError("An identified dataset version is required")
    if provenance.price_basis != "all_adjusted_close":
        raise PredictionInputError("The required price basis is all_adjusted_close")
    if not approved_sources:
        raise PredictionInputUnavailableError("No approved serving-data source is configured")
    source = (provenance.provider, provenance.feed, provenance.adjustment)
    if source not in approved_sources:
        raise PredictionInputError("Unsupported provider, feed, or adjustment combination")
    available = provenance.available_at
    if available.tzinfo is None or available.utcoffset() is None:
        raise PredictionInputError("Availability must include a timezone")
    try:
        calendar = xc.get_calendar(
            "XNYS", start=as_of_session - timedelta(days=10),
            end=as_of_session + timedelta(days=10),
        )
        close = calendar.session_close(as_of_session)
    except (ValueError, OverflowError) as exc:
        raise PredictionInputError("Prediction date must be an XNYS session") from exc
    if available <= close.to_pydatetime():
        raise PredictionInputError("Availability must follow the prediction session close")
