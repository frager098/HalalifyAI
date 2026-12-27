import pandas as pd
import pytest

from src.data_pipeline.collect_phase10_execution_evidence import compare_prices


def test_compares_raw_and_retained_basis_without_filling_missing_prices():
    bars = [
        {"ticker": "AAPL", "t": "2024-08-01T04:00:00Z", "o": 100, "c": 104},
        {"ticker": "AAPL", "t": "2024-08-02T04:00:00Z", "o": 52, "c": 54},
    ]
    sessions = ["2024-08-01", "2024-08-02", "2024-08-05"]
    retained = pd.DataFrame({
        "ticker": ["AAPL"] * 3,
        "session_date": sessions,
        "open": [50, 52, 54],
        "close": [52, 54, 55],
        "adjusted_close": [51, 54, 55],
    })

    result = compare_prices(bars, retained, ["AAPL"], sessions)

    assert result["prices_present"].tolist() == [True, True, False]
    assert result.loc[0, "split_open_factor"] == pytest.approx(0.5)
    assert result.loc[1, "split_close_factor_change"] == pytest.approx(2)
    assert result.loc[1, "all_to_split_close_factor_change"] == pytest.approx(52 / 51)
    assert pd.isna(result.loc[2, "raw_open"])
    assert pd.isna(result.loc[2, "split_close_factor_change"])


def test_rejects_duplicate_raw_bars():
    row = {"ticker": "AAPL", "t": "2024-08-01T04:00:00Z", "o": 100, "c": 104}
    with pytest.raises(ValueError, match="duplicate"):
        compare_prices([row, row], pd.DataFrame(), ["AAPL"], ["2024-08-01"])
