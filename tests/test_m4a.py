"""M4a checks: SEC capex derivation, stock-flow conservation, delay correctness, regime hysteresis, calibration cutoff,
determinism, engine coupling, export contract, and that the M3 exports are unchanged (DECISIONS #44, #49-#53)."""
import copy
import csv
import hashlib
import json
import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from token_floor import capex, engine_manifest, sd, sd_runs, sd_validation as v  # noqa: E402
from token_floor.audit import load_comparisons  # noqa: E402
from token_floor.production import produce  # noqa: E402
from token_floor.simulator import scaled_profile  # noqa: E402
from token_floor.structural import BASE, ZERO, profile_from_row  # noqa: E402


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def entry(start, end, val, accn, filed, form="10-Q"):
    return dict(start=start, end=end, val=val, accn=accn, form=form, filed=filed)


class CapexDerivation(unittest.TestCase):
    def setUp(self):
        # Calendar filer, FY2024: YTD cumulatives as 10-Qs report them, then the 10-K year.
        self.entries = [
            entry("2024-01-01", "2024-03-31", 10, "a1", "2024-04-30"),
            entry("2024-01-01", "2024-06-30", 25, "a2", "2024-07-30"),
            entry("2024-04-01", "2024-06-30", 15, "a2", "2024-07-30"),
            entry("2024-01-01", "2024-09-30", 45, "a3", "2024-10-30"),
            entry("2024-01-01", "2024-12-31", 70, "a4", "2025-02-05", "10-K"),
        ]

    def test_quarters_from_ytd_and_reported_facts(self):
        recs = {r["fiscal_quarter"]: r for r in capex.build_quarters("GOOGL", self.entries, 2024, 2024)}
        self.assertEqual([recs[n]["value_usd"] for n in (1, 2, 3, 4)], [10, 15, 20, 25])
        self.assertEqual(recs[2]["method"], "reported_3_month_fact")
        self.assertEqual(recs[3]["method"], "derived_ytd9_minus_ytd6")
        self.assertEqual(recs[4]["method"], "derived_fy_minus_ytd9")
        self.assertEqual(recs[4]["filed"], "2025-02-05")          # known only when the 10-K was filed
        self.assertEqual(recs[3]["filed"], "2024-10-30")
        self.assertEqual(sum(r["value_usd"] for r in recs.values()), 70)

    def test_missing_component_gives_no_quarter_never_zero(self):
        entries = [e for e in self.entries if e["end"] != "2024-09-30"]
        recs = {r["fiscal_quarter"] for r in capex.build_quarters("GOOGL", entries, 2024, 2024)}
        self.assertEqual(recs, {1, 2})                              # Q3 and Q4 need YTD9

    def test_first_reported_value_wins_and_revision_is_kept(self):
        entries = self.entries + [entry("2024-01-01", "2024-03-31", 12, "b1", "2025-04-30")]
        rec = capex.build_quarters("GOOGL", entries, 2024, 2024)[0]
        self.assertEqual((rec["value_usd"], rec["latest_filed_value_usd"], rec["latest_filed"]), (10, 12, "2025-04-30"))

    def test_non_periodic_forms_are_ignored(self):
        entries = self.entries + [entry("2024-01-01", "2024-03-31", 999, "z", "2024-04-01", "8-K")]
        self.assertEqual(capex.build_quarters("GOOGL", entries, 2024, 2024)[0]["value_usd"], 10)

    def test_non_calendar_fiscal_years_and_calendar_quarter_mapping(self):
        msft = capex.quarter_record("MSFT", 2025, 2, capex.index_entries(
            [entry("2024-10-01", "2024-12-31", 7, "m", "2025-01-29")], "first"))
        self.assertEqual((msft["period_start"], msft["period_end"], msft["calendar_quarter"]),
                         ("2024-10-01", "2024-12-31", "2024Q4"))
        self.assertEqual(capex.calendar_quarter(capex.parse("2025-06-01"), capex.parse("2025-08-31")), "2025Q3")   # Oracle FQ1
        self.assertEqual(capex.calendar_quarter(capex.parse("2025-09-01"), capex.parse("2025-11-30")), "2025Q4")   # Oracle FQ2
        self.assertEqual(capex.fiscal_year_start("ORCL", 2026).isoformat(), "2025-06-01")

    def test_stored_panel_is_complete_and_traceable(self):
        rows = list(csv.DictReader((ROOT / "data/processed/m4a/capex_quarterly.csv").open(encoding="utf-8")))
        self.assertEqual(len(rows), 155)
        self.assertEqual(len({(r["ticker"], r["calendar_quarter"]) for r in rows}), 155)
        for r in rows:
            self.assertGreater(int(r["value_usd"]), 0)
            self.assertTrue(r["accession"] and r["filed"] and r["retrieved"] and r["filing_url"].startswith("https://www.sec.gov/"))
            self.assertLessEqual(max(c["filed"] for c in json.loads(r["components_json"])), r["filed"])
        # Calendar-year 2025 sums equal the annual figures printed in the FY2025 10-Ks (cash-flow statement captions).
        for ticker, annual in (("AMZN", 131819), ("GOOGL", 91447), ("META", 69691)):
            total = sum(int(r["value_usd"]) for r in rows if r["ticker"] == ticker and r["calendar_quarter"].startswith("2025"))
            self.assertEqual(total, annual * 10 ** 6, ticker)
        raw_check = read_json("data/processed/m4a/capex_summary.json")
        for ticker, audit in raw_check["audit"].items():
            self.assertEqual(audit["fiscal_year_end_mismatches"], [], ticker)


