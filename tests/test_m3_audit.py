"""Independent checks of the static quantitative contract and benchmark arithmetic."""
import csv
import json
import math
import sys
import unittest
from pathlib import Path

from jsonschema.validators import validator_for

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))


def read_json(path):
    with (ROOT / path).open(encoding="utf-8") as file:
        return json.load(file)


def reference_account(basis, gain, power_usd_kwh, cfg):
    """Independent no-event formula, using the frozen observation directly."""
    with (ROOT / "data/processed/m1_1/reference_costs.csv").open(encoding="utf-8") as stream:
        benchmark = next(r for r in csv.DictReader(stream) if r["id"] == "95297")
    rate = float(benchmark["output_tps_gpu"]) * gain * cfg["serving_efficiency"] * 3600 / 1e6
    uptime = cfg["power_share"] * cfg["hardware_availability"]
    cost = cfg["variable_usd_m"]
    if basis == "Rental":
        fixed = float(benchmark["usd_gpu_h"])
    else:
        life, interest = cfg["life_years"], cfg["capital_rate"]
        annuity = 1 / life if interest == 0 else interest / (1 - (1 + interest) ** -life)
        purchase = cfg["gpu_purchase_usd"] + cfg["host_cost_gpu"]
        capital = purchase * (1 - cfg["residual_fraction"] / (1 + interest) ** life)
        fixed = capital * annuity / 8760 + cfg["facility_usd_gpu_hour"]
        energy = cfg["pue"] * power_usd_kwh
        fixed += cfg["idle_kw"] * energy
        cost += (cfg["active_kw"] - cfg["idle_kw"]) * energy / rate
    cost += fixed / (uptime * cfg["planned_load"] * rate)
    gpus = cfg["gpus_per_node"]
    nodes = math.floor(cfg["installed_gpus"] * cfg["inference_share"] / gpus) + cfg["pipeline_nodes"]
    return cost, nodes * gpus * rate * uptime * 720


class FrozenElectricity(unittest.TestCase):
    def test_support_uses_only_complete_contiguous_oregon_industrial_years(self):
        observations = read_json("data/raw/m3/eia_oregon_industrial.json")["response"]["data"]
        ordered = sorted(observations, key=lambda row: row["period"])
        self.assertEqual([int(row["period"]) for row in ordered], list(range(2001, 2026)))
        for row in ordered:
            self.assertEqual((row["stateid"], row["sectorid"]), ("OR", "IND"))
            self.assertEqual(row["price-units"], "cents per kilowatt-hour")
            self.assertGreater(float(row["price"]), 0)
        self.assertAlmostEqual(float(ordered[0]["price"]) / 100, 0.0421)
        self.assertAlmostEqual(float(ordered[-1]["price"]) / 100, 0.082)


class ExportContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = ROOT / "exports/v1"
        cls.datasets = {p.stem: read_json(p) for p in cls.folder.glob("*.json")}

    def test_all_exports_validate_against_declared_schemas(self):
        names = {"overview", "historical_prices", "scenarios", "trajectories", "distributions",
                 "sensitivity", "thresholds", "cost_breakdown", "geographic_nodes", "causal_edges",
                 "events", "evidence", "metadata"}
        self.assertLessEqual(names, self.datasets.keys())
        for name, dataset in self.datasets.items():
            with self.subTest(dataset=name):
                schema = read_json(f"contracts/schemas/{name}.schema.json")
                validator = validator_for(schema)
                validator.check_schema(schema)
                validator(schema).validate(dataset)
                self.assertEqual(dataset["dataset"], name)
                self.assertTrue(dataset["provenance"])
                self.assertTrue(dataset["limitations"])

    def test_identifiers_resolve_within_release(self):
        scenarios = {r["scenario_id"] for r in self.datasets["scenarios"]["rows"]}
        self.assertEqual(scenarios, {"abundance", "balanced", "scarcity"})
        for name, dataset in self.datasets.items():
            for row in dataset["rows"]:
                if "scenario_id" in row and row["scenario_id"] is not None:
                    self.assertIn(row["scenario_id"], scenarios, name)
        nodes = [r["id"] for r in self.datasets["geographic_nodes"]["rows"]]
        self.assertEqual(len(nodes), len(set(nodes)))
        for edge in self.datasets["causal_edges"]["rows"]:
            self.assertIn(edge["origin"], nodes)
            self.assertIn(edge["destination"], nodes)

    def test_draw_level_outputs_reproduce_annual_percentiles(self):
        from collections import defaultdict
        from statistics import fmean

        draws = defaultdict(list)
        for row in self.datasets["paths"]["rows"]:
            key = (row["scenario_id"], row["basis"], row["tier_id"])
            self.assertEqual([x["year"] for x in row["annual"]], list(range(2026, 2037)))
            self.assertGreaterEqual(row["draws"], 1)
            for year in row["annual"]:
                draws[key + (year["year"],)].extend([year] * row["draws"])
        for summary in self.datasets["trajectories"]["rows"]:
            key = tuple(summary[k] for k in ("scenario_id", "basis", "tier_id", "year"))
            self.assertIn(key, draws)
            for metric, stats in summary["metrics"].items():
                values = sorted(x[metric] for x in draws[key] if x[metric] is not None)
                with self.subTest(key=key, metric=metric):
                    self.assertEqual(stats["n"], len(values))
                    if not values:
                        self.assertIsNone(stats["mean"])
                        continue
                    self.assertAlmostEqual(stats["mean"], fmean(values))
                    for p in (5, 50, 95):
                        i, part = divmod((len(values) - 1) * p, 100)
                        q = values[i] + part / 100 * (values[min(i + 1, len(values) - 1)] - values[i])
                        self.assertAlmostEqual(stats[f"p{p:02}"], q)

    def test_schema_rejects_malformed_export(self):
        dataset = self.datasets["trajectories"]
        schema = read_json("contracts/schemas/trajectories.schema.json")
        validator = validator_for(schema)(schema)
        self.assertFalse(validator.is_valid({**dataset, "rows": [None]}))
        self.assertFalse(validator.is_valid({**dataset, "rows": [{}]}))
        row = dict(dataset["rows"][0], year="twenty twenty six")
        self.assertFalse(validator.is_valid({**dataset, "rows": [row]}))

class NumericalEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from token_floor import m3
        from build_m3_energy import build
        cls.m3 = m3
        cls.config = m3.settings()
        cls.panel = build()

    def test_window_set_and_dependence_are_entire_observed_vectors(self):
        raw = read_json("data/raw/m3/eia_oregon_industrial.json")["response"]["data"]
        months = {int(row["period"]): float(row["price"]) / 100 for row in raw}
        self.assertEqual(self.panel["evidence_class"], "OBSERVED")
        self.assertEqual(self.panel["window_selection_class"], "ASSUMED")
        # 2015 start excluded: the 2025 CPI-U annual average is missing in the frozen source.
        self.assertEqual([x["start_year"] for x in self.panel["windows"]], list(range(2001, 2015)))
        for window in self.panel["windows"]:
            year = window["start_year"]
            self.assertEqual(len(window["usd_per_kwh"]), 11)
            for i, value in enumerate(window["usd_per_kwh"]):
                self.assertAlmostEqual(value, months[year + i])

    def test_reproducibility_and_prefix_nesting(self):
        def sample(n, seed):
            return list(self.m3.simulate(self.config, "balanced", "Owned", "mainstream",
                                         count=n, seed=seed, panel=self.panel))
        self.assertEqual(sample(3, 92), sample(5, 92)[:3])
        self.assertNotEqual(sample(3, 91), sample(3, 92))

    def test_zero_variance_rental_control_and_deterministic_limit(self):
        def extract(paths):
            return [[(r["unit_cost_eur"], r["commercial_fee_eur"]) for r in rows] for _, rows in paths]
        for basis in ("Owned", "Rental"):
            baseline = self.m3.run_path(self.config, "balanced", basis, "mainstream")
            no_panel = self.m3.simulate(self.config, "balanced", basis, "mainstream", count=3, seed=42)
            self.assertEqual(extract(list(no_panel)), extract([(0, baseline)]) * 3)
        paths = extract(self.m3.simulate(self.config, "balanced", "Rental", "mainstream",
                                         count=3, seed=92, panel=self.panel))
        self.assertEqual(paths[0], paths[1])
        self.assertEqual(paths[1], paths[2])

    def test_input_validation(self):
        def sample(**kwargs):
            return list(self.m3.simulate(self.config, "balanced", "Owned", "mainstream", **kwargs))
        for count in (0, -1, 1.5, True):
            with self.subTest(count=count), self.assertRaises((ValueError, TypeError)):
                sample(count=count, seed=1)
        from copy import deepcopy
        for bad in (None, float("nan"), -1, 0, float("inf")):
            invalid = deepcopy(self.panel)
            invalid["windows"][0]["usd_per_kwh"][5] = bad
            with self.subTest(bad=bad), self.assertRaises((ValueError, TypeError)):
                sample(count=1, seed=1, panel=invalid)
        for override in ({"imaginary_parameter": 0.1}, {"margin": 1.0}, {"pass_through": -1}):
            with self.subTest(override=override), self.assertRaises((ValueError, KeyError)):
                self.m3.run_path(self.config, "balanced", "Owned", "mainstream", overrides=override)

    def test_registered_source_cannot_be_impersonated(self):
        from copy import deepcopy
        fabricated = deepcopy(self.panel)
        fabricated["windows"] = [{"start_year": 2050, "usd_per_kwh": [9.0] * 11}]
        with self.assertRaises(ValueError):
            self.m3.draw_windows(fabricated, 1, 123)

    def test_economic_identity_and_commercial_prices_using_raw_evidence(self):
        base = read_json("config/m2.json")
        raw = read_json("data/raw/m3/eia_oregon_industrial.json")["response"]["data"]
        electricity = {int(r["period"]): float(r["price"]) / 100 for r in raw}
        for basis in ("Owned", "Rental"):
            for tier_id, tier in self.config["tiers"].items():
                units = tier["agent_jobs"] * .2 + tier["human_sessions"] * .01
                ref = .9 * reference_account(basis, 1, .12, base)[0]
                window = self.panel["windows"][-1]
                for scenario_id in ("balanced", "abundance", "scarcity"):
                    scenario = self.config["scenarios"][scenario_id]
                    rows = self.m3.run_path(self.config, scenario_id, basis, tier_id, annual_inputs=window)
                    for i in (0, 131):
                        gain = (1 + scenario["annual_speed_gain"]) ** (i / 12)
                        start, cpi = window["start_year"], window["cpi_u"]
                        energy = base["energy_usd_kwh"] * (electricity[start + i // 12] / cpi[i // 12]) / (
                            electricity[start] / cpi[0])
                        account, cap = reference_account(basis, gain, energy, base)
                        cost = .9 * account
                        # In December 2036 the export restriction has 20% persistent loss:
                        # floor(12*.8) + floor(4*.8) = 12 surviving nodes out of 16.
                        # Abundance's completed four-node acceleration increases 16 nodes to 20.
                        if i and scenario_id == "scarcity":
                            cap *= 12 / 16
                        if i and scenario_id == "abundance":
                            cap *= 20 / 16
                        cap /= tier["subscribers"]
                        expected_fee = (tier["overhead"] + units * cost) / (1 - tier["margin"])
                        sticker = tier["anchor"] + scenario["pass_through"] * units * (cost - ref)
                        if cap < units:
                            sticker += scenario["scarcity_surcharge"]
                        with self.subTest(basis=basis, tier=tier_id, scenario=scenario_id, month=i):
                            self.assertAlmostEqual(rows[i]["unit_cost_eur"], cost)
                            self.assertAlmostEqual(sum(rows[i]["costs_eur_per_basket"].values()), cost)
                            self.assertAlmostEqual(rows[i]["capacity_baskets"], cap)
                            self.assertAlmostEqual(rows[i]["sustainable_fee_eur"], expected_fee)
                            self.assertAlmostEqual(rows[i]["commercial_fee_eur"], sticker)
                            for key, actual in rows[i]["cost_feasible"].items():
                                self.assertEqual(actual, units <= cap and expected_fee <= int(key))

    def test_shocks_propagate_only_to_eligible_accounts(self):
        for basis in ("Rental", "Owned"):
            args = (self.config, "balanced", basis, "mainstream")
            base = self.m3.run_path(*args)
            def path(event):
                return self.m3.run_path(*args, extra_events=(event,))
            shock = path("electricity")
            self.assertEqual(shock[:24], base[:24])
            self.assertEqual(shock[-1]["sustainable_fee_eur"], base[-1]["sustainable_fee_eur"])
            if basis == "Rental":
                self.assertEqual(shock[30]["sustainable_fee_eur"], base[30]["sustainable_fee_eur"])
            else:
                self.assertGreater(shock[30]["sustainable_fee_eur"], base[30]["sustainable_fee_eur"])
            self.assertEqual(shock[30]["capacity_baskets"], base[30]["capacity_baskets"])
            deployment = path("deployment")
            self.assertGreater(deployment[-1]["capacity_baskets"], base[-1]["capacity_baskets"])
            self.assertEqual(deployment[-1]["unit_cost_eur"], base[-1]["unit_cost_eur"])
            demand = path("compute_demand")
            self.assertEqual(demand[-1]["sustainable_fee_eur"], base[-1]["sustainable_fee_eur"])
            self.assertEqual(demand[-1]["commercial_fee_eur"], base[-1]["commercial_fee_eur"])
            export = path("export_restrictions")
            self.assertLess(export[-1]["capacity_baskets"], base[-1]["capacity_baskets"])

    def test_nonachievement_unknown_and_lost_feasibility(self):
        flags = [False, True, False, False, True]
        dates = [f"2030-{i+1:02d}" for i in range(len(flags))]
        months = [{"month": date,
                   "cost_feasible": {"5": False, "10": flag, "20": True, "100": True},
                   "commercial_feasible": {k: None for k in ("5","10","20","100")}}
                  for date, flag in zip(dates, flags)]
        summary = {(r["measure"], r["threshold_eur"]): r for r in self.m3.threshold_summary(months)}
        never = summary["cost_feasible", 5]
        self.assertIsNone(never["first_reached"])
        self.assertEqual(never["last_infeasible"], dates[-1])
        crossed = summary["cost_feasible", 10]
        self.assertEqual(crossed["first_reached"], dates[1])
        self.assertEqual(crossed["infeasible_spells"], [[dates[2], dates[3]]])
        self.assertEqual(crossed["feasible_every_month_from"], dates[4])
        unknown = summary["commercial_feasible", 20]
        self.assertIsNone(unknown["first_reached"])
        self.assertIsNone(unknown["last_infeasible"])
        self.assertEqual(unknown["unknown_months"], dates)


class CompletionChecks(unittest.TestCase):
    """Checks added when completing M3: anchoring, reproduction of M2.2/M2.3, sampler, labels and exports."""

    @classmethod
    def setUpClass(cls):
        from token_floor import m3
        from build_m3_energy import build
        cls.m3 = m3
        cls.config = m3.settings()
        cls.panel = build()

    def test_real_replay_straddles_flat_baseline(self):
        # Deflated paths both rise and fall, so the flat-electricity engine lies inside the library support.
        finals = [self.m3._annual_levels(w)[-1] for w in self.panel["windows"]]
        self.assertLess(min(finals), 1)
        self.assertGreater(max(finals), 1)

    def test_first_year_equals_deterministic_engine_for_every_window(self):
        # Relative replay: every draw starts from the engine's ASSUMED baseline electricity price.
        base = self.m3.run_path(self.config, "balanced", "Owned", "mainstream")
        for window in self.panel["windows"]:
            rows = self.m3.run_path(self.config, "balanced", "Owned", "mainstream", annual_inputs=window)
            for month in range(12):
                self.assertAlmostEqual(rows[month]["sustainable_fee_eur"], base[month]["sustainable_fee_eur"])

    def test_reproduces_m2_3_and_m2_2_initial_required_fees(self):
        life = read_json("data/processed/m2_3/life.json")["rows"]
        owned = next(r for r in life if r["basis"] == "Owned" and r["life_years"] == 4
                     and r["capital_rate_per_year"] == 0)
        rows = self.m3.run_path(self.config, "balanced", "Owned", "mainstream")
        self.assertAlmostEqual(rows[0]["sustainable_fee_eur"], owned["initial_required_eur_per_subscriber_month"],
                               places=6)
        summary = read_json("data/processed/m2_2/summary.json")
        rental = self.m3.run_path(self.config, "scarcity", "Rental", "mainstream")[0]
        # Scarcity has no efficiency gain; its first events start later, so January 2026 is the M2.2 rental account.
        self.assertAlmostEqual(rental["sustainable_fee_eur"], (2 * rental["unit_cost_eur"] + 2) / 0.8)
        self.assertAlmostEqual(round(rental["sustainable_fee_eur"], 2), 10.39)
        self.assertIn("results", summary)

    def test_sampler_frequencies_converge_to_equal_window_weights(self):
        draws = self.m3.draw_windows(self.panel, 28000, 7)
        counts = {}
        for w in draws:
            counts[w["start_year"]] = counts.get(w["start_year"], 0) + 1
        self.assertEqual(set(counts), set(range(2001, 2015)))
        for n in counts.values():
            self.assertLess(abs(n / 28000 - 1 / 14), 0.01)
        exact = self.m3.enumerate_windows(self.panel)
        self.assertEqual([w["start_year"] for w in exact], list(range(2001, 2015)))

    def test_only_registered_observed_inputs_are_sampled(self):
        evidence = read_json("config/m3_evidence.json")["parameters"]
        sampled = {p["id"] for p in evidence if p["sampling"] != "fixed"}
        self.assertEqual(sampled, {"eia_or_industrial_price", "cpi_u_annual", "historical_window_start"})
        by_id = {p["id"]: p for p in evidence}
        self.assertEqual(by_id["eia_or_industrial_price"]["classification"], "OBSERVED")
        for p in evidence:
            self.assertIn(p["classification"], {"OBSERVED", "ESTIMATED", "ASSUMED"})
            self.assertTrue(p["unit"] and p["source"])

    def test_export_reproducible_and_conventions(self):
        import export_m3
        from m3_schemas import datasets_schemas
        evidence = read_json("config/m3_evidence.json")
        geography = read_json("config/m3_geography.json")
        a = export_m3.build(self.config, self.panel, 6, 11, 6, evidence, geography)
        b = export_m3.build(self.config, self.panel, 6, 11, 6, evidence, geography)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertLessEqual(set(a), set(datasets_schemas("3.0.0")))
        release = {p.stem: read_json(p) for p in (ROOT / "exports/v1").glob("*.json")}
        for name, dataset in release.items():
            self.assertTrue(dataset["units"], name)
        for edge in release["causal_edges"]["rows"]:
            self.assertIsNone(edge["estimated_magnitude"])  # no invented coefficients
            self.assertEqual(edge["classification"], "ASSUMED")
        for node in release["geographic_nodes"]["rows"]:
            if node["latitude"] is not None:
                self.assertTrue(node["coordinate_basis"] and node["source"] and node["observation_date"])
        for row in release["distributions"]["rows"]:
            self.assertLessEqual(sum(s["draws"] for s in row["support"]), row["count"])
        for row in release["trajectories"]["rows"]:
            self.assertEqual(row["snapshot_month"], f"{row['year']}-12")
            self.assertIsNone(row["substitutability"])
            self.assertEqual(set(row["cost_proximity_draws"]), {"10", "20", "30"})
            self.assertLessEqual(row["cost_proximity_draws"]["10"], row["cost_proximity_draws"]["30"])
        exact = export_m3.build(self.config, self.panel, None, 11, None, evidence, geography)
        self.assertEqual({len(p["annual"]) for p in exact["paths"]}, {11})
        self.assertTrue(all(p["draws"] == 1 for p in exact["paths"]))
        meta = release["metadata"]["rows"][0]
        self.assertEqual(meta["mode"], "exact")
        self.assertEqual(meta["historical_predictive_validation"], "INCONCLUSIVE")
        self.assertTrue(meta["unweighted_scenarios"])
