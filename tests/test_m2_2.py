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
from token_floor.production import amortization_per_hour
from token_floor.simulator import (ConsumerAssumptions, combine, first_month_thresholds, load_config, month_label,
                                   reach_summary, run, scaled_profile, simulate, simulate_all_regimes)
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
    def test_rental_discount_composes_with_tariff_and_leaves_other_accounts_unchanged(self):
        shock = {"gpu_tariff": .25, "rental_pass": .4}
        discounted = {**shock, "rental_discount": .75}
        before, after = (evaluate(PROFILE, {"basis": "Rental"}, s) for s in (shock, discounted))
        self.assertAlmostEqual(after["costs"]["Node rental"], before["costs"]["Node rental"] * .25)
        for field in ("marginal", "capacity", "rate", "demand_scale"):
            self.assertEqual(before[field], after[field])
        self.assertEqual(evaluate(PROFILE, {"basis": "Owned"}, discounted), evaluate(PROFILE, {"basis": "Owned"}, shock))
        merged, clipped, _ = combine((Event("a", 0, {"rental_discount": .75}),
                                      Event("b", 0, {"rental_discount": .75})), 0)
        self.assertEqual((merged["rental_discount"], clipped), (.99, ("rental_discount",)))
        for invalid in (-.01, 1.):
            with self.assertRaises(ValueError):
                evaluate(PROFILE, shocks={"rental_discount": invalid})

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
        cost = {fee: v["first_reached"] for fee, v in first["cost_feasible"].items()}
        self.assertEqual(cost[20.], 0)
        self.assertGreater(cost[5.], cost[10.])
        self.assertIsNone(first["regime_fee"]["Sticky pricing"][10.]["first_reached"])
        flat = first_month_thresholds(run(ScenarioSpec(FLAT), PROFILE, BASE))
        self.assertIsNone(flat["cost_feasible"][5.]["first_reached"])
        self.assertIsNone(flat["cost_feasible"][5.]["feasible_every_month_from"])

    def test_reach_summary_cases(self):
        self.assertEqual(reach_summary([True] * 5), {"first_reached": 0, "last_infeasible_month": None,
                                                       "infeasible_spells": [], "feasible_every_month_from": 0})
        self.assertEqual(reach_summary([False] * 3), {"first_reached": None, "last_infeasible_month": 2,
                                                        "infeasible_spells": [], "feasible_every_month_from": None})
        r = reach_summary([False, True, True, False, False, True, False, True, True])
        self.assertEqual((r["first_reached"], r["last_infeasible_month"], r["feasible_every_month_from"]), (1, 6, 7))
        self.assertEqual(r["infeasible_spells"], [(3, 4), (6, 6)])
        end = reach_summary([True, False, False])
        self.assertEqual((end["infeasible_spells"], end["feasible_every_month_from"]), ([(1, 2)], None))

    def test_feasibility_is_not_monotone_under_export_restrictions(self):
        ev = Event("Export restrictions", 12, {"export_loss": .4}, ramp_months=6, duration_months=36,
                   recovery_months=24, persistence=.5)
        cost = first_month_thresholds(run(ScenarioSpec(FLAT, (ev,)), PROFILE, BASE))["cost_feasible"][20.]
        self.assertEqual(cost["first_reached"], 0)
        self.assertEqual(cost["infeasible_spells"], [(16, 71)])   # 2027-05 .. 2031-12
        self.assertEqual(cost["feasible_every_month_from"], 72)

    def test_ineligible_service_is_none_not_zero(self):
        out = simulate(ScenarioSpec(FLAT, regime="Competitive pass-through"), PROFILE, BASE, slo=(1e-6, 1e-6))
        self.assertIsNone(out[0].eur_per_basket)
        self.assertEqual((out[0].sessions_served, out[0].jobs_served), (0.0, 0.0))
        self.assertFalse(out[0].feasible)
        self.assertEqual(out[0].fee_eur, 20.)