class RegimeRule(unittest.TestCase):
    rule = sd.RegimeRule()

    def test_hysteresis_keeps_regime_inside_bands(self):
        r = self.rule
        self.assertEqual(r.step("glut", (r.glut_enter + r.glut_exit) / 2), "glut")
        self.assertEqual(r.step("balanced", (r.glut_enter + r.glut_exit) / 2), "balanced")
        self.assertEqual(r.step("shortage", (r.shortage_exit + r.shortage_enter) / 2), "shortage")
        self.assertEqual(r.step("balanced", (r.shortage_exit + r.shortage_enter) / 2), "balanced")

    def test_switching_only_across_thresholds_and_no_chatter(self):
        r = self.rule
        regime, history = "glut", []
        for x in (.5, .6, .66, .64, .6, .5, .56, .54, 1.0, 1.06, 1.0, .96, .94, .96):
            regime = r.step(regime, x)
            history.append(regime)
        self.assertEqual(history[:6], ["glut", "glut", "balanced", "balanced", "balanced", "glut"])
        self.assertEqual(history[6:8], ["glut", "glut"])        # .56 and .54 stay glut (exit is .65)
        self.assertEqual(history[8:], ["balanced", "shortage", "shortage", "shortage", "balanced", "balanced"])
        # Exhaustive property over a grid: a regime change always crosses the relevant threshold.
        grid = [i / 100 for i in range(20, 140)]
        for start in sd.REGIME_NAMES:
            for x in grid:
                nxt = r.step(start, x)
                if nxt != start:
                    if start == "glut":
                        self.assertGreater(x, r.glut_exit)
                    elif start == "shortage":
                        self.assertLess(x, r.shortage_exit)
                    else:
                        self.assertTrue(x <= r.glut_enter or x >= r.shortage_enter)
        # A path cannot go from glut straight to shortage except through the balanced state within one step's evaluation.
        self.assertEqual(r.step("glut", 1.5), "shortage")         # passes through balanced in the same step: documented
        self.assertEqual(r.step("shortage", .1), "glut")

    def test_invalid_thresholds_raise(self):
        with self.assertRaises(ValueError):
            sd.RegimeRule(glut_enter=.7, glut_exit=.65)
        with self.assertRaises(ValueError):
            sd.RegimeRule(shortage_exit=1.1, shortage_enter=1.05)

    def test_spells(self):
        self.assertEqual(sd.spells(["a", "a", "b", "a"]), [dict(regime="a", start=0, end=1), dict(regime="b", start=2, end=2),
                                                         dict(regime="a", start=3, end=3)])


class Stocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = v.load_panel()
        cls.cfg = sd_runs.config()
        cls.rule = sd_runs.rule_from(cls.cfg)

    def test_conservation_every_scenario_and_life(self):
        for sid in self.cfg["scenarios"]:
            for life in (3, 6):
                res = sd_runs.run_scenario(self.panel, self.cfg, sid, sd.SDParams(life_years=life), self.rule)
                scale = res["initial"]["capital_in_service_usd"]
                self.assertLess(abs(res["stock_check"]["capital_identity_residual"]) / scale, 1e-12, (sid, life))
                self.assertLess(abs(res["stock_check"]["pipeline_identity_residual"]) / scale, 1e-12, (sid, life))
                rows = res["rows"]
                for a, b in zip(rows, rows[1:]):     # K_{t+1} = K_t(after retirement) + completions_t - retirements_{t+1}
                    self.assertAlmostEqual(b["capital_in_service"] + b["retirements"],
                                           a["capital_in_service"] + a["completions"], delta=1e-9 * scale)
                    self.assertGreaterEqual(b["orders"], 0)
                    self.assertGreaterEqual(b["under_construction"], 0)

    def _model(self, delay, substeps):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        params = sd.SDParams(construction_delay=delay)
        tb = sd.CostTables(profile_from_row(row), None, .3, 0, 131, params)
        return sd.SDModel(tb, params, sd.DemandPath(.3), substeps=substeps)

    def test_third_order_delay_matches_erlang3_step_response(self):
        delay, n = 18., 200
        model = self._model(delay, n)
        s = model.initial_state(1e12, [0., 0., 0.], [0.] * 48, 1., 1.)
        cum, got = 0., []
        for _ in range(60):
            cum += model.advance(s, 1., 0.)
            got.append(cum)

        def erlang_cdf(t):
            x = 3 * t / delay
            return 1 - math.exp(-x) * (1 + x + x * x / 2)

        for k in (6, 12, 18, 24, 36, 60):
            integral = sum((erlang_cdf(i * .01) + erlang_cdf((i + 1) * .01)) / 2 * .01 for i in range(k * 100))
            self.assertAlmostEqual(got[k - 1], integral, delta=2e-3 * max(1, integral), msg=k)
        self.assertAlmostEqual(cum - 60, -delay, delta=.15 * delay * .05 + .1)   # lag in stock terms equals the mean delay

    def test_delay_mean_transit_equals_parameter_under_impulse(self):
        for delay in (6., 18., 36.):
            model = self._model(delay, 100)
            s = model.initial_state(1e12, [0., 0., 0.], [0.] * 48, 1., 1.)
            comps = [model.advance(s, 1., 0.)] + [model.advance(s, 0., 0.) for _ in range(400)]
            total = sum(comps)
            mean = sum((i + .5) * c for i, c in enumerate(comps)) / total
            self.assertAlmostEqual(total, 1., places=3)
            self.assertAlmostEqual(mean, delay + .5, delta=.02 * delay + .05)

    def test_fixed_life_retirement_returns_each_cohort_after_exactly_L_months(self):
        model = self._model(18., 4)
        life = model.p.life_months
        history = [0.] * (life - 1) + [5.]       # one cohort completed in month -1
        history = [0.] * (life - len(history)) + history
        s = model.initial_state(5., [0., 0., 0.], history, 1., 1.)
        s["comp"] = [0.] * 3 + [7.] + [0.] * (life - 4)   # cohort of 7 completed at month -(life-3)
        retired = [model.retirement(s) if (s.update(month=m) or True) else 0 for m in range(life)]
        self.assertEqual(retired.index(7.), 3)
        self.assertEqual(sum(retired), 7.)

    def test_utilization_feedback_uses_existing_engine_relation(self):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        params = sd.SDParams(life_years=5, capital_rate=.06)
        tb = sd.CostTables(profile_from_row(row), None, .3, 0, 20, params)
        base = {**BASE, "installed_gpus": sd.N_REF, "pipeline_nodes": 0, "delay_days": 0, "life_years": 5, "capital_rate": .06}
        for month in (0, 7, 20):
            profile = scaled_profile(profile_from_row(row), 1.3 ** (month / 12))
            for u in (.08, .3, .75, 1.):
                for basis in ("Owned", "Rental"):
                    direct = produce(profile, {**base, "basis": basis, "planned_load": u}, ZERO, sd.SLO)["sustainable"]
                    got = tb.owned_cost(month, u) if basis == "Owned" else tb.rental_cost(month, u)
                    self.assertAlmostEqual(got, direct, places=12)
        self.assertGreater(tb.owned_cost(0, .3), tb.owned_cost(0, 1.))       # lower load, higher unit cost
        self.assertAlmostEqual(tb.rental_cost(0, .5, 1.1), tb.rental_v[0] + 1.1 * tb.rental_f[0] / .5)

    def test_dimensionless_paths_do_not_depend_on_the_capital_to_capacity_convention(self):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        outs = []
        for factor in (1., 3.7):
            params = sd.SDParams()
            tb = sd.CostTables(profile_from_row(row), None, .3, 0, 131, params)
            tb.kappa = [k * factor for k in tb.kappa]
            model = sd.SDModel(tb, params, sd.DemandPath(.3), self.rule)
            orders = sd_runs.monthly_orders(self.panel)
            stages, comp = sd.spin_up(orders, params.construction_delay)
            state, z0 = sd.solve_initial(model, sum(comp[-params.life_months:]), stages, comp, orders[-1])
            outs.append((z0, [(r["orders"], r["demand_pressure"], r["utilization"]) for r in model.run(state, 60)]))
        self.assertAlmostEqual(outs[0][0], outs[1][0], places=9)
        for a, b in zip(outs[0][1], outs[1][1]):
            for x, y in zip(a, b):
                self.assertAlmostEqual(x / max(abs(x), 1e-30), y / max(abs(x), 1e-30), places=9)

    def test_regimes_follow_declared_thresholds_in_runs(self):
        res = sd_runs.run_scenario(self.panel, self.cfg, "bust", sd.SDParams(), self.rule)
        regimes = [r["regime"] for r in res["rows"]]
        prev = res["rows"][0]["regime"]
        for r in res["rows"][1:]:
            self.assertEqual(r["regime"], self.rule.step(prev, r["perceived_pressure"]))
            prev = r["regime"]
        self.assertIn("glut", regimes)
        self.assertEqual(sd.spells(regimes), res["spells"])

    def test_unreachable_initial_condition_is_reported_not_forced(self):
        params = sd.SDParams(adjustment_time=36., supply_line_weight=1., construction_delay=36.)
        tiny = sd_runs.run_scenario(self.panel, {**self.cfg, "scenarios": self.cfg["scenarios"]}, "steady", params, self.rule)
        self.assertTrue("rows" in tiny or "error" in tiny)       # either solved or explicitly reported; never silent

    def test_parameter_bounds(self):
        with self.assertRaises(ValueError):
            sd.SDParams(adjustment_time=0.)
        with self.assertRaises(ValueError):
            sd.SDParams(target_utilization=1.)
        with self.assertRaises(ValueError):
            sd.DemandPath(-1.)


