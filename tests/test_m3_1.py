"""M3.1 checks: exact variance decomposition, Sobol sweep, whole-node spare, engine manifest (DECISIONS #44-#47)."""
import json
import math
import subprocess
import sys
import unittest
from itertools import product
from pathlib import Path
from statistics import fmean, pvariance

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from token_floor import anova, engine_manifest, frontier, grid_variance, m3  # noqa: E402
from token_floor.sobol import sobol  # noqa: E402


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Anova(unittest.TestCase):
    def test_terms_sum_to_total_variance_for_an_arbitrary_function(self):
        shape = (2, 3, 4, 2)
        values = {i: math.sin(1 + i[0] + 2 * i[1] * i[2]) + i[3] * i[0] + .1 * i[1] ** 2 for i in
                  product(*(range(n) for n in shape))}
        result = anova.decompose(values, shape)
        brute = pvariance(list(values.values()))
        self.assertAlmostEqual(result["variance"], brute, places=12)
        self.assertAlmostEqual(math.fsum(result["terms"].values()), brute, places=12)
        self.assertEqual(len(result["terms"]), 2 ** 4 - 1)
        self.assertTrue(all(v >= -1e-15 for v in result["terms"].values()))

    def test_additive_function_has_no_interaction_and_known_main_effects(self):
        shape = (3, 4)
        a, b = [0., 1., 5.], [0., 2., 2., 8.]
        values = {(i, j): 7 + a[i] + b[j] for i in range(3) for j in range(4)}
        r = anova.decompose(values, shape)
        self.assertAlmostEqual(r["terms"][(0,)], pvariance(a), places=12)
        self.assertAlmostEqual(r["terms"][(1,)], pvariance(b), places=12)
        self.assertAlmostEqual(r["terms"][(0, 1)], 0., places=12)

    def test_pure_interaction_is_attributed_to_the_pair(self):
        values = {(i, j): (1. if i == j else -1.) for i in range(2) for j in range(2)}  # XOR-like
        r = anova.decompose(values, (2, 2))
        self.assertAlmostEqual(r["terms"][(0,)], 0., places=12)
        self.assertAlmostEqual(r["terms"][(1,)], 0., places=12)
        self.assertAlmostEqual(r["terms"][(0, 1)], 1., places=12)

    def test_missing_or_non_finite_value_is_rejected_not_imputed(self):
        values = {(i,): float(i) for i in range(3)}
        del values[(1,)]
        with self.assertRaises(ValueError):
            anova.decompose(values, (3,))
        for bad in (None, math.nan, math.inf):
            with self.assertRaises(ValueError):
                anova.decompose({(0,): 1., (1,): bad}, (2,))

    def test_main_effect_split_is_exact(self):
        levels = [1., 4., 2., 9., 10.]
        mean = fmean(levels)
        split = anova.split_main_effect(levels, mean, ["a", "a", "b", "b", "b"])
        self.assertAlmostEqual(split["between"] + math.fsum(split["within"].values()), split["total"], places=12)
        self.assertAlmostEqual(split["total"], pvariance(levels), places=12)

    def test_export_shares_sum_to_one_and_agree_with_independent_recomputation(self):
        rows = read_json("exports/v2/variance_decomposition.json")["rows"]
        meta = read_json("exports/v2/metadata.json")["rows"][0]["ensemble"]
        self.assertEqual(len(rows), 12 * 3 * 6)
        self.assertEqual(meta["grid_points_per_case"], 96 * 14)
        decomposed = 0
        for r in rows:
            self.assertIn(r["scope"], ("pooled", "sticky", "contestable"))
            self.assertEqual(r["n_missing"], 0)
            self.assertIn("not a probability", r["label"])
            if r["status"] == "decomposed":
                decomposed += 1
                total = math.fsum(t["share"] for t in r["terms"]) + r["higher_order"]["share"]
                self.assertAlmostEqual(total, 1., delta=3e-5, msg=(r["scenario_id"], r["outcome"], r["scope"]))
                self.assertAlmostEqual(math.fsum(t["variance"] for t in r["terms"]) + r["higher_order"]["variance"],
                                       r["total_variance"], delta=1e-4 * r["total_variance"])
            else:
                self.assertEqual(r["status"], "zero_variance")
                self.assertEqual(r["total_variance"], 0.)
        self.assertGreater(decomposed, 100)
        # Pooled grid size and sub-grid sizes.
        sizes = {r["scope"]: r["n_points"] for r in rows}
        self.assertEqual(sizes, {"pooled": 96 * 14 // 1, "sticky": 5 * 4 * 3 * 14, "contestable": 3 * 4 * 3 * 14})
        # Independent recomputation from the exported distinct paths (4-significant-digit values, so 1e-3 relative).
        paths = {r["setting_id"]: r for r in read_json("exports/v2/ensemble_paths.json")["rows"]}
        settings = [r for r in read_json("exports/v2/ensemble_settings.json")["rows"]
                    if (r["scenario_id"], r["basis"], r["tier_id"]) == ("balanced", "Owned", "mainstream")]
        self.assertEqual(len(settings), 96)
        fees = []
        for s in settings:
            p = paths[s["setting_id"]]
            for windows, fee in zip(p["window_ids"], p["sustainable_fee_eur"]):
                fees.extend([fee[-1]] * len(windows))
        self.assertEqual(len(fees), 96 * 14)
        row = next(r for r in rows if (r["scenario_id"], r["basis"], r["tier_id"], r["scope"], r["outcome"]) ==
                   ("balanced", "Owned", "mainstream", "pooled", "sustainable_fee_2036_12"))
        self.assertAlmostEqual(row["mean"], fmean(fees), delta=1e-3 * fmean(fees))
        self.assertAlmostEqual(row["total_variance"], pvariance(fees), delta=2e-3 * pvariance(fees))
        # Indicator mean = fraction of grid points whose first-reached month exists (exact, from ensemble_thresholds).
        thresholds = {r["setting_id"]: r for r in read_json("exports/v2/ensemble_thresholds.json")["rows"]}
        for measure, fee in (("cost_feasible", "5"), ("commercial_feasible", "5"), ("commercial_feasible", "10")):
            reached = sum(h[2] for s in settings for h in thresholds[s["setting_id"]]["thresholds"][measure][fee]
                          if h[0] is not None)
            r = next(r for r in rows if (r["scenario_id"], r["basis"], r["tier_id"], r["scope"], r["outcome"]) ==
                     ("balanced", "Owned", "mainstream", "pooled", f"reached_by_2036_12.{measure}.{fee}"))
            self.assertAlmostEqual(r["mean"], reached / (96 * 14), places=6)

    def test_unrounded_run_settings_decomposition_at_1e9(self):
        config = m3.settings()
        panel = __import__("build_m3_energy").build()
        windows = m3.enumerate_windows(panel)
        spec = config["ensemble"]
        tier = config["tiers"]["mainstream"]
        settings = [{**{k: v for k, v in p.items() if k != "id"}, **{k: v for k, v in r.items() if k != "id"},
                     "overhead": tier["overhead"] * o}
                    for p in spec["pricing"] for r in spec["resale"] for o in spec["overhead_multiplier"]]
        shape = (len(spec["pricing"]), len(spec["resale"]), len(spec["overhead_multiplier"]), len(windows))
        values = {}
        for wi, window in enumerate(windows):
            results = m3.run_settings(config, "balanced", "Rental", "mainstream", settings, annual_inputs=window)
            for si, months in enumerate(results):
                pi, rest = divmod(si, shape[1] * shape[2])
                ri, oi = divmod(rest, shape[2])
                values[(pi, ri, oi, wi)] = months[-1]["sustainable_fee_eur"]
        result = anova.decompose(values, shape)
        brute = pvariance(list(values.values()))
        self.assertAlmostEqual(math.fsum(result["terms"].values()), brute, delta=1e-9 * brute)
        row = next(r for r in read_json("exports/v2/variance_decomposition.json")["rows"]
                   if (r["scenario_id"], r["basis"], r["tier_id"], r["scope"], r["outcome"]) ==
                   ("balanced", "Rental", "mainstream", "pooled", "sustainable_fee_2036_12"))
        self.assertAlmostEqual(row["total_variance"], brute, delta=1e-5 * brute)  # exported at 6 significant digits
        main = {t["terms"][0]: t["variance"] for t in row["terms"] if t["order"] == 1}
        for axis, name in enumerate(("pricing", "resale", "overhead", "window")):
            self.assertAlmostEqual(main[name], result["terms"][(axis,)], delta=1e-5 * brute + 1e-12)

    def test_pooled_rows_carry_the_regime_weighting_caveat(self):
        for r in read_json("exports/v2/variance_decomposition.json")["rows"]:
            self.assertEqual("5:3 by declared variant count" in r["label"], r["scope"] == "pooled")

    def test_sobol_registry_label_is_distinct(self):
        ev = read_json("config/m3_evidence.json")["parameters"]
        swept = {p["id"] for p in ev if p["sampling"] == "swept_sobol"}
        self.assertEqual(swept, {"m3_1.sweep." + d["id"] for d in frontier.DIMENSIONS})

    def test_never_is_a_separate_category_in_timing_tables(self):
        rows = read_json("exports/v2/variance_decomposition.json")["rows"]
        row = next(r for r in rows if (r["scenario_id"], r["basis"], r["tier_id"], r["scope"], r["outcome"]) ==
                   ("scarcity", "Rental", "mainstream", "pooled", "reached_by_2036_12.cost_feasible.10"))
        table = {t["factor"]: t["levels"] for t in row["first_reached_by_level"]}
        self.assertEqual(sum(l["n_points"] for l in table["overhead"]), 96 * 14)
        self.assertTrue(any(l["n_never"] > 0 for l in table["overhead"]))
        for levels in table.values():
            for l in levels:
                self.assertEqual(l["first_min"] is None, l["n_never"] == l["n_points"])


class SobolSequence(unittest.TestCase):
    def test_known_leading_points(self):
        self.assertEqual(sobol(8, 2), [(0., 0.), (.5, .5), (.75, .25), (.25, .75), (.375, .375), (.875, .875),
                                       (.625, .125), (.125, .625)])

    def test_deterministic_and_prefix_nested_without_randomness(self):
        a, b = sobol(1024, 6), sobol(1024, 6)
        self.assertEqual(a, b)
        self.assertEqual(sobol(64, 6), a[:64])
        source = (ROOT / "src/token_floor/sobol.py").read_text(encoding="utf-8")
        self.assertNotIn("import random", source)
        self.assertNotIn("seed(", source)

    def test_every_one_dimensional_projection_is_stratified(self):
        points = sobol(1024, 6)
        for d in range(6):
            self.assertEqual(sorted(int(p[d] * 1024) for p in points), list(range(1024)))
        for a, b in ((0, 1), (2, 3), (4, 5)):  # first 16 points fill the 4 x 4 elementary boxes once
            self.assertEqual(len({(int(p[a] * 4), int(p[b] * 4)) for p in points[:16]}), 16)

    def test_bounds_and_arguments(self):
        for bad in ((0, 2), (4, 0), (4, 13), (1.5, 2)):
            with self.assertRaises(ValueError):
                sobol(*bad)
        self.assertTrue(all(0 <= x < 1 for p in sobol(256, 12) for x in p))


class FrontierSweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = m3.settings()
        cls.rows = read_json("exports/v2/frontier_sweep.json")["rows"]

    def _first(self, scenario, basis, values, measure, fee):
        """Independent evaluation through m3.run_path (overrides), not the sweep's run_settings call."""
        tier = self.config["tiers"][frontier.TIER]
        overrides = {"pricing_regime": "contestable_low_tier", "contestable_markup": values["contestable_markup"],
                     "resale_discount": values["resale_discount"], "overhead": values["overhead_eur"],
                     "human_sessions": tier["human_sessions"] * values["workload_scale"],
                     "agent_jobs": tier["agent_jobs"] * values["workload_scale"]}
        if basis == "Owned":
            energy = m3.scenario_cfg(self.config, scenario, basis)["energy_usd_kwh"]
            overrides.update(capital_rate=values["capital_rate_real"], energy_usd_kwh=energy * values["energy_multiplier"])
        months = m3.run_path(self.config, scenario, basis, frontier.TIER, overrides=overrides)
        flags = [m[measure][str(fee)] for m in months]
        return next((i for i, f in enumerate(flags) if f is True), None)

    def test_shape_counts_and_labels(self):
        self.assertEqual(len(self.rows), 3 * 2 * 2 * 2 * 3)
        for r in self.rows:
            self.assertEqual(r["n_points"], 1024)
            self.assertEqual(r["share_of_swept_space"], r["n_feasible"] / 1024)
            self.assertEqual(r["label"], "share of the swept space, uniform design measure; not a probability")
            self.assertEqual(r["n_points_with_unknown_months"], 0)
            if r["n_feasible"] == 0:
                self.assertIsNone(r["feasible_minimal_box"])
            else:
                for lo, hi in r["feasible_minimal_box"].values():
                    self.assertLessEqual(lo, hi)
            for table in r["pair_frontiers"]:
                self.assertEqual(sum(b["n_points"] for b in table["bins"]), 1024)
                self.assertEqual(sum(b["n_feasible"] for b in table["bins"]), r["n_feasible"])
        # Later deadlines can only add feasible points (first-reached is a witnessed crossing, never lost).
        by = {}
        for r in self.rows:
            by.setdefault((r["scenario_id"], r["basis"], r["measure"], r["threshold_eur"]), {})[r["deadline"]] = r["n_feasible"]
        for counts in by.values():
            self.assertLessEqual(counts["2030-12"], counts["2033-12"])
            self.assertLessEqual(counts["2033-12"], counts["2036-12"])

    def test_boundary_points_straddle_feasibility(self):
        checked = 0
        for r in self.rows:
            scenario, basis = r["scenario_id"], r["basis"]
            inert = {dim["id"]: .5 * (dim["low"] + dim["high"]) for dim in frontier.DIMENSIONS
                     if dim["id"] in r["inert_dimensions"]}
            for point in r["boundary_points"]:
                self.assertLess(point["normalized_gap"], 1e-3)
                for side, expected in (("feasible_side", True), ("infeasible_side", False)):
                    values = {**inert, **point[side]}
                    first = self._first(scenario, basis, values, r["measure"], int(r["threshold_eur"]))
                    self.assertEqual(frontier.feasible_by(first, r["deadline"]), expected,
                                     (scenario, basis, r["measure"], r["threshold_eur"], r["deadline"], side))
                checked += 1
        self.assertGreater(checked, 150)

    def test_sweep_reproduces_exported_shares_for_one_case(self):
        rows = frontier.sweep_rows(self.config, "balanced", "Rental")
        exported = [r for r in self.rows if (r["scenario_id"], r["basis"]) == ("balanced", "Rental")]
        self.assertEqual(json.loads(json.dumps(rows)), exported)

    def test_declared_inert_dimensions_are_inert(self):
        for base in sobol(9, 6)[1:]:  # eight Sobol points, not one hand-picked point
            base = list(base)
            for basis in ("Owned", "Rental"):
                ref = frontier.evaluate_many(self.config, "balanced", basis, [base])[0]
                moved = list(base)
                moved[2] = (base[2] + .5) % 1  # markup: inert for cost_feasible only
                other = frontier.evaluate_many(self.config, "balanced", basis, [moved])[0]
                for fee in frontier.THRESHOLDS:
                    self.assertEqual(ref[("cost_feasible", fee)], other[("cost_feasible", fee)])
                moved = list(base)
                moved[1] = (base[1] + .5) % 1  # resale discount: inert for the entrant's commercial feasibility
                other = frontier.evaluate_many(self.config, "balanced", basis, [moved])[0]
                for fee in frontier.THRESHOLDS:
                    self.assertEqual(ref[("commercial_feasible", fee)], other[("commercial_feasible", fee)])
            moved = list(base)
            moved[3], moved[4] = (base[3] + .5) % 1, (base[4] + .5) % 1
            rental = frontier.evaluate_many(self.config, "scarcity", "Rental", [base, moved])
            self.assertEqual(rental[0], rental[1])  # capital rate and energy do not move Rental
        # On Owned both dimensions do move the first-reached month (balanced, EUR 5 cost-feasible: 12 / 28 / 22).
        owned = frontier.evaluate_many(self.config, "balanced", "Owned",
                                       [[.5, 0., .5, 0., .5, .7], [.5, 0., .5, 1., .5, .7], [.5, 0., .5, .5, 1., .7]])
        self.assertEqual([o[("cost_feasible", 5)][0] for o in owned], [12, 28, 22])

    def test_exported_swept_shares_recomputed_through_run_path(self):
        """Independent of frontier.evaluate_many: count feasible Sobol points with m3.run_path."""
        points = sobol(frontier.N_POINTS, 6)
        firsts = {(m, f): [self._first("balanced", "Rental", frontier.real_values(u), m, f) for u in points]
                  for m, f in (("cost_feasible", 5), ("commercial_feasible", 10))}
        for (measure, fee), values in firsts.items():
            for r in self.rows:
                if (r["scenario_id"], r["basis"], r["measure"], int(r["threshold_eur"])) == ("balanced", "Rental", measure, fee):
                    expected = sum(frontier.feasible_by(v, r["deadline"]) for v in values)
                    self.assertEqual(r["n_feasible"], expected, (measure, fee, r["deadline"]))

    def test_ranges_are_the_declared_ones(self):
        got = {d["id"]: (d["low"], d["high"]) for d in frontier.DIMENSIONS}
        self.assertEqual(got["overhead_eur"], (.5, 4.))
        self.assertEqual(got["resale_discount"], (0., .5))
        self.assertEqual(got["contestable_markup"], (.1, 1.))
        self.assertEqual(got["capital_rate_real"], (.03, .14))
        self.assertEqual(got["energy_multiplier"], (.5, 1.5))
        self.assertEqual(got["workload_scale"], (.5, 2.))
        corner = frontier.real_values((0., 1., 0., 1., 0., 1.))
        self.assertEqual((corner["overhead_eur"], corner["resale_discount"], corner["workload_scale"]), (.5, .5, 2.))


class WholeNodeSpare(unittest.TestCase):
    def test_arithmetic_and_edges(self):
        spare = m3.whole_node_spare
        # planned_load 1, capacity 10 per subscriber, 10 nodes (node_share 0.1): node = 1.
        self.assertAlmostEqual(spare(1., 10., .1, .2), .8)
        self.assertAlmostEqual(spare(1., 10., .1, 1.5), .5)
        self.assertEqual(spare(1., 10., .1, 3.), 0.)  # exactly three whole nodes: nothing spare
        self.assertEqual(spare(1., 10., .1, 3. * (1 + 1e-14)), 0.)  # float noise must not provision a fourth node
        self.assertAlmostEqual(spare(1., 10., .1, 3.2), .8)
        self.assertEqual(spare(1., 10., .1, 10.), 0.)
        self.assertEqual(spare(1., 10., .1, 11.), 0.)  # no credit beyond the planned-load capacity
        self.assertEqual(spare(.75, 10., 0., 1.), 0.)  # no node: nothing to sell
        self.assertEqual(spare(.75, 10., .1, 0.), 0.)  # no demand, no nodes provisioned
        # Fractional online node: the last node may be partial; spare is capped by the fleet.
        self.assertAlmostEqual(spare(1., 2.5, .4, 2.4), .1)  # node = 1, ceil(2.4) = 3 > 2.5 capacity -> min(3, 2.5)
        self.assertAlmostEqual(spare(1., 2.5, .4, 2.5), 0.)

    def test_never_exceeds_the_old_bound_and_is_nonnegative(self):
        worst = 0.
        for planned, capacity, share, baskets in product((.5, .75, 1.), (3., 17.3, 400.), (1 / 40, .1, .5, 1.),
                                                         (.01, .5, 3.7, 12., 90., 500.)):
            new = m3.whole_node_spare(planned, capacity, share, baskets)
            old = min(max(0., planned * capacity - baskets), planned * capacity * share)
            self.assertGreaterEqual(new, 0.)
            self.assertLessEqual(new, old + 1e-12, (planned, capacity, share, baskets))
            self.assertLess(new, planned * capacity * share + 1e-12)
            worst = max(worst, old - new)
        self.assertGreater(worst, 0.)  # the exact formula is strictly tighter somewhere

    def test_engine_rows_use_the_exact_formula_and_stay_below_the_old_bound(self):
        config = m3.settings()
        for scenario, basis in (("balanced", "Owned"), ("abundance", "Rental"), ("scarcity", "Rental")):
            default = m3.run_path(config, scenario, basis, "mainstream")
            rows = m3.run_path(config, scenario, basis, "mainstream", overrides={"resale_discount": .5})
            for base, row in zip(default, rows):
                ceiling = .75 * row["capacity_baskets"]
                b, node = row["requested_baskets"], ceiling * row["node_share"]
                exact = (max(0., min(math.ceil(b / node - 1e-9) * node, ceiling) - b)
                         if node > 0 and not row["capacity_short"] else 0.)
                old = min(max(0., ceiling - b), node)
                self.assertLessEqual(exact, old + 1e-12)
                avoidable = max(0., row["unit_cost_eur"] - row["marginal_usd_per_basket"] * .9)
                self.assertAlmostEqual(row["resale_shortfall_eur"], min(.5 * row["unit_cost_eur"], avoidable) * exact)
                self.assertEqual(base["resale_shortfall_eur"], 0)


class SpareSawtooth(unittest.TestCase):
    def test_spare_is_a_sawtooth_in_subscribers_so_date_shifts_are_conditional_on_100k(self):
        # DECISIONS #46: Balanced Rental mainstream d = 0.5, December 2036 shortfall and first cost-feasible EUR 5.
        config = m3.settings()
        got = {}
        for subscribers in (30000, 100000, 300000):
            rows = m3.run_path(config, "balanced", "Rental", "mainstream",
                               overrides={"resale_discount": .5, "subscribers": subscribers})
            first = next(t for t in m3.threshold_summary(rows)
                         if t["measure"] == "cost_feasible" and t["threshold_eur"] == 5)["first_reached"]
            got[subscribers] = (rows[-1]["resale_shortfall_eur"], first)
        self.assertAlmostEqual(got[30000][0], .014122, places=5)
        self.assertAlmostEqual(got[100000][0], .165515, places=5)
        self.assertAlmostEqual(got[300000][0], .014122, places=5)
        self.assertEqual([got[k][1] for k in (30000, 100000, 300000)], ["2036-11", "2035-07", "2034-12"])


class Manifest(unittest.TestCase):
    def test_every_listed_path_exists(self):
        rows = engine_manifest.rows()
        for m in rows:
            for key in ("source_files", "data_files", "tests"):
                for path in m[key]:
                    self.assertTrue((ROOT / path).is_file(), (m["id"], key, path))
            self.assertTrue((ROOT / m["specified_in"].split(" ")[0].rstrip(";")).is_file(), m["id"])

    def test_statuses_reasons_and_planned_entries(self):
        rows = {m["id"]: m for m in engine_manifest.rows()}
        self.assertEqual(rows["dbn"]["status"], "REJECTED")
        self.assertEqual(rows["markov_switching"]["status"], "REJECTED")
        for key in ("dbn", "markov_switching"):
            self.assertIn("probabilities", rows[key]["rejection_reason"])
        for key in ("m5_abm",):
            m = rows[key]
            self.assertEqual(m["status"], "PLANNED")
            self.assertEqual((m["source_files"], m["data_files"], m["commits"]), ([], [], []))
            self.assertIsNone(m["equations"])  # DECISIONS #44 gives no equations
            self.assertIsNone(m["rejection_reason"])
        # M4a moved from PLANNED (DECISIONS #49-#53): honest statuses are asserted in tests/test_m4a.py.
        self.assertEqual(rows["m4a_system_dynamics"]["status"], "PARTIAL")
        self.assertEqual(rows["threshold_regimes"]["status"], "IMPLEMENTED")
        for key in ("m2_engine", "m2_2_simulator", "m2_3_validation", "m3_ensemble", "m3_1_decomposition", "m3_1_sobol"):
            self.assertEqual(rows[key]["status"], "IMPLEMENTED")
            self.assertTrue(rows[key]["equations"] and rows[key]["inputs"] and rows[key]["outputs"])
        self.assertEqual(len(rows), 11)

    def test_commits_exist_in_git(self):
        try:
            subprocess.run(["git", "--version"], cwd=ROOT, check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git unavailable")
        for m in engine_manifest.rows():
            for commit in m["commits"]:
                done = subprocess.run(["git", "cat-file", "-e", commit + "^{commit}"], cwd=ROOT, capture_output=True)
                self.assertEqual(done.returncode, 0, (m["id"], commit))

    def test_export_matches_module_and_data_files_are_in_the_release(self):
        export = read_json("exports/v2/engine_manifest.json")
        self.assertEqual(export["rows"], json.loads(json.dumps(engine_manifest.rows())))
        names = set(read_json("exports/v2/metadata.json")["rows"][0]["datasets"])
        self.assertTrue({"variance_decomposition", "frontier_sweep", "engine_manifest"} <= names)
        for m in export["rows"]:
            for path in m["data_files"]:
                if path.startswith("exports/v2/"):
                    self.assertIn(Path(path).stem, names)


if __name__ == "__main__":
    unittest.main()
