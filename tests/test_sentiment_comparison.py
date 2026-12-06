import pandas as pd
import pytest

from src.model_training.sentiment_comparison import add_sentiment_features, summarize


def test_sentiment_join_uses_exact_session_and_keeps_missing_days():
    market = pd.DataFrame({"ticker": ["AAPL"] * 3, "session_date": ["2024-01-02", "2024-01-03", "2024-01-04"]})
    sentiment = market.iloc[1:].assign(
        sec_8k_sentiment=[0.0, None], sec_8k_document_count=[1, 0],
        gdelt_sentiment=[None, -0.15], gdelt_document_count=[0, 2],
    )
    joined = add_sentiment_features(market, sentiment)
    assert len(joined) == 3
    assert pd.isna(joined.loc[0, "sec_8k_sentiment"])
    assert joined.loc[1, "sec_8k_sentiment"] == joined.loc[2, "sec_8k_sentiment"] == 0
    assert joined.loc[1, "sec_8k_log_document_count"] > joined.loc[2, "sec_8k_log_document_count"]
    assert joined.loc[2, "gdelt_sentiment"] == -0.15
    with pytest.raises(ValueError, match="Inconsistent"):
        add_sentiment_features(market, sentiment.assign(sec_8k_document_count=[0, 0]))


def test_development_rule_checks_risk_safety_and_paired_gdelt_improvement():
    results = []
    for _ in range(4):
        results.extend([
            {"task": "return", "versions": {
                "market": {"mean_daily_spearman": 0.01},
                "market_sec": {"mean_daily_spearman": 0.01},
                "market_sec_gdelt": {"mean_daily_spearman": 0.02},
            }},
            {"task": "risk", "versions": {
                "market": {"macro_f1": 0.50, "high_recall": 0.70, "high_to_low": 12},
                "market_sec": {"macro_f1": 0.51, "high_recall": 0.69, "high_to_low": 13},
                "market_sec_gdelt": {"macro_f1": 0.52, "high_recall": 0.71, "high_to_low": 12},
            }},
        ])
    summary = summarize(results)
    assert summary["return"]["comparisons"]["add_sec"]["folds_improved"] == 0
    assert summary["return"]["comparisons"]["add_gdelt"]["meets_development_rule"]
    assert not summary["risk"]["comparisons"]["add_sec"]["meets_development_rule"]
    assert summary["risk"]["comparisons"]["add_gdelt"]["meets_development_rule"]
