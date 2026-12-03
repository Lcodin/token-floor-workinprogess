import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from token_floor.events import CHANNELS, ConsumerOutcome, EfficiencyPath, Event, ScenarioSpec
from token_floor.households import Supply, Workload, thresholds
from token_floor.structural import ZERO


class Contract(unittest.TestCase):
    def test_channels_match_m2_registry(self):
        self.assertEqual(set(CHANNELS), set(ZERO))

    def test_valid_combined_scenario(self):
        chip = Event("Chip supply shock", 6, {"supply_loss": .3}, ramp_months=2, duration_months=12,
                     recovery_months=6, persistence=.25)
        grid = Event("Grid delay", 12, {"grid_delay": 365.})
        spec = ScenarioSpec(EfficiencyPath("historical trend", .3), (chip, grid), "Scarcity and rationing")
        self.assertEqual(len(spec.events), 2)
        with self.assertRaises(NotImplementedError):
            chip.channel_value("supply_loss", 7)

    def test_rejections(self):
        for kwargs in (dict(severity={"unknown": 1.}), dict(severity={"supply_loss": 2.}),
                       dict(severity={"speed_gain": .5}), dict(severity={"supply_loss": .1}, persistence=1.5),
                       dict(severity={"supply_loss": .1}, recovery_months=3),
                       dict(severity={"supply_loss": .1}, start_month=200), dict(severity={})):
            with self.assertRaises(ValueError):
                Event("x", kwargs.pop("start_month", 0), **kwargs)
        Event("Breakthrough", 0, {"speed_gain": .5}, deviation_from_baseline=True)
        with self.assertRaises(ValueError):
            EfficiencyPath("both", .2)
        e = Event("a", 0, {"supply_loss": .1})
        with self.assertRaises(ValueError):
            ScenarioSpec(EfficiencyPath("bottom-up", .2), (e, e))
        with self.assertRaises(ValueError):
            ScenarioSpec(EfficiencyPath("bottom-up", .2), (), "Free lunch")
        with self.assertRaises(ValueError):
            ScenarioSpec(EfficiencyPath("bottom-up", .2), ("not an event", "not an event"))
        for bad in (-1., -2., float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                EfficiencyPath("bottom-up", bad)
        self.assertIsNone(ConsumerOutcome(0, "Sticky pricing", None, 1., 20., None, None, False).eur_per_basket)


class Efficiency(unittest.TestCase):
    def test_factor_is_cumulative_and_unclipped(self):
        path = EfficiencyPath("historical trend", 1.)
        self.assertEqual(path.factor(0), 1)
        self.assertAlmostEqual(path.factor(12), 2)
        self.assertAlmostEqual(path.factor(24), 4)
        self.assertAlmostEqual(path.factor(6), 2 ** .5)
        big = EfficiencyPath("bottom-up", 9.)   # allowed: no registry clip on the baseline
        self.assertAlmostEqual(big.factor(12), 10)
        self.assertLess(EfficiencyPath("bottom-up", -.5).factor(12), 1)
        with self.assertRaises(ValueError):
            path.factor(132)


class Thresholds(unittest.TestCase):
    def test_break_even_conditions(self):
        work = Workload(100, 5, .01, .2)   # 2 baskets requested
        rows = thresholds(Supply(3, 10, True), work, overhead=2, margin=.2)
        self.assertEqual([r["fee"] for r in rows], [5, 10, 20, 100])
        # fee 10: budget 10*0.8-2 = 6 EUR -> 3 EUR/basket break-even; cost 3 meets it exactly.
        ten = rows[1]
        self.assertAlmostEqual(ten["break_even_unit_cost"], 3)
        self.assertTrue(ten["cost_condition"] and ten["feasible"])
        five = rows[0]
        self.assertFalse(five["cost_condition"])
        self.assertFalse(five["feasible"])
        self.assertIsNone(thresholds(Supply(None, 10, True), work, 2, .2)[2]["cost_condition"])
        broke = thresholds(Supply(3, 10, True), work, overhead=50, margin=.2)[0]
        self.assertFalse(broke["overhead_covered"])
        self.assertIsNone(broke["break_even_unit_cost"])
        self.assertIs(broke["cost_condition"], False)


if __name__ == "__main__":
    unittest.main()
