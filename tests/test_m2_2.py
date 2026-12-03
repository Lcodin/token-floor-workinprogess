import csv
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from streamlit.testing.v1 import AppTest
from token_floor.audit import load_comparisons
from token_floor.events import EfficiencyPath, Event, ScenarioSpec
from token_floor.households import REGIMES
from token_floor.simulator import (ConsumerAssumptions, combine, first_month_thresholds, load_config, month_label,
                                   run, scaled_profile, simulate, simulate_all_regimes)
from token_floor.structural import BASE, ZERO, evaluate, profile_from_row

ROOT = Path(__file__).resolve().parents[1]
PROFILE = profile_from_row(next(r for r in load_comparisons() if r["id"] == BASE["profile_id"]))
FLAT = EfficiencyPath("historical trend", 0.)
STICKY = ("Sticky pricing",)


class Profiles(unittest.TestCase):
    def test_phases(self):
        e = Event("e", 10, {"supply_loss": .4}, ramp_months=4, duration_months=6, recovery_months=5, persistence=.5)
        v = lambda m: e.channel_value("supply_loss", m)
        self.assertEqual(v(0), 0)
        self.assertEqual(v(9), 0)
        self.assertEqual(v(10), 0)                   # start: ramp begins from zero
        self.assertAlmostEqual(v(12), .2)            # halfway up
        self.assertAlmostEqual(v(14), .4)            # peak
        self.assertAlmostEqual(v(19), .4)            # last hold month
        self.assertAlmostEqual(v(20), .4)            # recovery r=0
        self.assertAlmostEqual(v(22), .4 * (1 - .5 * .4))
        self.assertAlmostEqual(v(25), .2)            # end of recovery = persistence * peak
        self.assertAlmostEqual(v(100), .2)
        self.assertEqual(e.channel_value("grid_delay", 14), 0)  # channel not moved

    def test_edges(self):
        step = Event("s", 3, {"energy_shock": -.5}, ramp_months=0, duration_months=2, recovery_months=0, persistence=0)
        self.assertEqual([step.channel_value("energy_shock", m) for m in range(2, 8)], [0, -.5, -.5, 0, 0, 0])
        keep = replace(step, persistence=1.)
        self.assertEqual(keep.channel_value("energy_shock", 50), -.5)
        perm = Event("p", 5, {"demand_shock": 1.}, ramp_months=2)
        self.assertEqual([perm.channel_value("demand_shock", m) for m in (4, 5, 6, 7, 131)], [0, 0, .5, 1, 1])
        zero_hold = Event("z", 0, {"supply_loss": .2}, ramp_months=2, duration_months=0, recovery_months=2, persistence=0)
        self.assertAlmostEqual(zero_hold.channel_value("supply_loss", 2), .2)
        self.assertAlmostEqual(zero_hold.channel_value("supply_loss", 3), .1)
        self.assertEqual(zero_hold.channel_value("supply_loss", 4), 0)
        with self.assertRaises(ValueError):
            perm.channel_value("nonsense", 1)
        with self.assertRaises(ValueError):
            perm.channel_value("demand_shock", -1)


class Combination(unittest.TestCase):
    def test_additive_and_clipped(self):
        a = Event("a", 0, {"supply_loss": .6, "grid_delay": 10.})
        b = Event("b", 0, {"supply_loss": .6, "energy_shock": -.4})
        shocks, clipped, active = combine((a, b), 1)
        self.assertEqual(shocks["supply_loss"], 1.)
        self.assertEqual(clipped, ("supply_loss",))
        self.assertEqual(shocks["grid_delay"], 10.)
        self.assertEqual(shocks["energy_shock"], -.4)
        self.assertEqual(active, ("a", "b"))
        shocks, clipped, _ = combine((a,), 1)
        self.assertEqual((shocks["supply_loss"], clipped), (.6, ()))
        low = combine((Event("c", 0, {"energy_shock": -.8}), Event("d", 0, {"energy_shock": -.8})), 0)
        self.assertEqual((low[0]["energy_shock"], low[1]), (-1., ("energy_shock",)))
        self.assertEqual(combine((), 5), (ZERO, (), ()))

    def test_clipping_reaches_outcomes(self):
        ev = (Event("a", 4, {"supply_loss": .6}), Event("b", 4, {"supply_loss": .6}))
        out = simulate(ScenarioSpec(FLAT, ev), PROFILE, BASE)
        self.assertEqual(out[3].clipped_channels, ())
        self.assertEqual(out[4].clipped_channels, ("supply_loss",))
        self.assertEqual(out[4].active_events, ("a", "b"))


