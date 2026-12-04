"""M5 pre-registration checks (DECISIONS #55-#64). Verifies the freeze manifest (markdown, criteria, this test, the panel files and the
like_for_like source), the schema, the arithmetic of the grid, index bands, seed prices and fractions, that every numeric threshold in
the JSON appears verbatim in the markdown, and that every evidence row exists in the frozen panel snapshot (git tag m5-prereg-v1 when it
exists, otherwise the working tree after its sha256 matches the manifest). No model or scoring code is involved."""
import csv
import hashlib
import inspect
import io
import itertools
import json
import math
import re
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from token_floor import sd  # noqa: E402
from token_floor.audit import load_comparisons  # noqa: E402
from token_floor.consumer_history import like_for_like  # noqa: E402
from token_floor.structural import BASE, profile_from_row  # noqa: E402

TAG = "m5-prereg-v1"
TWIN_FORMULA = "C^twin_i,t = (1 - s) x min(C_i,2024-12, L^base_i,2024-12) x (C_i,t / C_i,2024-12)"
CFG = ROOT / "config" / "m5_criteria.json"
MD = ROOT / "reports" / "M5_preregistration.md"
MANIFEST = ROOT / "config" / "m5_prereg_manifest.json"
PANEL = "data/processed/m2_1/"
LADDER = {8.0, 19.99, 20.0, 30.0, 100.0, 200.0, 249.99, 500.0}
LN = math.log(1.05)


def lf(raw):
    return raw.replace(b"\r\n", b"\n")


def sha(raw):
    return hashlib.sha256(lf(raw)).hexdigest()


def cfg():
    return json.loads(CFG.read_text(encoding="utf-8"))


def md_text():
    return lf(MD.read_bytes()).decode("utf-8")


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def frozen_bytes(rel):
    """The frozen version of a file: the tagged blob when the tag exists, else the working tree, which must match the manifest."""
    try:
        out = subprocess.run(["git", "show", f"{TAG}:{rel}"], cwd=ROOT, capture_output=True, check=True)
        return lf(out.stdout)
    except (subprocess.CalledProcessError, FileNotFoundError):
        raw = lf((ROOT / rel).read_bytes())
        if hashlib.sha256(raw).hexdigest() != manifest()["files"][rel]:
            raise AssertionError(f"{rel} differs from the manifest and the tag {TAG} does not exist")
        return raw


def panel_rows(name):
    return list(csv.DictReader(io.StringIO(frozen_bytes(f"{PANEL}{name}.csv").decode("utf-8"))))


def panel_json(name):
    return json.loads(frozen_bytes(f"{PANEL}{name}").decode("utf-8"))


def idx(x):
    return math.log(x) / LN


