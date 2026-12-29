import unittest
from unittest.mock import patch

import pandas as pd

from src.data_pipeline import prepare_model_evaluation_v2_prices as prep


class TestReservedPricePreparation(unittest.TestCase):
    def setUp(self):
        self.config, self.decisions, self.sessions, self.ready = prep.collection_plan()

    def test_download_is_blocked_before_any_provider_request(self):
        with patch.object(prep.pd.Timestamp, "now", return_value=self.ready - pd.Timedelta(seconds=1)), \
                patch.object(prep, "collect") as collect:
            with self.assertRaisesRegex(ValueError, "locked until"):
                prep.download_prices(prep.CONFIRMATION)
            collect.assert_not_called()

    def test_audit_requires_spy_and_measures_gaps(self):
        bars = pd.MultiIndex.from_product(
            [self.sessions.strftime("%Y-%m-%d"), self.config["symbols"]],
            names=["session_date", "ticker"],
        ).to_frame(index=False).assign(volume=100)
        report = prep.check_price_coverage(bars, self.config, self.decisions, self.sessions)
        self.assertEqual(report["sessions_with_enough_bars"], len(self.decisions))
        day = self.decisions[-1].strftime("%Y-%m-%d")
        gap = bars.loc[~(bars.session_date.eq(day) & bars.ticker.eq("AAPL"))]
        report = prep.check_price_coverage(gap, self.config, self.decisions, self.sessions)
        self.assertIn(day, report["sessions_with_coverage_gaps"])
        gap = bars.loc[~(bars.session_date.eq(day) & bars.ticker.eq("SPY"))]
        with self.assertRaisesRegex(ValueError, "SPY is missing"):
            prep.check_price_coverage(gap, self.config, self.decisions, self.sessions)