class WorkloadRebound(unittest.TestCase):
    def test_default_zero_changes_nothing_and_bounds(self):
        ca = ConsumerAssumptions()
        self.assertEqual(ca.workload_at(37.).baskets, ca.workload.baskets)
        for bad in (-.1, 2.1, float("nan")):
            with self.assertRaises(ValueError):
                ConsumerAssumptions(workload_rebound=bad)
        ConsumerAssumptions(workload_rebound=2.)

    def test_scales_baskets_by_gain_power(self):
        ca = ConsumerAssumptions(workload_rebound=.5)
        path = EfficiencyPath("historical trend", 1.)   # factor(12) = 2
        rec = run(ScenarioSpec(path), PROFILE, BASE, ca, regimes=STICKY)[12]
        self.assertAlmostEqual(rec.workload.baskets, ca.workload.baskets * 2 ** .5)
        plain = run(ScenarioSpec(path), PROFILE, BASE, regimes=STICKY)[12]
        self.assertAlmostEqual(plain.workload.baskets, ca.workload.baskets)
        self.assertEqual(plain.supply, rec.supply)
        # Event gains enter symmetrically: factor 1 and speed_gain 1 -> gain 2
        ev = Event("g", 0, {"speed_gain": 1.}, deviation_from_baseline=True)
        rec = run(ScenarioSpec(FLAT, (ev,)), PROFILE, BASE, ca, regimes=STICKY)[3]
        self.assertAlmostEqual(rec.workload.baskets, ca.workload.baskets * 2 ** .5)

    def test_rebound_delays_thresholds(self):
        g = EfficiencyPath("historical trend", .3)
        first = lambda wr: first_month_thresholds(run(ScenarioSpec(g), PROFILE, BASE, ConsumerAssumptions(workload_rebound=wr),
                                                      regimes=STICKY))["cost_feasible"][5.]["first_reached"]
        self.assertGreater(first(.25), first(0.))
        self.assertIsNone(first(.5))


class MarketBounds(unittest.TestCase):
    def test_demand_scale_out_of_bounds_does_not_raise(self):
        cfg = {**BASE, "rebound": 2.}
        recs = run(ScenarioSpec(EfficiencyPath("historical trend", .35)), PROFILE, cfg, regimes=STICKY)
        flags = [r.market_out_of_bounds for r in recs]
        self.assertFalse(flags[0])
        self.assertTrue(flags[-1])
        self.assertTrue(flags[-1] and all(v is None for v in recs[-1].market.values()))
        self.assertIsNotNone(recs[0].market["equilibrium"])
        # supply side is still computed
        self.assertGreater(recs[-1].supply.baskets_per_subscriber, 0)
        self.assertIsNotNone(recs[-1].supply.eur_per_basket)
        # flag is monotone here: once scaled demand exceeds the bound it stays above
        self.assertEqual(flags, sorted(flags))

    def test_edge_g_with_rebound_and_large_g(self):
        # very large g: demand scale leaves the bound, supply bound on output_tps is still enforced explicitly
        cfg = {**BASE, "rebound": 1.}
        recs = run(ScenarioSpec(EfficiencyPath("historical trend", 1.)), PROFILE, cfg, regimes=STICKY)
        self.assertTrue(recs[-1].market_out_of_bounds or recs[-1].market["equilibrium"] is not None)
        self.assertTrue(any(r.market_out_of_bounds for r in recs))
        with self.assertRaises(ValueError):
            run(ScenarioSpec(EfficiencyPath("historical trend", 100.)), PROFILE, BASE, regimes=STICKY)


class CapitalCost(unittest.TestCase):
    def test_amortization_values(self):
        for r, expected in ((0, 1.0274), (.06, 1.1860), (.08, 1.2408), (.12, 1.3530)):
            self.assertAlmostEqual(amortization_per_hour({**BASE, "capital_rate": r}), expected, places=4)
        self.assertEqual(amortization_per_hour(BASE), 36000 / 4 / 8760)

    def test_tariff_residual_and_zero_rate_residual(self):
        cfg = {**BASE, "capital_rate": .08, "residual_fraction": .3}
        k = 30000 * 1.25 + 6000
        crf = .08 / (1 - 1.08 ** -4)
        self.assertAlmostEqual(amortization_per_hour(cfg, .25), (k - .3 * k * 1.08 ** -4) * crf / 8760, places=12)
        self.assertLess(amortization_per_hour(cfg), amortization_per_hour({**cfg, "residual_fraction": 0}))
        self.assertAlmostEqual(amortization_per_hour({**BASE, "residual_fraction": .5}), 36000 * .5 / 4 / 8760)

    def test_default_results_unchanged_and_bounds(self):
        explicit = evaluate(PROFILE, {**BASE, "basis": "Owned", "capital_rate": 0, "residual_fraction": 0}, None, (1., 10.))
        old_style = 36000 / (4 * 365 * 24) / (explicit["rate"] * BASE["planned_load"] * .95 * .95)
        self.assertAlmostEqual(explicit["costs"]["Hardware amortization"], old_style, places=12)
        costly = evaluate(PROFILE, {**BASE, "basis": "Owned", "capital_rate": .08}, None, (1., 10.))
        self.assertGreater(costly["sustainable"], explicit["sustainable"])
        for key, bad in (("capital_rate", .31), ("capital_rate", -.01), ("residual_fraction", .51)):
            with self.assertRaises(ValueError):
                evaluate(PROFILE, {**BASE, key: bad}, None, (1., 10.))

    def test_labels_and_credit_preset(self):
        raw = json.loads((ROOT / "config/m2_2_events.json").read_text(encoding="utf-8"))
        rates = raw["capital_rate_scenarios"]
        self.assertEqual(rates["provenance"], "ASSUMED")
        self.assertEqual([rates[k] for k in ("Hyperscaler, low", "Hyperscaler, high", "Neocloud, low", "Neocloud, high")],
                         [.06, .08, .10, .13])
        name = "Credit tightening (ASSUMED mapping to grid_delay)"
        self.assertEqual(set(raw["scenarios"][name]["events"][0]["severity"]), {"grid_delay"})