class SpecificationF2(unittest.TestCase):
    """Zero-growth behaviour of the supply-line rule (QuantReviewer F2)."""

    def _zero_growth(self, form, months=480):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        params = sd.SDParams(supply_line_form=form, adjustment_time=24.)
        tb = sd.CostTables(profile_from_row(row), None, 0., 0, months - 1, params)
        model = sd.SDModel(tb, params, sd.DemandPath(0.))
        Lm, K0, T = params.life_months, 1e12, params.construction_delay / 3
        comp = [K0 / Lm] * Lm
        cap0, z0 = (K0 - comp[0]) * tb.kappa[0], 1.3
        scale0 = z0 * cap0 * (tb.owned_cost(0, params.target_utilization) / tb.anchor) ** tb.elasticity
        state = model.initial_state(K0, [K0 / Lm * T] * 3, comp, z0, scale0)
        return [r["perceived_pressure"] for r in model.run(state, months)], params

    def test_anchored_form_converges_to_target_at_zero_growth_legacy_does_not(self):
        z, params = self._zero_growth("anchored")
        mean = sum(z[240:]) / len(z[240:])
        self.assertAlmostEqual(mean / params.target_utilization, 1., delta=.06)
        zl, _ = self._zero_growth("legacy")
        self.assertGreater(sum(zl[240:]) / len(zl[240:]) / params.target_utilization, 1.15)   # legacy: about 1 + w tau_c / L

    def test_initial_smoothed_retirement_and_default_substeps(self):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        params = sd.SDParams()
        tb = sd.CostTables(profile_from_row(row), None, .3, 0, 5, params)
        model = sd.SDModel(tb, params, sd.DemandPath(.3))
        self.assertEqual(model.n, 8)
        s = model.initial_state(10., [0., 0., 0.], [1.] * 48, 1., 1.)
        self.assertEqual(s["r_hat"], 1.)

    def test_variable_cost_pricing_deepens_glut_margins(self):
        panel, cfg = v.load_panel(), sd_runs.config()
        rule = sd_runs.rule_from(cfg)
        normal = sd_runs.run_scenario(panel, cfg, "bust", sd.SDParams(), rule)
        variable = sd_runs.run_scenario(panel, cfg, "bust", sd.SDParams(pricing="variable_cost"), rule)
        self.assertLess(min(r["margin"] for r in variable["rows"]), min(r["margin"] for r in normal["rows"]))
        self.assertLessEqual(min(r["price_usd_per_basket"] for r in variable["rows"]),
                             min(r["price_usd_per_basket"] for r in normal["rows"]))
        with self.assertRaises(ValueError):
            sd.SDParams(pricing="free")


class Calibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = v.load_panel()

    def test_split_uses_quarter_and_filing_date(self):
        cal, hold = v.split(self.panel)
        self.assertEqual((cal[0]["quarter"], cal[-1]["quarter"], hold[0]["quarter"]), ("2019Q1", "2024Q4", "2025Q1"))
        self.assertTrue(all(r["quarter"] <= v.CUTOFF_QUARTER and r["filed"] <= v.CUTOFF_FILED for r in cal))
        self.assertTrue(all(r["quarter"] > v.CUTOFF_QUARTER or r["filed"] > v.CUTOFF_FILED for r in hold))
        late = dict(self.panel[0], quarter="2024Q3", filed="2025-05-01")     # old quarter, filed after the cutoff
        self.assertFalse(v.is_calibration(late))

    def test_calibration_never_reads_holdout_data(self):
        cal, hold = v.split(self.panel)
        params = sd.SDParams()
        base = v.calibrate(self.panel, params, 3 * len(cal))
        self.assertEqual(max(base["used_quarters"]), "2024Q4")
        self.assertLessEqual(base["max_filed_used"], v.CUTOFF_FILED)
        tampered = copy.deepcopy(self.panel)
        for r in tampered:
            if r["quarter"] > v.CUTOFF_QUARTER:
                r["total_usd"] *= 10                        # any change to hold-out values must not move the fit
            if r["quarter"] > v.CUTOFF_QUARTER:
                r["filed"] = "2030-01-01"
        again = v.calibrate(tampered, params, 3 * len(cal))
        self.assertEqual(base, again)
        # A calibration-window row filed after the cutoff must be excluded too.
        late = copy.deepcopy(self.panel)
        late[-8]["filed"] = "2025-06-30"                     # 2024Q4 filed late in this synthetic copy
        self.assertEqual(v.split(late)[0][-1]["quarter"], "2024Q3")

    def test_calibration_set_matches_filing_dates_in_raw_panel(self):
        rows = list(csv.DictReader((ROOT / "data/processed/m4a/capex_quarterly.csv").open(encoding="utf-8")))
        by_q = {}
        for r in rows:
            by_q.setdefault(r["calendar_quarter"], []).append(r["filed"])
        for q in v.split(self.panel)[0]:
            self.assertLessEqual(max(by_q[q["quarter"]]), v.CUTOFF_FILED)

    def test_pattern_check_is_deterministic_and_matches_stored_result(self):
        a = v.pattern_check(self.panel)
        b = v.pattern_check(self.panel)
        self.assertEqual(a, b)
        stored = read_json("data/processed/m4a/capex_validation.json")
        self.assertEqual(json.loads(json.dumps(a, sort_keys=True)), {k: stored[k] for k in a})

    def test_criteria_are_applied_as_declared(self):
        r = v.pattern_check(self.panel)
        self.assertEqual(r["verdict"], "PASS" if all(r["criteria"].values()) else "FAIL")
        self.assertEqual(r["criteria"]["C1_sd_holdout_mape_at_most_25pct"], r["holdout"]["sd"]["mape"] <= .25)
        self.assertIn("not empirical validation", r["label"])

    def test_baselines_use_only_calibration_window(self):
        cal, hold = v.split(self.panel)
        b = v.baselines(cal, len(hold))
        self.assertEqual(b["persistence"], [cal[-1]["total_usd"]] * len(hold))
        changed = copy.deepcopy(self.panel)
        for r in changed:
            if r["quarter"] > v.CUTOFF_QUARTER:
                r["total_usd"] = 1.
        self.assertEqual(v.baselines(v.split(changed)[0], len(hold)), b)

    def test_metrics_edge_cases(self):
        m = v.metrics([1., 2.], [1., 4.])
        self.assertAlmostEqual(m["mape"], .25)
        self.assertEqual(v.sse(None, [1.]), float("inf"))
        self.assertEqual(v.declines([1, 2, 1, 3, 3]), [2])

    def test_identification_rule_flags_edge_minima_as_not_identified(self):
        stored = read_json("data/processed/m4a/capex_validation.json")["identification"]
        self.assertEqual({r["parameter"] for r in stored}, set(sd.PARAMETERS))
        for r in stored:
            sses = [p["calibration_sse"] for p in r["points"]]
            expected = (max(sses) / min(sses) - 1 > v.IDENT_TOL) and 0 < sses.index(min(sses)) < len(sses) - 1
            self.assertEqual(r["status"].startswith("WEAKLY"), expected, r["parameter"])