def numeric_leaves(node, path=""):
    if isinstance(node, bool):
        return
    if isinstance(node, (int, float)):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from numeric_leaves(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from numeric_leaves(value, f"{path}[{i}]")


class Freeze(unittest.TestCase):
    def test_hash_matches_markdown(self):
        raw = lf(MD.read_bytes())
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "markdown must have no BOM")
        self.assertEqual(cfg()["markdown_sha256"], hashlib.sha256(raw).hexdigest(),
                         "the markdown changed: a new pre-registration version is required")

    def test_manifest_covers_the_freeze_set_and_matches(self):
        m = manifest()
        expected = set(cfg()["scoring_precondition"]["frozen_files"]) - {"config/m5_prereg_manifest.json"}
        self.assertEqual(set(m["files"]), expected)
        for needed in ("config/m3.json", "config/m4a.json", "config/m2_2_events.json", "scripts/build_consumer.py",
                       "src/token_floor/sd.py", "src/token_floor/production.py", "src/token_floor/market.py",
                       "src/token_floor/structural.py", "src/token_floor/consumer_history.py"):
            self.assertIn(needed, expected)
        for rel in ("reports/M5_preregistration.md", "config/m5_criteria.json", "tests/test_m5_prereg.py"):
            self.assertEqual(m["files"][rel], sha((ROOT / rel).read_bytes()), rel)
        for rel in expected:
            self.assertEqual(m["files"][rel], hashlib.sha256(frozen_bytes(rel)).hexdigest(), rel)

    def test_when_the_tag_exists_everything_equals_its_tagged_blob(self):
        probe = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{TAG}"], cwd=ROOT, capture_output=True)
        if probe.returncode != 0:
            self.skipTest(f"tag {TAG} not created yet")
        for rel in list(manifest()["files"]) + ["config/m5_prereg_manifest.json"]:
            blob = subprocess.run(["git", "show", f"{TAG}:{rel}"], cwd=ROOT, capture_output=True, check=True).stdout
            self.assertEqual(sha(blob), sha((ROOT / rel).read_bytes()), rel)

    def test_like_for_like_source_is_frozen(self):
        source = inspect.getsource(like_for_like).encode("utf-8")
        self.assertEqual(manifest()["like_for_like_source_sha256"], sha(source))

    def test_scoring_precondition_is_written(self):
        pre = cfg()["scoring_precondition"]
        self.assertIn(f"git diff --quiet {TAG}", pre["command"])
        for rel in pre["frozen_files"]:
            self.assertTrue((ROOT / rel).exists(), rel)
        self.assertIn("config/m5_prereg_manifest.json", pre["frozen_files"])
        self.assertIn("git diff --quiet m5-prereg-v1 -- <every file", md_text())
        self.assertEqual(cfg()["git_tag"], TAG)

    def test_no_open_owner_placeholder_remains(self):
        for text in (md_text(), CFG.read_text(encoding="utf-8")):
            for word in ("PENDING", "PLACEHOLDER", "TODO", "owner decision O"):
                self.assertNotIn(word, text)
        self.assertEqual(cfg()["owner_decisions"]["decided_on"], "2026-12-04")