class Efficiency(unittest.TestCase):
    def test_factor_applied_once(self):
        path = EfficiencyPath("historical trend", .3)
        recs = run(ScenarioSpec(path), PROFILE, BASE, regimes=STICKY)
        for m in (0, 17, 131):
            manual = evaluate(replace(PROFILE, output_tps=PROFILE.output_tps * path.factor(m)), BASE, None, (1., 10.))
            self.assertAlmostEqual(recs[m].supply.baskets_per_subscriber, manual["capacity"] / 100000, places=9)
            self.assertAlmostEqual(recs[m].supply.eur_per_basket, manual["sustainable"] * .9, places=9)
        self.assertEqual(recs[0].efficiency_factor, 1)

    def test_baseline_and_event_gain_compose_multiplicatively(self):
        path = EfficiencyPath("historical trend", .3)
        event = Event("g", 0, {"speed_gain": .5}, deviation_from_baseline=True)
        rec = run(ScenarioSpec(path, (event,)), PROFILE, BASE, regimes=STICKY)[12]
        manual = evaluate(replace(PROFILE, output_tps=PROFILE.output_tps * 1.3), BASE, {"speed_gain": .5}, (1., 10.))
        self.assertAlmostEqual(rec.supply.eur_per_basket, manual["sustainable"] * .9, places=9)
        self.assertAlmostEqual(rec.supply.baskets_per_subscriber, manual["capacity"] / 100000, places=9)

    def test_input_ceiling_scales_too(self):
        q = scaled_profile(replace(PROFILE, input_tps=1000.), 2.)
        self.assertEqual((q.output_tps, q.input_tps), (PROFILE.output_tps * 2, 2000.))

    def test_rebound_symmetry(self):
        cfg = {**BASE, "rebound": .5}
        path = EfficiencyPath("historical trend", 1.)   # factor(12) = 2
        event = Event("g", 0, {"speed_gain": 1.}, deviation_from_baseline=True)  # equivalent 2x event gain
        base_scale = evaluate(scaled_profile(PROFILE, 2.), {**cfg, "demand_m": cfg["demand_m"] * 2 ** .5},
                              None, (1., 10.))["demand_scale"]
        event_scale = evaluate(PROFILE, cfg, {"speed_gain": 1.}, (1., 10.))["demand_scale"]
        self.assertAlmostEqual(base_scale, event_scale)
        self.assertAlmostEqual(base_scale, BASE["demand_m"] * 1.1 * 2 ** .5)
        # The simulator uses exactly that adjustment; supply side agrees between the two routes.
        a = run(ScenarioSpec(path), PROFILE, cfg, regimes=STICKY)[12]
        b = run(ScenarioSpec(FLAT, (event,)), PROFILE, cfg, regimes=STICKY)[12]
        self.assertAlmostEqual(a.supply.eur_per_basket, b.supply.eur_per_basket)
        # Rebound 0: the baseline leaves demand untouched.
        zero = evaluate(scaled_profile(PROFILE, 2.), BASE, None, (1., 10.))["demand_scale"]
        self.assertAlmostEqual(zero, BASE["demand_m"] * 1.1)


