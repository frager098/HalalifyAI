import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.model_training import model_evaluation_v2_final_test as final_test


class FinalTestGuards(unittest.TestCase):
    def test_unconfirmed_run_never_reads_inputs(self):
        with patch.object(final_test, "preflight") as preflight:
            with self.assertRaisesRegex(ValueError, "confirmation"):
                final_test.evaluate_once("")
            preflight.assert_not_called()

    def test_reservation_has_complete_warmup_and_outcome_windows(self):
        lock = final_test.read_json(final_test.LOCK)
        _, dates, required = final_test.calendar_window(lock)
        self.assertEqual(dates[0].strftime("%Y-%m-%d"), "2027-01-04")
        self.assertEqual(dates[-1].strftime("%Y-%m-%d"), "2027-03-31")
        self.assertEqual(sum(required < dates[0]), 61)
        self.assertEqual(sum(required > dates[-1]), 20)

    def test_prediction_features_never_receive_future_rows(self):
        sessions = pd.bdate_range("2027-01-01", periods=65)
        days = sessions.strftime("%Y-%m-%d")
        bars = pd.DataFrame({"ticker": "ABC", "session_date": days,
                             "adjusted_close": 100.0, "volume": 500})
        spy = pd.Series(0.0, index=days)
        decision = sessions[62]

        def reconstruct(history, day, *_args, **_kwargs):
            self.assertEqual(len(history), 61)
            self.assertEqual(history.session_date.max(), day)
            self.assertNotIn("return_next_20d", history.columns)
            return pd.DataFrame({"ticker": ["ABC"], "session_date": [day],
                                 "momentum_20d": [0.1], "volatility_20d": [0.2]})

        with patch.object(final_test, "reconstruct_phase9_features", side_effect=reconstruct), \
                patch.object(final_test, "_checked_probabilities",
                             return_value=np.array([[0.2, 0.3, 0.5]])):
            rows, skipped = final_test.predict_sessions(
                bars, spy, pd.DatetimeIndex([decision]), {"ABC"}, None,
                None, Path("configs/phase9_inference_contract_v1.json"))
        self.assertFalse(skipped)
        self.assertAlmostEqual(rows.return_rank_score.iloc[0], 0.3)