class Schema(unittest.TestCase):
    def test_top_level_keys_and_verdicts(self):
        c = cfg()
        for key in ("schema_version", "prereg_version", "markdown_sha256", "windows", "run_set", "patterns", "gate_criteria",
                    "conditional_checks", "null_models", "h_b", "forcing_clauses", "verdicts", "failure_handling",
                    "scoring_precondition", "owner_decisions", "gaps"):
            self.assertIn(key, c)
        self.assertEqual(c["verdicts"], ["PASS", "PASS-SIM-ONLY", "INCOMPLETE", "FAIL"])
        self.assertEqual(c["forcing_clauses"], 7)
        self.assertFalse(c["h_b"]["in_gate"])
        self.assertEqual(c["h_b"]["earliest_verdict"], "2027-06-30")
        self.assertIn("allowance tightening not observed (G-M5-2)", md_text())

    def test_gate_and_conditional_ids(self):
        c = cfg()
        self.assertEqual([x["id"] for x in c["gate_criteria"]], ["P1a", "P2s-low", "P2s-high", "P3"])
        self.assertEqual([x["id"] for x in c["conditional_checks"]], ["P1b", "P2s-high-band", "P2l-low", "P2l-high"])
        n = c["null_models"]
        self.assertEqual(n["discrimination_margin"], 0.25)
        self.assertEqual(n["beat_N1_on"], ["P1a", "P2s-low", "P2s-high", "P3"])
        self.assertEqual(n["beat_N2_on"], ["P1a"])
        self.assertFalse(n["null_auto_pass"])

    def test_p3_twin_design_is_pinned(self):
        p3 = cfg()["gate_criteria"][3]
        self.assertEqual((p3["capacity_cut_s"], p3["impulse_month"]), (0.35, "2025-01"))
        self.assertEqual((p3["scoring_months"], p3["scoring_month_count"], p3["min_months_each"]), (["2025-07", "2025-12"], 6, 4))
        self.assertEqual(p3["subset_size"], 144)
        self.assertEqual(p3["max_price_index_rise"], 1)
        self.assertEqual(set(p3["rationing_any_of"]), {"allowance_index_fall_at_least", "gate_removed", "twin_offers_fewer_paid_tiers"})

    def test_twin_formula_text_is_identical_everywhere(self):
        self.assertEqual(cfg()["gate_criteria"][3]["twin_capacity_formula"], TWIN_FORMULA)
        self.assertIn(TWIN_FORMULA, md_text())
        self.assertIn("binds at entry; later binding is reported", " ".join(md_text().split()))

    def test_twin_is_always_a_cut_and_binds_at_entry(self):
        """twin = (1-s) min(C_dec, L_dec) C_t/C_dec. Since min(C_dec, L_dec) <= C_dec the twin never exceeds (1-s) times the base
        capacity C_t = r C_dec, whatever the December load ratio and the capacity growth r. At entry (load unchanged from December,
        r = 1) the twin is below the base load in every case; for larger r it binds only while (1-s) min(C, L) r < L (reported)."""
        s = cfg()["gate_criteria"][3]["capacity_cut_s"]
        for load_over_capacity in (0.8, 1.2, 2.0):
            for r in (1.0, 1.3, 1.6, 1.8):
                c_dec, l_dec = 1.0, load_over_capacity
                base_capacity = r * c_dec
                twin = (1 - s) * min(c_dec, l_dec) * r
                self.assertLessEqual(twin, (1 - s) * base_capacity + 1e-12, (load_over_capacity, r))
                if r == 1.0:
                    self.assertLess(twin, l_dec, (load_over_capacity, r))  # binds at entry
                    self.assertLess(twin, base_capacity)

    def test_theta_algorithm_is_pinned(self):
        pin = cfg()["run_set"]["fixed_assumed"]["theta_bisection"]
        self.assertEqual((pin["lo"], pin["hi"], pin["iterations"]), (0.001, 1, 40))
        self.assertNotIn("smallest theta", md_text())
        self.assertIn("else lo = mid, and theta = hi", md_text())

    def test_tag_anchor_is_written(self):
        anchor = cfg()["scoring_precondition"]["tag_anchor"]
        self.assertEqual(anchor["recorded_in"], ["DECISIONS.md", "HANDOFF.md"])
        self.assertIn("m5-prereg-v1^{commit}", anchor["check"])
        self.assertIn("m5-prereg-v1^{commit}", md_text())

    def test_windows_ordered(self):
        w = cfg()["windows"]
        self.assertEqual(w["design_visible"][0], w["history"][0])
        self.assertLess(w["design_visible"][1], w["scoring_2026"][0])
        self.assertEqual(w["scoring_2026"][1], w["history"][1])
        self.assertLess(w["history"][1], w["forward_unscored"][0])


