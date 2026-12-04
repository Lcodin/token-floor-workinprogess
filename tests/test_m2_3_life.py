import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import m2_3_life


class AccountingLife(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = m2_3_life.build()
        cls.rows = cls.result["rows"]

    def test_published_grid_rebuilds(self):
        self.assertEqual(self.result, json.loads(m2_3_life.OUTPUT.read_text(encoding="utf-8")))
        keys = {(r["basis"], r["life_years"], r["capital_rate_per_year"], r["annual_speed_gain"])
                for r in self.rows}
        self.assertEqual(len(keys), 80)
        self.assertEqual(len(keys), len(self.rows))

    def test_owned_cost_extremes_and_feasibility(self):
        rows = [r for r in self.rows if r["basis"] == "Owned"]
        fees = [r["initial_required_eur_per_subscriber_month"] for r in rows]
        self.assertAlmostEqual(min(fees), 3.697493, places=6)
        self.assertAlmostEqual(max(fees), 4.726409, places=6)
        for r in rows:
            for result in r["cost_feasible_by_fee_eur"].values():
                self.assertEqual(result["feasible_every_month_from"], 0)

    def test_rental_control_is_invariant_to_owned_financing(self):
        for gain in (0., .3):
            rows = [r for r in self.rows if r["basis"] == "Rental" and r["annual_speed_gain"] == gain]
            self.assertEqual(len(rows), 20)
            for r in rows:
                self.assertAlmostEqual(r["initial_required_eur_per_subscriber_month"], 10.392221, places=6)
                self.assertEqual(r["cost_feasible_by_fee_eur"], rows[0]["cost_feasible_by_fee_eur"])
            reached = {fee: r["first_reached"] for fee, r in rows[0]["cost_feasible_by_fee_eur"].items()}
            self.assertEqual(reached, {"5": 55, "10": 3, "20": 0} if gain else {"5": None, "10": None, "20": 0})