class Simulator(unittest.TestCase):
    def test_determinism_and_shape(self):
        spec = ScenarioSpec(EfficiencyPath("historical trend", .3),
                            (Event("x", 12, {"export_loss": .4}, ramp_months=6, duration_months=12),))
        one, two = simulate_all_regimes(spec, PROFILE, BASE), simulate_all_regimes(spec, PROFILE, BASE)
        self.assertEqual(one, two)
        self.assertEqual(set(one), set(REGIMES))
        self.assertTrue(all(len(v) == 132 for v in one.values()))
        self.assertEqual([o.month for o in one["Sticky pricing"]], list(range(132)))
        self.assertEqual(month_label(0), "2026-01")
        self.assertEqual(month_label(131), "2036-12")

    def test_no_events_flat_is_constant(self):
        out = simulate_all_regimes(ScenarioSpec(FLAT), PROFILE, BASE)
        for regime, rows in out.items():
            self.assertEqual(len({(o.fee_eur, o.eur_per_basket) for o in rows}), 1, regime)
        self.assertEqual(out["Sticky pricing"][0].fee_eur, 20.)
        self.assertTrue(out["Sticky pricing"][0].feasible)

    def test_regime_outputs(self):
        ca = ConsumerAssumptions(reference_cost=10.)
        spec = ScenarioSpec(EfficiencyPath("historical trend", .3))
        out = simulate_all_regimes(spec, PROFILE, BASE, ca)
        costs = [o.eur_per_basket for o in out["Sticky pricing"]]
        self.assertLess(costs[-1], costs[0])
        self.assertTrue(all(o.fee_eur == 20. for o in out["Sticky pricing"]))
        self.assertLess(out["Competitive pass-through"][-1].fee_eur, out["Competitive pass-through"][0].fee_eur)
        self.assertGreaterEqual(min(o.fee_eur for o in out["Competitive pass-through"]), 0.)
        premium = simulate_all_regimes(spec, PROFILE, BASE, ConsumerAssumptions(frontier=True))
        self.assertEqual(premium["Premium differentiation"][0].fee_eur, 100.)
        self.assertEqual(premium["Sticky pricing"][0].fee_eur, 20.)

    def test_scarcity_regime_and_capacity_loss(self):
        ca = ConsumerAssumptions(scarcity_surcharge=7.)
        wipe = Event("wipe", 3, {"export_loss": 1.})
        out = simulate_all_regimes(ScenarioSpec(FLAT, (wipe,)), PROFILE, BASE, ca)
        self.assertEqual(out["Scarcity and rationing"][2].fee_eur, 20.)
        self.assertEqual(out["Scarcity and rationing"][3].fee_eur, 27.)   # capacity zero -> scarce
        self.assertEqual(out["Sticky pricing"][3].baskets_per_subscriber, 0)
        self.assertFalse(out["Sticky pricing"][3].feasible)
        self.assertEqual(out["Sticky pricing"][3].sessions_served, 0)

    def test_thresholds_first_month(self):
        recs = run(ScenarioSpec(EfficiencyPath("historical trend", .3)), PROFILE, BASE)
        first = first_month_thresholds(recs)
        self.assertEqual(first["cost_feasible"][20.], 0)
        self.assertGreater(first["cost_feasible"][5.], first["cost_feasible"][10.])
        self.assertIsNone(first["regime_fee"]["Sticky pricing"][10.])
        flat = first_month_thresholds(run(ScenarioSpec(FLAT), PROFILE, BASE))
        self.assertIsNone(flat["cost_feasible"][5.])

    def test_ineligible_service_is_none_not_zero(self):
        out = simulate(ScenarioSpec(FLAT, regime="Competitive pass-through"), PROFILE, BASE, slo=(1e-6, 1e-6))
        self.assertIsNone(out[0].eur_per_basket)
        self.assertIsNone(out[0].sessions_served)
        self.assertFalse(out[0].feasible)
        self.assertEqual(out[0].fee_eur, 20.)


class Config(unittest.TestCase):
    def test_presets_cover_m2_scenarios_and_are_assumed(self):
        _, _, scenarios, _ = load_config()
        raw = json.loads((ROOT / "config/m2_2_events.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["provenance"], "ASSUMED")
        presets = json.loads((ROOT / "config/m2_scenarios.json").read_text(encoding="utf-8"))
        self.assertEqual(scenarios["No events"], ())
        for name, shock in presets.items():
            if name == "Base case":
                continue
            merged = {}
            for e in scenarios[name]:
                merged.update(e.severity)
            self.assertEqual(merged, shock, name)
        self.assertTrue(all(e.provenance == "ASSUMED" for ev in scenarios.values() for e in ev))

    def test_script_outputs(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_m2_2
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a", Path(tmp) / "b"
            run_m2_2.main(first)
            run_m2_2.main(second)
            with (first / "paths.csv").open(encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            summary = json.loads((first / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual((first / "paths.csv").read_bytes(), (second / "paths.csv").read_bytes())
        self.assertEqual(len(rows), 2 * 9 * 4 * 132)
        self.assertEqual(rows[0]["month"], "2026-01")
        self.assertIn("CONDITIONAL", summary["label"])
        flat = summary["results"]["No baseline progress (0%/yr)"]["No events"]
        self.assertEqual(flat["cost_feasible_first_month"]["EUR 5"], "not reached by 2036-12")


class DashboardPage(unittest.TestCase):
    def test_simulator_page_renders(self):
        app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=60).run()
        app.radio(key="navigation").set_value("Event simulator 2026–2036").run()
        self.assertFalse(app.exception)
        self.assertGreaterEqual(len(app.dataframe), 1)
        for regime in REGIMES:
            next(b for b in app.selectbox if b.label == "Simulated commercial regime").select(regime).run()
            self.assertFalse(app.exception, regime)
        next(b for b in app.selectbox if b.label == "Event scenario").select("Combined adverse scenario").run()
        next(b for b in app.selectbox if b.label == "Baseline efficiency case").select("Illustrative baseline 30%/yr").run()
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