class Numbers(unittest.TestCase):
    def test_every_numeric_threshold_appears_verbatim_in_markdown(self):
        c, text = cfg(), md_text()
        parts = {"run_set": c["run_set"], "gate_criteria": c["gate_criteria"], "conditional_checks": c["conditional_checks"],
                 "null_models": c["null_models"], "band_derivation": c["band_derivation"],
                 "majors": [c["major_firm_min_paid_share"], c["tier_min_share_of_firm_paid"], c["tier_min_persistence_months"]]}
        missing = []
        for path, value in numeric_leaves(parts):
            token = repr(value) if isinstance(value, float) else str(value)
            if isinstance(value, float) and value == int(value) and "e" not in token:
                token = str(int(value)) + ".0"
            pattern = r"(?<![\d.])" + re.escape(token) + (r"0*(?!\d)" if "." in token else r"(?![\d])")
            if not re.search(pattern, text):
                missing.append((path, token))
        self.assertFalse(missing, f"numeric thresholds missing from the markdown: {missing}")

    def test_fractions_and_min_cells(self):
        for crit in cfg()["gate_criteria"] + cfg()["conditional_checks"]:
            frac = Fraction(crit["min_fraction"])
            self.assertEqual(crit["min_cells"], math.ceil(frac * crit["subset_size"]), crit["id"])
        shapes = {c["min_fraction"] for c in cfg()["gate_criteria"]}
        levels = {c["min_fraction"] for c in cfg()["conditional_checks"] if c["id"] != "P2s-high-band"}
        self.assertEqual((shapes, levels), ({"2/3"}, {"1/2"}))

    def test_index_bands_are_ceil_floor_of_the_usd_bands(self):
        c = cfg()
        bands = c["band_derivation"]["bands_usd"]
        flagship = [math.ceil(idx(bands["flagship"][0])), math.floor(idx(bands["flagship"][1]))]
        low = [math.ceil(idx(bands["low"][0])), math.floor(idx(bands["low"][1]))]
        high = [math.ceil(idx(bands["high"][0])), math.floor(idx(bands["high"][1]))]
        cond = {x["id"]: x for x in c["conditional_checks"]}
        crit = {x["id"]: x for x in c["gate_criteria"]}
        self.assertEqual(cond["P1b"]["index_bounds"], flagship)
        self.assertEqual(cond["P2l-low"]["index_bounds"], low)
        self.assertEqual(cond["P2l-high"]["index_bounds"], high)
        rl, rc = c["band_derivation"]["ratio_bands"]["low"], c["band_derivation"]["ratio_bands"]["conditional_high"]
        self.assertEqual(crit["P2s-low"]["index_diff_bounds"], [math.ceil(idx(rl[0])), math.floor(idx(rl[1]))])
        self.assertEqual(cond["P2s-high-band"]["index_diff_bounds"], [math.ceil(idx(rc[0])), math.floor(idx(rc[1]))])
        self.assertEqual(crit["P2s-high"]["min_index_diff"], math.ceil(idx(2)))
        self.assertEqual(crit["P1a"]["max_abs_index_step"], 2)
        self.assertAlmostEqual(1.05 ** 2 - 1, 0.1025)

    def test_grid_arithmetic_and_subset(self):
        run = cfg()["run_set"]
        grid = run["scoring_grid"]
        axes = [grid["m_w_usd"], grid["sigma_w"], list(grid["g_per_year"]), grid["n_firms"], grid["alpha_agentic"], grid["rho_0"]]
        self.assertEqual(math.prod(len(a) for a in axes), run["n_configs"])
        self.assertEqual(run["n_configs"], 144)
        self.assertEqual(run["fixed_assumed"]["consumer_types"] * grid["alpha_agentic"][0], 12)
        for alpha in grid["alpha_agentic"]:
            self.assertEqual(run["fixed_assumed"]["consumer_types"] * alpha, round(run["fixed_assumed"]["consumer_types"] * alpha))
        dev = run["development_grid"]
        for key in ("m_w_usd", "sigma_w", "n_firms", "alpha_agentic", "rho_0"):
            self.assertFalse(set(grid[key]) & set(dev[key]), key)
        self.assertFalse(set(grid["g_per_year"].values()) & set(dev["g_per_year"]))
        self.assertEqual(run["fixed_assumed"]["price_adjustment_menu_cost"], 0)

    def test_grid_is_not_a_guard_against_the_ladder(self):
        """Honest statement, not a guard: the ratio-1.05 grid lies within 2.5% of every ladder price (always true for this ratio)."""
        grid = [1.05 ** j for j in range(0, 142)]
        for price in LADDER:
            nearest = min(grid, key=lambda g: abs(math.log(g / price)))
            self.assertLess(abs(nearest / price - 1), 0.025)
        run = cfg()["run_set"]
        self.assertFalse(set(run["scoring_grid"]["m_w_usd"]) & LADDER)
        self.assertEqual(run["fixed_assumed"]["price_index_max"], 141)
        self.assertLessEqual(1.05 ** 141, 1000)

    def test_register_derivations(self):
        fixed = cfg()["run_set"]["fixed_assumed"]
        events = json.loads((ROOT / "config" / "m2_2_events.json").read_text(encoding="utf-8"))
        text = json.dumps(events)
        events_cfg = json.loads(text)
        while "baskets_per_job" not in events_cfg:
            events_cfg = next(v for v in events_cfg.values() if isinstance(v, dict) and "baskets_per_job" in json.dumps(v))
        self.assertIn('"human_sessions": 100', text)
        self.assertIn('"baskets_per_session": 0.01', text)
        self.assertEqual(fixed["x_human_baskets"], 100 * 0.01)
        m3 = json.loads((ROOT / "config" / "m3.json").read_text(encoding="utf-8"))["tiers"]
        per_job = events_cfg["baskets_per_job"] if "baskets_per_job" in events_cfg else None
        self.assertEqual(per_job, 0.2)
        premium = m3["premium"]["agent_jobs"] * per_job / (m3["premium"]["human_sessions"] * 0.01)
        self.assertEqual(fixed["agentic_usage_ratio"], premium)
        self.assertEqual(fixed["agentic_value_multiplier"], m3["premium"]["wtp_ceiling"] / m3["mainstream"]["wtp_ceiling"])
        self.assertEqual(fixed["margin_n1"], m3["mainstream"]["margin"])
        self.assertEqual(fixed["overhead_usd"], m3["mainstream"]["overhead"])
        self.assertAlmostEqual(1.25 ** fixed["free_allowance_exponent"], 0.1074, places=4)


