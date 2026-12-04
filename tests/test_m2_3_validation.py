import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import m2_3_validation as audit


class HistoricalValidation(unittest.TestCase):
    def test_frozen_panel_rebuild_and_temporal_order(self):
        result = audit.validate(audit.read_panel())
        published = ROOT / "data/processed/m2_3/validation.json"
        self.assertEqual(result, json.loads(published.read_text(encoding="utf-8")))
        self.assertEqual(len(result["targets"]), 19)
        self.assertTrue(all(t["training_end"] < t["target"] for t in result["targets"]))
        self.assertEqual(result["by_currency"]["USD"]["log_linear_trend"]["targets"], 10)
        self.assertIsNone(result["by_currency"]["EUR"]["persistence"]["mae_native_currency"])
        self.assertIsNone(result["structural_eligibility"]["nominal_fee_mae_eur"])
