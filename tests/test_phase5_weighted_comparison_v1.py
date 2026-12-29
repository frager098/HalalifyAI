import unittest

import numpy as np
import pandas as pd

from src.model_training.phase5_weighted_comparison_v1 import blend, inner_roles, sequence_indices


class Phase5WeightingTest(unittest.TestCase):
    def test_probability_blend_keeps_requested_shares(self):
        market = np.array([[1.0, 0.0, 0.0]])
        sentiment = np.array([[0.0, 0.0, 1.0]])
        np.testing.assert_allclose(blend((market, sentiment), 0.7), [[0.7, 0.0, 0.3]])

    def test_sequence_does_not_cross_tickers_or_fill_a_missing_date(self):
        rows = pd.DataFrame({"ticker": ["A", "A", "B", "B", "B"],
                             "session_date": ["1", "3", "1", "2", "3"]})
        indices = sequence_indices(rows)
        self.assertEqual(indices[1, -3:].tolist(), [0, -1, 1])
        self.assertEqual(indices[4, -3:].tolist(), [2, 3, 4])

    def test_inner_tuning_purges_overlapping_labels(self):
        dates = pd.date_range("2024-01-01", periods=100)
        train = pd.DataFrame({"session_date": dates.strftime("%Y-%m-%d"),
                              "target_window_end": (dates + pd.Timedelta(days=20)).strftime("%Y-%m-%d")})
        fit, tune = inner_roles(train)
        self.assertEqual((len(fit), len(tune)), (60, 20))
        self.assertLess(fit.target_window_end.max(), tune.session_date.min())