class Seeds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        cls.profile = profile_from_row(row)
        cls.params = sd.SDParams()

    def cost(self, g, month):
        tb = sd.CostTables(self.profile, None, g, month, month, self.params)
        return tb.rental_v[0] + tb.rental_f[0] / self.params.target_utilization

    def seed(self, g, month=-23):
        fixed = cfg()["run_set"]["fixed_assumed"]
        c = self.cost(g, month)
        price = (c * fixed["seed_allowance_baskets"] + fixed["overhead_usd"]) / (1 - fixed["margin_n1"])
        j = math.floor(idx(price) + 0.5) if idx(price) % 1 != 0.5 else math.floor(idx(price))
        return c, price, j

    def test_seed_prices_match_the_pinned_values(self):
        pinned = cfg()["run_set"]["fixed_assumed"]["seed_prices"]
        self.assertEqual(self.params.target_utilization, cfg()["run_set"]["fixed_assumed"]["seed_utilisation"])
        for key, g in (("0.0", 0.0), ("0.15", 0.15), ("0.30", 0.30)):
            c, price, j = self.seed(g)
            self.assertAlmostEqual(c, pinned[key]["unit_cost"], places=4)
            self.assertAlmostEqual(price, pinned[key]["price"], places=4)
            self.assertEqual(j, pinned[key]["index"])

    def test_seed_is_not_within_25_percent_of_20(self):
        for g in (0.0, 0.15, 0.30):
            _, _, j = self.seed(g)
            self.assertFalse(15 <= 1.05 ** j <= 25, (g, 1.05 ** j))

    def test_p1a_subset_is_pinned_by_list_and_n1_fall_is_reported(self):
        fixed = cfg()["run_set"]["fixed_assumed"]
        grid = cfg()["run_set"]["scoring_grid"]
        p1a = cfg()["gate_criteria"][0]
        self.assertEqual(p1a["s1_g_values"], [0.15, 0.30])
        self.assertNotIn("n1_min_fall", p1a)
        cells = 144 // len(grid["g_per_year"]) * len(p1a["s1_g_values"])
        self.assertEqual(cells, p1a["subset_size"])
        self.assertTrue(set(p1a["s1_g_values"]) <= set(grid["g_per_year"].values()))
        for g in grid["g_per_year"].values():  # reported N1 falls: 0 for g = 0, about 22 and 39 percent otherwise
            fall = 1 - 1.05 ** self.seed(g, 11)[2] / 1.05 ** self.seed(g, -23)[2]
            self.assertEqual(fall >= 0.15, g in p1a["s1_g_values"])
        # unit-cost declines quoted in the markdown (32 and 52 percent)
        falls = [1 - self.cost(g, 11) / self.cost(g, -23) for g in (0.15, 0.30)]
        self.assertEqual([round(f * 100) for f in falls], [32, 52])
        self.assertIn("32 to 52 percent", md_text())
        self.assertGreater(fixed["rental_variable_usd_per_basket"], 0)

    def test_capacity_reference_is_g_independent_and_runs_differ_only_through_efficiency(self):
        fixed = cfg()["run_set"]["fixed_assumed"]
        self.assertEqual(fixed["capacity_reference_seed_index"], self.seed(0.0)[2])
        anchors = []
        for g in (0.0, 0.15, 0.30):
            tb0 = sd.CostTables(self.profile, None, g, 0, 0, self.params)
            anchors.append((tb0.rental_v[0], tb0.rental_f[0], tb0.kappa[0]))
            tb = sd.CostTables(self.profile, None, g, -23, -23, self.params)
            factor = (1 + g) ** (-23 / 12)
            self.assertAlmostEqual(tb.factor[0], factor)
            self.assertAlmostEqual(tb.rental_f[0], tb0.rental_f[0] / factor, places=9)  # cost and capacity share one efficiency path
            self.assertAlmostEqual(tb.kappa[0], tb0.kappa[0] * factor, places=9)
            self.assertAlmostEqual(tb.rental_v[0], tb0.rental_v[0])
        self.assertEqual(len(set(anchors)), 1, "at 2026-01 every g must give the same cost and capacity")
        self.assertEqual(self.params.target_utilization, fixed["seed_utilisation"])

    def test_cost_identity_with_engine_form(self):
        tb = sd.CostTables(self.profile, None, 0.15, -23, -23, self.params)
        for u in (0.3, 0.75, 1.0):
            self.assertAlmostEqual(tb.rental_cost(-23, u), tb.rental_v[0] + tb.rental_f[0] / u)
        self.assertAlmostEqual(tb.rental_v[0], cfg()["run_set"]["fixed_assumed"]["rental_variable_usd_per_basket"])


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices = panel_rows("prices")
        cls.access = panel_rows("access")
        cls.obs = panel_rows("observations")
        cls.by_price = {r["id"]: (i, r) for i, r in enumerate(cls.prices, 2)}
        cls.c = cfg()["patterns"]

    def check_prices(self, rows):
        self.assertTrue(rows)
        for row in rows:
            line, record = self.by_price[row["id"]]
            self.assertEqual(line, row["line"], "line numbers are informational but must match the frozen snapshot")
            self.assertEqual((float(record["amount"]), record["currency"], record["price_basis"]),
                             (row["amount"], row["currency"], row["price_basis"]))

    def test_price_rows_keyed_by_id(self):
        e1, e2, e3 = (self.c[p]["evidence"] for p in ("P1", "P2", "P3"))
        for rows in (e1["rows_before_2026"], e1["rows_2026"], e1["context_not_scored"], e2["low_tier_rows_2026"],
                     e2["intermediate_context"], e2["high_rows_before_2026"], e2["high_rows_2026"], e3["price_rows"]):
            self.check_prices(rows)

    def test_p1_is_all_usd_flagship_rows(self):
        e = self.c["P1"]["evidence"]
        cited = {r["id"] for r in e["rows_before_2026"] + e["rows_2026"]}
        found = {r["id"] for r in self.prices if r["currency"] == "USD" and r["price_basis"] == "list"
                 and float(r["amount"]) in (19.99, 20.0)}
        self.assertEqual(cited, found)
        self.assertEqual((len(e["rows_before_2026"]), len(e["rows_2026"])), (11, 7))
        for row in e["rows_before_2026"]:
            self.assertLess(row["id"].split("|")[-1], "2026-01-01")
        for row in e["rows_2026"]:
            self.assertGreaterEqual(row["id"].split("|")[-1], "2026-01-01")
        eur = [r["line"] for r in e["context_not_scored"]]
        self.assertEqual(eur, [21, 22, 49, 33])  # three EUR rows plus the xAI Premium 30 context row
        plus_first = min(r["id"].split("|")[-1] for r in self.prices if r["id"].startswith("OpenAI/ChatGPT/Plus"))
        self.assertEqual(plus_first, "2023-02-01")
        self.assertEqual(self.prices[43 - 2]["id"].split("|")[-1], "2023-02-01")
        xai = [float(r["amount"]) for r in self.prices if r["id"].startswith("xAI/")]
        self.assertNotIn(20.0, xai)
        self.assertEqual(min(a for a in xai if a > 8), 30.0)

    def test_p2_is_all_low_and_high_rows(self):
        e = self.c["P2"]["evidence"]
        usd = [r for r in self.prices if r["currency"] == "USD" and r["price_basis"] == "list"]
        low = {r["id"] for r in usd if float(r["amount"]) < 19}
        high = {r["id"] for r in usd if float(r["amount"]) >= 90}
        self.assertEqual({r["id"] for r in e["low_tier_rows_2026"]}, low)
        self.assertEqual({r["id"] for r in e["high_rows_before_2026"] + e["high_rows_2026"]}, high)
        self.assertEqual((len(low), len(high)), (2, 21))
        self.assertEqual((len(e["high_rows_before_2026"]), len(e["high_rows_2026"])), (7, 14))
        self.assertEqual(sorted({float(r["amount"]) for r in usd}), e["ladder_usd"])
        self.assertEqual({i for i, r in enumerate(self.prices, 2) if r["price_basis"] == "from"}, {11, 13, 15})
        self.assertFalse([r for r in usd if 8 < float(r["amount"]) < 19])

    def test_access_and_observation_rows(self):
        e = self.c["P3"]["evidence"]
        by = {(r["id"], r["capability"]): (i, r) for i, r in enumerate(self.access, 2)}
        for row in e["access_rows"]:
            line, record = by[(row["id"], row["capability"])]
            self.assertEqual(line, row["line"])
            for key in ("allowance", "amount", "unit", "reset", "bound"):
                self.assertEqual(record[key], row[key], (row["id"], key))
        obs = {r["id"]: (i, r) for i, r in enumerate(self.obs, 2)}
        for row in e["observation_rows"]:
            line, record = obs[row["id"]]
            self.assertEqual((line, record["notes"]), (row["line"], row["notes"]))
        for line in (2, 4, 6, 17, 19, 28, 33, 65, 72, 73, 74, 75):
            self.assertIn(line, {r["line"] for r in e["access_rows"]})

    def test_markdown_tokens_equal_json_rows(self):
        md_tokens = {(f, int(n)) for f, n in re.findall(r"\b(prices|access|observations)\.csv:L(\d+)", md_text())}
        out = set()
        for p in ("P1", "P2", "P3"):
            for key, rows in self.c[p]["evidence"].items():
                if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                    out |= {(r["file"].split(".")[0], r["line"]) for r in rows}
        self.assertEqual(md_tokens, out)

    def test_like_for_like_pairs_and_claims_in_metrics(self):
        metrics = panel_json("metrics.json")
        pairs, declines, increases = 0, 0, 0
        for caps in metrics["Dated numerical allowances by plan"].values():
            for points in caps.values():
                points = sorted(points, key=lambda p: p["date"])
                for earlier, later in itertools.combinations(points, 2):
                    if like_for_like(earlier, later):
                        pairs += 1
                        declines += later["amount"] < earlier["amount"]
                        increases += later["amount"] > earlier["amount"]
        e = self.c["P3"]["evidence"]
        self.assertEqual((pairs, declines, increases), (e["like_for_like_pairs"], e["like_for_like_declines"], 0))
        claude = {p["date"]: p for p in metrics["Dated numerical allowances by plan"]["Anthropic/Claude/Pro"]
                  ["Claude Pro messages (short conversations)"]}
        self.assertFalse(like_for_like(claude["2023-10-11"], claude["2025-01-16"]))
        self.assertEqual(metrics["Deep research feature Pro to Plus"]["days"], 23)
        self.assertFalse(metrics["Deep research feature Pro to Plus"]["censored"])
        self.assertEqual(metrics["Astra Ultrafast Pro 500 to Pro 100"]["days"], 65)
        self.assertTrue(metrics["Astra Ultrafast Pro 500 to Pro 100"]["censored"])
        ladder = metrics["Witnessed price ladder by provider, market and year"]
        usd = sorted({p for key, vals in ladder.items() if "|USD|" in key for p in vals})
        self.assertEqual(usd, self.c["P2"]["evidence"]["ladder_usd"])


if __name__ == "__main__":
    unittest.main()
