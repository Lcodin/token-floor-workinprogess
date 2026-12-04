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
        cls.folder = ROOT / "exports/v2"
        cls.datasets = {p.stem: read_json(p) for p in cls.folder.glob("*.json")}

    def test_all_exports_validate_against_declared_schemas(self):
        names = {"overview", "historical_prices", "scenarios", "trajectories", "analogue_support",
                 "sensitivity", "thresholds", "cost_breakdown", "geographic_nodes", "causal_edges",
                 "events", "evidence", "metadata", "break_even_overhead", "sampler_check", "ensemble_settings",
                 "ensemble_physical", "ensemble_paths", "ensemble_thresholds", "ensemble_summary"}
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

    def test_tampered_price_in_valid_window_is_rejected_by_frozen_data_check(self):
        # QR8: a plausible level passes the shape check, so only the frozen-observation comparison can reject it.
        from copy import deepcopy
        tampered = deepcopy(self.panel)
        tampered["windows"][3]["usd_per_kwh"][4] *= 1.01
        self.m3._annual_levels(tampered["windows"][3])  # shape check passes
        with self.assertRaisesRegex(ValueError, "frozen EIA"):
            self.m3.enumerate_windows(tampered)

    def test_economic_identity_and_commercial_prices_using_raw_evidence(self):
        m2 = read_json("config/m2.json")
        raw = read_json("data/raw/m3/eia_oregon_industrial.json")["response"]["data"]
        electricity = {int(r["period"]): float(r["price"]) / 100 for r in raw}
        for basis in ("Owned", "Rental"):
            for tier_id, tier in self.config["tiers"].items():
                units = tier["agent_jobs"] * .2 + tier["human_sessions"] * .01
                window = self.panel["windows"][-1]
                for scenario_id in ("balanced", "abundance", "scarcity"):
                    scenario = self.config["scenarios"][scenario_id]
                    # v2: Oregon 2025 electricity anchor and the scenario's real capital rate.
                    base = {**m2, **self.config["structural_defaults"], **scenario["structural"]}
                    anchor_kwh = base["energy_usd_kwh"]
                    ref = .9 * reference_account(basis, 1, anchor_kwh, base)[0]
                    rows = self.m3.run_path(self.config, scenario_id, basis, tier_id, annual_inputs=window)
                    for i in (0, 131):
                        gain = (1 + scenario["annual_speed_gain"]) ** (i / 12)
                        start, cpi = window["start_year"], window["cpi_u"]
                        energy = anchor_kwh * (electricity[start + i // 12] / cpi[i // 12]) / (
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
                        # Default nominal-sticky anchor: real value erodes at the ASSUMED 2% HICP.
                        sticker = tier["anchor"] / 1.02 ** (i / 12) + scenario["pass_through"] * units * (cost - ref)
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
        v1 = {"energy_usd_kwh": .12, "capital_rate": 0}
        rows = self.m3.run_path(self.config, "balanced", "Owned", "mainstream", overrides=v1)
        self.assertAlmostEqual(rows[0]["sustainable_fee_eur"], owned["initial_required_eur_per_subscriber_month"],
                               places=6)
        summary = read_json("data/processed/m2_2/summary.json")
        rental = self.m3.run_path(self.config, "scarcity", "Rental", "mainstream")[0]
        # Scarcity has no efficiency gain; its first events start later, so January 2026 is the M2.2 rental account.
        self.assertAlmostEqual(rental["sustainable_fee_eur"], (2 * rental["unit_cost_eur"] + 2) / 0.8)
        self.assertAlmostEqual(round(rental["sustainable_fee_eur"], 2), 10.39)
        # QR8: the EUR 5 crossing at 30%/yr must equal the M2.2 artefact, not a hard-coded month.
        expected = summary["results"]["Rental"]["Illustrative baseline 30%/yr"]["No events"]["cost_feasible"]["EUR 5"]
        abundance = self.m3.run_path(self.config, "abundance", "Rental", "mainstream")
        first = next(t for t in self.m3.threshold_summary(abundance)
                     if t["measure"] == "cost_feasible" and t["threshold_eur"] == 5)["first_reached"]
        self.assertEqual(first, expected["first_reached"])
        self.assertEqual(first, "2030-08")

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
        sampled = {p["id"] for p in evidence if p["sampling"] not in ("fixed", "enumerated", "swept_sobol")}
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
        release = {p.stem: read_json(p) for p in (ROOT / "exports/v2").glob("*.json")}
        for name, dataset in release.items():
            self.assertTrue(dataset["units"], name)
        for edge in release["causal_edges"]["rows"]:
            self.assertIsNone(edge["estimated_magnitude"])  # no invented coefficients
            self.assertEqual(edge["classification"], "ASSUMED")
        for node in release["geographic_nodes"]["rows"]:
            if node["latitude"] is not None:
                self.assertTrue(node["coordinate_basis"] and node["source"] and node["observation_date"])
        for row in release["analogue_support"]["rows"]:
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


class ModelV2(unittest.TestCase):
    """M3 v2 mechanisms (DECISIONS #29-#38): indexation, resale, regimes, real capital rate, ensemble, library."""

    @classmethod
    def setUpClass(cls):
        from token_floor import m3
        from build_m3_energy import build
        cls.m3 = m3
        cls.config = m3.settings()
        cls.panel = build()

    def test_nominal_sticky_erosion_arithmetic(self):
        path = self.m3.anchor_path(20, "nominal_sticky", .02)
        self.assertEqual(len(path), 132)
        for month in (0, 12, 131):
            real, nominal, index = path[month]
            self.assertEqual(nominal, 20)
            self.assertAlmostEqual(index, 1.02 ** (month / 12))
            self.assertAlmostEqual(real, 20 / 1.02 ** (month / 12))
        self.assertAlmostEqual(path[131][0], 20 / 1.02 ** (131 / 12))
        self.assertAlmostEqual(path[131][0], 16.1118, places=4)  # Dec 2036: about 19.4% real erosion
        constant = self.m3.anchor_path(20, "real_constant", .03)
        self.assertTrue(all(abs(r - 20) < 1e-12 for r, _, _ in constant))
        self.assertAlmostEqual(constant[131][1], 20 * 1.03 ** (131 / 12))
        reset = self.m3.anchor_path(20, "step_reset", .02, .15)
        # Erosion 1 - 1.02^-(m/12) first exceeds 15% at m = 99 (2034-04); the sticker then restores the real anchor.
        first = next(m for m in range(132) if reset[m][1] != 20)
        self.assertEqual(first, 99)
        self.assertGreater(1 - 1 / 1.02 ** (99 / 12), .15)
        self.assertLessEqual(1 - 1 / 1.02 ** (98 / 12), .15)
        self.assertAlmostEqual(reset[99][0], 20)
        self.assertAlmostEqual(reset[99][1], 20 * 1.02 ** (99 / 12))
        # Engine: with no pass-through the posted real price is exactly the eroded anchor; nominal stays EUR 20.
        rows = self.m3.run_path(self.config, "balanced", "Owned", "mainstream", overrides={"pass_through": 0})
        for month in (0, 60, 131):
            self.assertAlmostEqual(rows[month]["commercial_fee_eur"], 20 / 1.02 ** (month / 12))
            self.assertAlmostEqual(rows[month]["commercial_fee_nominal_eur"], 20)
        with self.assertRaises(ValueError):
            self.m3.anchor_path(20, "step_reset", .02)

    def _spare(self, row, right_sized=True):
        """Independent statement of the spare (DECISIONS #39 whole-fleet bound; #46 exact whole-node formula)."""
        ceiling, b = .75 * row["capacity_baskets"], row["requested_baskets"]
        if not right_sized:
            return max(0., ceiling - b)
        node = ceiling * row["node_share"]
        if node <= 0:
            return 0.
        return max(0., min(math.ceil(b / node - 1e-9) * node, ceiling) - b)

    def test_resale_shortfall_right_sized_and_capped_at_avoidable_cost(self):
        # F1/F4/F5 (DECISIONS #39, #42, #46): exact whole-node spare (< 0.75 x one node's capacity per subscriber); loss per resold basket
        # min(d c, c - marginal x FX); no credit when baskets exceed 0.75 x capacity.
        for scenario_id, basis in (("balanced", "Owned"), ("abundance", "Rental"), ("scarcity", "Rental")):
            args = (self.config, scenario_id, basis, "mainstream")
            default = self.m3.run_path(*args)
            for sizing in ("right_sized", "fleet_not_right_sized"):
                rows = self.m3.run_path(*args, overrides={"resale_discount": .5, "fleet_sizing": sizing})
                for base, row in zip(default, rows):
                    c = row["unit_cost_eur"]
                    avoidable = max(0., c - row["marginal_usd_per_basket"] * .9)
                    shortfall = min(.5 * c, avoidable) * self._spare(row, sizing == "right_sized")
                    self.assertAlmostEqual(row["resale_shortfall_eur"], shortfall)
                    self.assertGreaterEqual(row["resale_shortfall_eur"], 0)
                    self.assertAlmostEqual(row["sustainable_fee_eur"],
                                           (row["inference_eur"] + row["overhead_eur"] + shortfall) / .8)
                    self.assertEqual(base["resale_shortfall_eur"], 0)
                    self.assertAlmostEqual(row["subscriber_share_of_capacity"],
                                           row["requested_baskets"] / row["capacity_baskets"])
        row = self.m3.run_path(self.config, "abundance", "Rental", "mainstream")[131]
        self.assertGreater(row["node_share"], 0)
        self.assertLessEqual(row["node_share"], 1)
        # The oversized fleet is strictly costlier wherever the idle fleet exceeds one node.
        tight = self.m3.run_path(self.config, "abundance", "Rental", "mainstream", overrides={"resale_discount": .5})
        loose = self.m3.run_path(self.config, "abundance", "Rental", "mainstream",
                                 overrides={"resale_discount": .5, "fleet_sizing": "fleet_not_right_sized"})
        self.assertGreater(loose[-1]["sustainable_fee_eur"], tight[-1]["sustainable_fee_eur"])
        with self.assertRaises(ValueError):
            self.m3.run_path(self.config, "balanced", "Owned", "mainstream", overrides={"fleet_sizing": "x"})

    def test_resale_at_market_prices_the_spare_quantity_on_the_shared_demand_curve(self):
        # F2 (DECISIONS #40): d = max(0, 1 - min(c, P_inv(Q_spare) x FX)/c), P_inv(Q) = 3 (scale/Q)^(1/1.1).
        def expected(row, subscribers, right_sized):
            q = self._spare(row, right_sized) * subscribers
            if q <= 0:
                return 0.
            price = 3 * (row["demand_scale"] / q) ** (1 / 1.1) * .9
            return max(0., 1 - min(row["unit_cost_eur"], price) / row["unit_cost_eur"])

        for scenario_id in ("abundance", "balanced", "scarcity"):
            subscribers = self.m3._knobs(self.config, scenario_id, "mainstream", {})[0]["subscribers"]
            for basis in ("Owned", "Rental"):
                args = (self.config, scenario_id, basis, "mainstream")
                right = self.m3.run_path(*args, overrides={"resale": "market"})
                # Right-sized default: the one-node spare is tiny against the API market, so d = 0 every month.
                self.assertTrue(all(r["resale_discount_effective"] == 0 for r in right), (scenario_id, basis))
                loose = self.m3.run_path(*args, overrides={"resale": "market", "fleet_sizing": "fleet_not_right_sized"})
                for row in loose:
                    self.assertAlmostEqual(row["resale_discount_effective"], expected(row, subscribers, False))
        loose = self.m3.run_path(self.config, "abundance", "Rental", "mainstream",
                                 overrides={"resale": "market", "fleet_sizing": "fleet_not_right_sized"})
        d = [r["resale_discount_effective"] for r in loose]
        first = next(m for m, v in enumerate(d) if v > 0)
        self.assertEqual(first, 66)  # 2031-07; the review expected none through 2033 (recomputed, DECISIONS #40)
        self.assertAlmostEqual(d[131], .2303, places=4)
        # Compute demand moves the demand curve, so it has a consumer effect only through resale at market.
        shocked = self.m3.run_path(self.config, "abundance", "Rental", "mainstream",
                                   overrides={"resale": "market", "fleet_sizing": "fleet_not_right_sized"},
                                   extra_events=("compute_demand",))
        self.assertLess(shocked[-1]["sustainable_fee_eur"], loose[-1]["sustainable_fee_eur"])
        plain = self.m3.run_path(self.config, "abundance", "Rental", "mainstream")
        plain_shock = self.m3.run_path(self.config, "abundance", "Rental", "mainstream",
                                       extra_events=("compute_demand",))
        self.assertEqual(plain[-1]["sustainable_fee_eur"], plain_shock[-1]["sustainable_fee_eur"])

    def test_contestable_explicit_entrant_and_proportional_formulas(self):
        # F3 (DECISIONS #41): P = (b c + entrant overhead)(1+m); never counted toward cost proximity.
        args = (self.config, "balanced", "Rental", "mainstream")
        for m in (.2, .5, 1.):
            for entrant in (None, 1.):
                overrides = {"pricing_regime": "contestable_low_tier", "contestable_markup": m,
                             "entrant_overhead": entrant, "resale_discount": .5}
                rows = self.m3.run_path(*args, overrides=overrides)
                oh = 2. if entrant is None else entrant
                for row in rows:
                    price = (row["requested_baskets"] * row["unit_cost_eur"] + oh) * (1 + m)
                    self.assertAlmostEqual(row["commercial_fee_eur"], min(25, price))
                    self.assertEqual(row["entrant_overhead_eur"], oh)
                    self.assertTrue(all(v is None for v in row["cost_proximity"].values()))
        war = self.m3.run_path(*args, overrides={"pricing_regime": "contestable_low_tier"},
                               extra_events=("price_war",))
        row = war[30]
        self.assertAlmostEqual(row["commercial_fee_eur"],
                               (row["requested_baskets"] * row["unit_cost_eur"] + 2) * 1.2 * .75)
        ref = self.m3.reference_cost(self.config, "balanced", "Rental", .9)
        rows = self.m3.run_path(*args, overrides={"pricing_regime": "proportional"})
        for month in (0, 131):
            expected = 20 / 1.02 ** (month / 12) * rows[month]["unit_cost_eur"] / ref
            self.assertAlmostEqual(rows[month]["commercial_fee_eur"], expected)

    def test_pinned_headline_values(self):
        # F13: values recomputed independently (deterministic default path at the scenario electricity anchor).
        for scenario_id, value in (("abundance", 2.76150), ("balanced", 3.00218), ("scarcity", 4.29668)):
            rows = self.m3.run_path(self.config, scenario_id, "Owned", "mainstream")
            self.assertAlmostEqual(rows[131]["sustainable_fee_eur"], value, places=5)
        months = [f"{2026 + m // 12}-{m % 12 + 1:02d}" for m in range(132)]

        def first_spell_free(rows, oh, m, fee):
            ok = [(r["requested_baskets"] * r["unit_cost_eur"] + oh) * (1 + m) <= fee for r in rows]
            if not ok[-1]:
                return None
            last_bad = max((i for i, v in enumerate(ok) if not v), default=-1)
            return months[last_bad + 1]

        expect = {("abundance", .2, 1., 5): "2028-10", ("abundance", .2, 2., 5): "2030-05",
                  ("abundance", .5, 2., 5): "2032-05", ("abundance", 1., 2., 5): "2036-12",
                  ("abundance", .2, 4., 5): None, ("abundance", .2, 4., 10): "2027-07",
                  ("balanced", .2, 1., 5): "2031-03", ("balanced", .2, 2., 5): "2034-01",
                  ("balanced", .5, 1., 5): "2033-06", ("balanced", 1., 4., 10): None}
        for (scenario_id, m, oh, fee), month in expect.items():
            rows = self.m3.run_path(self.config, scenario_id, "Rental", "mainstream")
            self.assertEqual(first_spell_free(rows, oh, m, fee), month, (scenario_id, m, oh, fee))
        # The exported ensemble agrees in every analogue window.
        settings = {r["setting_id"]: r for r in read_json("exports/v2/ensemble_settings.json")["rows"]}
        thresholds = {r["setting_id"]: r for r in read_json("exports/v2/ensemble_thresholds.json")["rows"]}
        checked = 0
        for sid, s in settings.items():
            key = (s["scenario_id"], s["contestable_markup"], s["overhead_eur"], 5)
            if (s["basis"], s["tier_id"], s["pricing_regime"]) != ("Rental", "mainstream", "contestable_low_tier") \
                    or key not in expect:
                continue
            hist = thresholds[sid]["thresholds"]["commercial_feasible"]["5"]
            self.assertEqual({h[0] for h in hist}, {expect[key]}, key)
            self.assertEqual(sum(h[2] for h in hist), 14)
            checked += 1
        self.assertGreater(checked, 0)
        shares = {(r["scenario_id"], r["basis"]): r["by_pricing_regime"]
                  for r in read_json("exports/v2/ensemble_summary.json")["rows"]
                  if r["year"] == 2036 and r["tier_id"] == "mainstream"}
        for (scenario_id, basis), (five, ten) in {("abundance", "Rental"): (.6667, 1.),
                                                  ("balanced", "Rental"): (.4444, .8889),
                                                  ("scarcity", "Rental"): (0., .2222)}.items():
            regime = shares[(scenario_id, basis)]["contestable_low_tier"]["commercial_feasible"]
            self.assertAlmostEqual(regime["5"], five, places=4)
            self.assertAlmostEqual(regime["10"], ten, places=4)
        self.assertAlmostEqual(shares[("abundance", "Rental")]["sticky"]["commercial_feasible"]["10"], .2)

    def test_export_flags_minor_fixes(self):
        # F9, F11, F14.
        settings = read_json("exports/v2/ensemble_settings.json")["rows"]
        for r in settings:
            expected = .03 if r["pricing_id"].endswith("_h3") else .02
            self.assertEqual(r["hicp_for_nominal"], expected)
            if r["pricing_regime"] == "contestable_low_tier":
                self.assertIsNone(r["hicp"])
        thresholds = read_json("exports/v2/ensemble_thresholds.json")["rows"]
        for row in thresholds:
            for measure, fees in row["spell_free"].items():
                for fee, flag in fees.items():
                    hist = row["thresholds"][measure][fee]
                    if flag:
                        self.assertTrue(all(h[1] is None or h[0] is None or h[1] < h[0] for h in hist), hist)
        self.assertTrue(any(not f for r in thresholds for fees in r["spell_free"].values() for f in fees.values()))
        meta = read_json("exports/v2/metadata.json")
        self.assertEqual(meta["classification"], "MIXED")

    def test_sticky_floor_identity(self):
        # QR2: posted >= (A_t - pass_through * baskets * c_ref) * (1 - markdown) because unit cost >= 0.
        for scenario_id, scenario in self.config["scenarios"].items():
            for basis in ("Owned", "Rental"):
                ref = self.m3.reference_cost(self.config, scenario_id, basis, .9)
                for tier_id, tier in self.config["tiers"].items():
                    rows = self.m3.run_path(self.config, scenario_id, basis, tier_id, extra_events=("price_war",))
                    for month, row in enumerate(rows):
                        floor = (tier["anchor"] / 1.02 ** (month / 12)
                                 - scenario["pass_through"] * row["requested_baskets"] * ref)
                        self.assertGreaterEqual(row["commercial_fee_eur"] + 1e-9, floor * (1 - .25))

    def test_real_capital_rate(self):
        self.assertAlmostEqual(self.m3.real_rate(.0812, .02), .06, places=12)
        self.assertAlmostEqual(self.m3.real_rate(.02, .02), 0)
        for scenario_id, rate in (("abundance", .04), ("balanced", .06), ("scarcity", .11)):
            rows = self.m3.run_path(self.config, scenario_id, "Owned", "mainstream")
            self.assertEqual(rows[0]["capital_rate"], rate)
        # The capital-rate plumbing reproduces the M2.3 annuity at 6% (life 4, 0.12 USD/kWh) exactly.
        life = read_json("data/processed/m2_3/life.json")["rows"]
        target = next(r for r in life if r["basis"] == "Owned" and r["life_years"] == 4
                      and r["capital_rate_per_year"] == .06)
        rows = self.m3.run_path(self.config, "balanced", "Owned", "mainstream", overrides={"energy_usd_kwh": .12})
        self.assertAlmostEqual(rows[0]["sustainable_fee_eur"], target["initial_required_eur_per_subscriber_month"],
                               places=9)
        base = self.m3.run_path(self.config, "balanced", "Owned", "mainstream")
        financed = self.m3.run_path(self.config, "balanced", "Owned", "mainstream", extra_events=("financing",))
        self.assertEqual(financed[0]["capital_rate"], .06)
        self.assertAlmostEqual(financed[30]["capital_rate"], .09)  # +3 pp at the hold (start 24, ramp 3)
        self.assertGreater(financed[30]["unit_cost_eur"], base[30]["unit_cost_eur"])
        rental = self.m3.run_path(self.config, "balanced", "Rental", "mainstream", extra_events=("financing",))
        self.assertEqual(rental[30]["unit_cost_eur"],
                         self.m3.run_path(self.config, "balanced", "Rental", "mainstream")[30]["unit_cost_eur"])

    def test_closed_form_cost_flags_equal_households_feasibility(self):
        from token_floor.households import Supply, Workload, feasibility
        from token_floor.simulator import load_config
        consumer = load_config()[1]
        for scenario_id in ("balanced", "scarcity"):
            rows = self.m3.run_path(self.config, scenario_id, "Owned", "premium", overrides={"resale_discount": .1})
            work = Workload(200, 40, consumer.baskets_per_session, consumer.baskets_per_job)
            for row in rows[::7]:
                supply = Supply(row["unit_cost_eur"], row["capacity_baskets"], True)
                for fee, flag in row["cost_feasible"].items():
                    expected = feasibility(supply, work, float(fee),
                                           row["overhead_eur"] + row["resale_shortfall_eur"], row["margin"])["feasible"]
                    self.assertEqual(flag, expected)

    def test_capacity_short_is_known_not_full_service(self):
        rows = self.m3.run_path(self.config, "scarcity", "Owned", "mainstream")
        short = [r for r in rows if r["capacity_short"]]
        self.assertTrue(short)
        for row in short:
            self.assertIs(row["full_service"], False)
            self.assertEqual(set(row["cost_proximity"].values()), {False})
        trajectories = read_json("exports/v2/trajectories.json")["rows"]
        scarce = [r for r in trajectories if r["scenario_id"] == "scarcity"]
        self.assertEqual(sum(r["cost_proximity_unknown_draws"] for r in scarce), 0)
        self.assertGreater(sum(r["not_full_service_draws"] for r in scarce), 0)

    def test_library_completeness(self):
        from copy import deepcopy
        partial = deepcopy(self.panel)
        partial["windows"] = partial["windows"][1:]
        with self.assertRaisesRegex(ValueError, "frozen library"):
            self.m3.enumerate_windows(partial)
        partial["assumed_subset"] = {"classification": "ASSUMED", "start_years": list(range(2002, 2015)),
                                     "reason": "test subset"}
        self.assertEqual(len(self.m3.enumerate_windows(partial)), 13)
        partial["assumed_subset"]["classification"] = "OBSERVED"
        with self.assertRaises(ValueError):
            self.m3.enumerate_windows(partial)
        self.assertEqual(len(self.m3.enumerate_windows(self.panel)), 14)

    def test_ensemble_enumeration_count_and_determinism(self):
        import export_m3
        small = json.loads(json.dumps(self.config))
        small["scenarios"] = {"balanced": small["scenarios"]["balanced"]}
        small["tiers"] = {"mainstream": small["tiers"]["mainstream"]}
        a = export_m3.build_ensemble(small, self.panel)
        b = export_m3.build_ensemble(small, self.panel)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        spec = self.config["ensemble"]
        grid = len(spec["pricing"]) * len(spec["resale"]) * len(spec["overhead_multiplier"])
        self.assertEqual(grid, 96)
        self.assertEqual(len(a["ensemble_settings"]), 2 * grid)  # Owned and Rental
        self.assertEqual(len({r["setting_id"] for r in a["ensemble_settings"]}), 2 * grid)
        for row in a["ensemble_paths"]:
            windows = sorted(w for group in row["window_ids"] for w in group)
            self.assertEqual(windows, list(range(2001, 2015)))  # every analogue exactly once per setting
        for row in a["ensemble_summary"]:
            self.assertEqual(row["grid_points"], grid * 14)
        release = read_json("exports/v2/metadata.json")["rows"][0]["ensemble"]
        self.assertEqual(release["grid_points_total"], 96 * 14 * 12)
        self.assertEqual(release["enumeration"], "exhaustive")
        self.assertIsNone(release["sampling"])
        self.assertEqual(len(read_json("exports/v2/ensemble_settings.json")["rows"]), 96 * 12)


class ReleaseRebuild(unittest.TestCase):
    def test_rebuild_matches_committed_exports_byte_for_byte(self):
        # QR8: regenerate the full release into a temporary folder and compare every file with exports/v2 and
        # contracts/schemas.
        import tempfile
        import export_m3
        with tempfile.TemporaryDirectory() as folder:
            out, schemas = Path(folder) / "v2", Path(folder) / "schemas"
            export_m3.publish(export_m3.parser().parse_args(["--out", str(out), "--schema-out", str(schemas)]))
            for fresh_dir, committed_dir in ((out, ROOT / "exports/v2"), (schemas, ROOT / "contracts/schemas")):
                fresh = sorted(p.name for p in fresh_dir.glob("*.json"))
                self.assertEqual(fresh, sorted(p.name for p in committed_dir.glob("*.json")))
                for name in fresh:
                    with self.subTest(file=name):
                        self.assertEqual((fresh_dir / name).read_bytes(), (committed_dir / name).read_bytes())