class Config(unittest.TestCase):
    def test_rental_discounts_recover_and_undo_flat_efficiency_thresholds(self):
        _, ca, scenarios, _ = load_config()
        for scenario, fee, first, lost in (("GPU rental discount 10%", 10., 19, 42),
                                           ("GPU rental discount 75%", 5., 24, 37)):
            records = run(ScenarioSpec(FLAT, scenarios[scenario]), PROFILE, {**BASE, "basis": "Rental"}, ca, regimes=STICKY)
            self.assertEqual(records[0].supply, records[48].supply)
            threshold = first_month_thresholds(records, ca)["cost_feasible"][fee]
            self.assertEqual(threshold["first_reached"], first)
            self.assertEqual(threshold["infeasible_spells"], [(lost, 131)])
            self.assertIsNone(threshold["feasible_every_month_from"])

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
            sens_text = (first / "sensitivity.csv").read_text(encoding="utf-8")
            self.assertEqual(sens_text, (second / "sensitivity.csv").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 2 * 2 * 12 * 4 * 132)
        rebound = summary["rental_discount_workload_check"]["cost_feasible"]["Rental"]
        deep = rebound["Illustrative baseline 30%/yr"]["GPU rental discount 75%"]["EUR 5"]
        self.assertEqual(deep["first_reached"], "2027-12")
        self.assertEqual(deep["infeasible_spells_after_first_reached"], ["2029-05..2036-12"])
        self.assertEqual(rows[0]["month"], "2026-01")
        self.assertEqual({r["basis"] for r in rows}, {"Rental", "Owned"})
        self.assertIn("CONDITIONAL", summary["label"])
        flat = summary["results"]["Rental"]["No baseline progress (0%/yr)"]["No events"]
        self.assertEqual(flat["cost_feasible"]["EUR 5"]["first_reached"], "not reached by 2036-12")
        export = summary["results"]["Rental"]["No baseline progress (0%/yr)"]["Semiconductor export restrictions"]
        self.assertEqual(export["cost_feasible"]["EUR 20"]["infeasible_spells_after_first_reached"], ["2027-05..2031-12"])
        self.assertEqual(summary["results"]["Owned"]["No baseline progress (0%/yr)"]["No events"]
                         ["cost_feasible"]["EUR 5"]["first_reached"], "2026-01")
        self.assertIn("energy_shock has no effect under Rental", summary["basis_note"])
        self.assertIn("EUR 18.16", summary["regime_fee_note"])
        sens = list(csv.DictReader(sens_text.splitlines()))
        self.assertTrue(any(r["provenance"] == "ASSUMED fleet-per-subscriber ratio" for r in sens))
        self.assertEqual({r["parameter"] for r in sens} - {"reference"},
                         {"baseline efficiency g", "margin", "overhead EUR", "EUR per USD", "subscribers",
                          "workload_rebound", "capital_rate (Owned only)"})
        self.assertEqual({r["basis"] for r in sens if r["parameter"].startswith("capital_rate")}, {"Owned"})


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
        next(b for b in app.selectbox if b.label == "Event scenario").select("GPU rental discount 75%").run()
        next(b for b in app.number_input if b.label == "Workload rebound (assumed elasticity)").set_value(.5).run()
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