class StoredValidation(unittest.TestCase):
    def test_identification_and_alternatives_recompute_to_the_stored_file(self):
        panel = v.load_panel()
        stored = read_json("data/processed/m4a/capex_validation.json")
        fresh = json.loads(json.dumps(v.identification(panel), sort_keys=True))
        self.assertEqual(fresh, stored["identification"])
        official = {k: stored[k] for k in ("fitted", "holdout")}
        self.assertEqual(json.loads(json.dumps(v.alternatives(panel, official), sort_keys=True)), stored["alternatives"])

    def test_official_path_is_pinned_at_four_substeps_and_posthoc_k_differs(self):
        stored = read_json("data/processed/m4a/capex_validation.json")
        self.assertEqual(v.OFFICIAL_SUBSTEPS, 4)
        self.assertAlmostEqual(stored["fitted"]["sse"], 0.342882, places=6)       # unchanged official check (N2)
        self.assertAlmostEqual(stored["holdout"]["sd"]["mape"], 0.43415, places=5)
        post = next(a for a in stored["alternatives"] if a["id"] == "post_hoc_anchored_rule_refit")
        self.assertNotAlmostEqual(post["k_ratio"], post["official_k_ratio"], places=1)   # equal g is a grid coincidence (N5)
        self.assertAlmostEqual(post["growth_used"], stored["fitted"]["growth"], places=9)

    def test_stored_identification_statuses_follow_the_declared_rule_and_prose_matches(self):
        stored = {r["parameter"]: r for r in read_json("data/processed/m4a/capex_validation.json")["identification"]}
        self.assertEqual(stored["construction_delay"]["argmin_index"], 0)       # minimum at the 6-month edge
        self.assertTrue(stored["construction_delay"]["status"].startswith("NOT"))
        self.assertTrue(stored["perception_time"]["status"].startswith("WEAKLY"))
        report = (ROOT / "reports/M4a_validation.md").read_text(encoding="utf-8")
        self.assertIn(f"{stored['construction_delay']['sse_spread'] * 100:.0f}%", report)
        self.assertIn(f"{stored['perception_time']['sse_spread'] * 100:.0f}%", report)
        best = min(p["holdout_mape"] for r in stored.values() for p in r["points"])
        self.assertIn(f"{best * 100:.1f}%", report)
        self.assertNotIn("32.4%", report)


