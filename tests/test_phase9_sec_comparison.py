import unittest

import pandas as pd

from src.model_training.phase9_sec_comparison import verified_sec_features


class TestVerifiedSecFeatures(unittest.TestCase):
    def setUp(self):
        accession = "0000123456-23-000001"
        self.panel = pd.DataFrame([{
            "ticker": "ABC", "session_date": "2023-05-08",
            "assets_usd": 1000, "cash_usd": 200,
            **{f"{field}_{name}": value
               for field in ("assets", "cash")
               for name, value in {
                   "accession": accession, "period_end": "2023-03-31",
                   "filing_date": "2023-05-05", "available_date": "2023-05-08",
               }.items()},
        }])
        self.review = pd.DataFrame([{
            "ticker": "ABC", "accession": accession, "period_end": "2023-03-31",
            "filing_date": "2023-05-05", "assets_usd": 1000, "cash_usd": 200,
            "sec_filing_url": "https://www.sec.gov/Archives/edgar/data/123456/000012345623000001/report.htm",
            "reviewed_by": "Test fixture",
        }])

    def test_accepts_matching_as_filed_amounts(self):
        result = verified_sec_features(self.panel, self.review)
        self.assertAlmostEqual(result.sec_cash_to_assets.iloc[0], 0.2)

    def test_rejects_prediction_before_availability(self):
        self.panel.loc[0, "session_date"] = "2023-05-05"
        with self.assertRaisesRegex(ValueError, "available after"):
            verified_sec_features(self.panel, self.review)

    def test_rejects_mismatched_amount_and_unreviewed_accession(self):
        self.review.loc[0, "cash_usd"] = 250
        with self.assertRaisesRegex(ValueError, "disagree on cash_usd"):
            verified_sec_features(self.panel, self.review)
        self.panel.loc[0, "cash_accession"] = "0000123456-23-000002"
        with self.assertRaisesRegex(ValueError, "No reviewed original filings"):
            verified_sec_features(self.panel, self.review)
