"""Convert parsed compact HTTP inputs to the existing inference boundary."""

import pandas as pd

from src.api.phase9_panel_validation import PredictionInputError
from src.api.phase9_schemas import PredictionRequest


def adapt_prediction_request(request: PredictionRequest) -> tuple[pd.DataFrame, str, set[str]]:
    """Return a new sorted panel, ISO decision date, and expected ticker set.

    Universe, panel, and provenance validators must run before inference.
    Join integrity is checked here as well so missing SPY rows cannot silently
    become null returns or duplicate stock rows.
    """
    stock_dates = {bar.session_date for bar in request.bars}
    benchmark_dates = [row.session_date for row in request.benchmark.returns]
    if (not stock_dates or len(benchmark_dates) != len(set(benchmark_dates))
            or stock_dates != set(benchmark_dates)):
        raise PredictionInputError("SPY dates must uniquely match the supplied stock sessions")
    spy = {row.session_date: row.daily_return for row in request.benchmark.returns}
    panel = pd.DataFrame.from_records(
        [{"ticker": bar.ticker, "session_date": bar.session_date.isoformat(),
          "adjusted_close": bar.adjusted_close, "volume": bar.volume,
          "spy_return": spy[bar.session_date]} for bar in request.bars],
        columns=["ticker", "session_date", "adjusted_close", "volume", "spy_return"],
    ).sort_values(["session_date", "ticker"]).reset_index(drop=True)
    return panel, request.as_of_session.isoformat(), set(request.universe.tickers)