class Determinism(unittest.TestCase):
    def test_forward_runs_are_identical_twice(self):
        panel = v.load_panel()
        a = sd_runs.run_scenario(panel, sd_runs.config(), "pause", sd.SDParams(life_years=5), sd_runs.rule_from(sd_runs.config()))
        b = sd_runs.run_scenario(panel, sd_runs.config(), "pause", sd.SDParams(life_years=5), sd_runs.rule_from(sd_runs.config()))
        self.assertEqual(a, b)


class Exports(unittest.TestCase):
    def test_m3_rows_unchanged_since_m3_1(self):
        fixture = read_json("tests/fixtures/m3_rows_sha256.json")["datasets"]
        for name, digest in fixture.items():
            rows = read_json(f"exports/v2/{name}.json")["rows"]
            got = hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
            self.assertEqual(got, digest, name)

    def test_contract_version_and_new_datasets(self):
        for name in ("sd_paths", "sd_regimes", "sd_capex_validation", "engine_manifest", "evidence"):
            d = read_json(f"exports/v2/{name}.json")
            self.assertEqual(d["contract_version"], "2.2.0")
        self.assertEqual(len(list((ROOT / "exports/v2").glob("*.json"))), 30)

    def test_paths_and_regimes_exports(self):
        paths = read_json("exports/v2/sd_paths.json")["rows"]
        regimes = {r["run_id"]: r for r in read_json("exports/v2/sd_regimes.json")["rows"]}
        self.assertEqual(len(paths), 5 * 4 + 7 * 2 + 2)
        self.assertEqual(sum(p["variant"] == "variable_cost_pricing" for p in paths), 2)
        for p in paths:
            self.assertEqual(p["status"], "ok", p["run_id"])
            self.assertEqual(p["params"]["supply_line_form"], "anchored")
            self.assertEqual(len(p["summary"]["overlay_2026"]), 3)
            self.assertEqual([o["quarter"] for o in p["summary"]["overlay_2026"]], ["2026Q1", "2026Q2", "2026Q3"])
            self.assertEqual(len(p["series"]["orders_usd"]), 132)
            spell_months = sum(s["months"] for s in regimes[p["run_id"]]["spells"])
            self.assertEqual(spell_months, 132)
            self.assertEqual(regimes[p["run_id"]]["months_in_regime"], {k: p["regime"].count(k) for k in ("glut", "balanced", "shortage")})
        self.assertNotIn("probab", json.dumps(regimes["bust|life4"]).replace("no probabilities", ""))

    def test_sd_family_model_version_and_limitations(self):
        for name in ("sd_paths", "sd_regimes", "sd_capex_validation"):
            d = read_json(f"exports/v2/{name}.json")
            self.assertEqual((d["family"], d["model_version"]), ("m4a_sd", "4a.1.0"), name)
        for name in ("frontier_points", "paths", "engine_manifest"):
            self.assertEqual(read_json(f"exports/v2/{name}.json")["family"], "m3", name)
        text = " ".join(read_json("exports/v2/sd_paths.json")["limitations"])
        for needle in ("financing, energy", "operating cash flow", "observed calendar-2025", "nominal and undeflated", "START of the month"):
            self.assertIn(needle, text)
        paths = read_json("exports/v2/sd_paths.json")["rows"]
        steady = next(p for p in paths if p["run_id"] == "steady|life4")
        self.assertIn(f"steady {steady['summary']['orders_2036_usd'] / 1e12:.2f}tn", text)
        reg = " ".join(read_json("exports/v2/sd_regimes.json")["limitations"])
        by_id = {p["run_id"]: p for p in paths}
        self.assertIn(f"{by_id['steady|life4']['summary']['z_over_target_last_24_months']:.2f} steady", reg)
        self.assertIn(f"{by_id['fast|life4']['summary']['z_over_target_last_24_months']:.2f} fast", reg)
        for needle in ("ASSUMED lag rule", "1.40", "not an empirical finding", "start in shortage"):
            self.assertIn(needle, reg)
        z0 = [p["initial"]["z0"] for p in paths]
        self.assertIn(f"{min(z0):.3f}-{max(z0):.3f}", reg)
        self.assertLess(min(z0), 1.01)                                                 # not every run starts in shortage
        self.assertEqual(text.count("FAIL"), 1)                                         # no duplicate FAIL entry (N4)
        self.assertIn("first-order approximation", text)
        val = " ".join(read_json("exports/v2/sd_capex_validation.json")["limitations"])
        for needle in ("finance-lease", "net of proceeds", "one month", "self-attested"):
            self.assertIn(needle, val)

    def test_validation_export_carries_cutoff_label_and_provenance(self):
        rows = read_json("exports/v2/sd_capex_validation.json")["rows"]
        summary = next(r for r in rows if r["kind"] == "summary")
        self.assertIn("not empirical validation", summary["label"])
        self.assertEqual(summary["cutoff_quarter"], "2024Q4")
        self.assertEqual(sum(r["kind"] == "observed" for r in rows), 155)
        self.assertTrue(all(r["accession"] and r["filed"] and r["retrieved"] for r in rows if r["kind"] == "observed"))
        quarters = [r for r in rows if r["kind"] == "quarter"]
        self.assertTrue(all(r["sd_usd"] is not None for r in quarters))
        self.assertTrue(all(r["persistence_usd"] is None for r in quarters if r["split"] == "calibration"))

    def test_frontier_points_match_frontier_sweep(self):
        from token_floor import frontier
        rows = read_json("exports/v2/frontier_points.json")["rows"]
        design = [r for r in rows if r["kind"] == "design"]
        sets = [r for r in rows if r["kind"] == "set"]
        self.assertEqual((len(design), len(sets)), (1, 3 * 2 * 2 * 2))
        points = design[0]["points"]
        self.assertEqual(len(points), 1024)
        unit = frontier.sobol(1024, 6)       # engine order: recompute and compare to the rounded natural coordinates
        for u, p in zip(unit[:50] + unit[-50:], points[:50] + points[-50:]):
            self.assertEqual(p, [frontier.sig4(frontier.real_values(u)[i]) for i in frontier.IDS])
        sweep = {(r["scenario_id"], r["basis"], r["measure"], r["threshold_eur"], r["deadline"]): r
                 for r in read_json("exports/v2/frontier_sweep.json")["rows"]}
        checked = 0
        for r in sets:
            first = r["first_reached_month_index"]
            self.assertEqual(len(first), 1024)
            for deadline, flags in r["feasible_by_deadline"].items():
                key = (r["scenario_id"], r["basis"], r["measure"], r["threshold_eur"], deadline)
                self.assertEqual(flags.count("1"), sweep[key]["n_feasible"], key)
                self.assertEqual(r["n_feasible"][deadline], sweep[key]["n_feasible"])
                limit = frontier.deadline_index(deadline)
                self.assertEqual(flags, "".join("1" if f is not None and f <= limit else "0" for f in first))
                checked += 1
        self.assertEqual(checked, 72)

    def test_manifest_marks_m4a_honestly(self):
        rows = {m["id"]: m for m in engine_manifest.rows()}
        self.assertEqual(rows["m4a_system_dynamics"]["status"], "PARTIAL")
        self.assertEqual(rows["threshold_regimes"]["status"], "IMPLEMENTED")
        self.assertIn("FAILED", " ".join(rows["m4a_system_dynamics"]["limitations"]))
        self.assertEqual(rows["m5_abm"]["status"], "PLANNED")
        self.assertEqual(len(rows), 11)


if __name__ == "__main__":
    unittest.main()
