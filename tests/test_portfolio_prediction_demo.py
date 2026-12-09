import pytest

from src.portfolio_prediction_demo import tilt_weights


def forecast(ticker, ret, risk):
    return {
        "ticker": ticker,
        "return_probabilities": dict(zip(("Lower", "Middle", "Higher"), ret)),
        "risk_probabilities": dict(zip(("Low", "Medium", "High"), risk)),
    }


def test_both_predictions_influence_weights():
    neutral = (0.3, 0.4, 0.3)
    strong = (0.1, 0.2, 0.7)
    rows = [forecast("AAA", strong, neutral), forecast("BBB", neutral, strong),
            forecast("CCC", neutral, neutral)]
    weights = tilt_weights(rows, ["AAA", "BBB", "CCC"])
    assert weights.sum() == pytest.approx(1)
    assert weights["AAA"] > weights["CCC"] > weights["BBB"] > 0


def test_missing_duplicate_and_invalid_predictions_fail():
    row = forecast("AAA", (0.3, 0.4, 0.3), (0.3, 0.4, 0.3))
    for rows in ([row], [row, row]):
        with pytest.raises(ValueError, match="Missing or duplicate"):
            tilt_weights(rows, ["AAA", "BBB"])
    invalid = forecast("AAA", (0.1, 0.2, 0.1), (0.3, 0.4, 0.3))
    with pytest.raises(ValueError, match="Invalid class probabilities"):
        tilt_weights([invalid], ["AAA"])
