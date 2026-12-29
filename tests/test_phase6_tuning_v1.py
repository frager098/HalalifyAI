import unittest

from src.model_training.phase6_tuning_v1 import select_trial


class Phase6SelectionTest(unittest.TestCase):
    def test_selects_using_inner_tuning_only(self):
        better_fit = {"fit": {"macro_f1": 1.0}, "tune": {"macro_f1": 0.4}}
        better_tune = {"fit": {"macro_f1": 0.6}, "tune": {"macro_f1": 0.5}}
        self.assertIs(select_trial([better_fit, better_tune], "macro_f1"), better_tune)

    def test_exact_tie_keeps_first_defined_trial(self):
        unknown = {"tune": {"mean_daily_spearman": None}}
        first = {"tune": {"mean_daily_spearman": -0.01}}
        second = {"tune": {"mean_daily_spearman": -0.01}}
        self.assertIs(select_trial([unknown, first, second], "mean_daily_spearman"), first)
        with self.assertRaises(ValueError):
            select_trial([unknown], "mean_daily_spearman")
