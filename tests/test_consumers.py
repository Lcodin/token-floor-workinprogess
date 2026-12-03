import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_consumer import build
from token_floor.consumer_history import (PANEL, like_for_like, access_price, api_equivalent_value, bundle, bundle_timeline,
                                          allowance_series, chronological_baselines, diffusion, read_panel)
from token_floor.households import REGIMES, Supply, Workload, affordability, commercial, feasibility


class Panel(unittest.TestCase):
    def test_build_and_traceability(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(out=Path(tmp))
            built = ["sources", "observations", "prices", "access", "coverage"]
            for path in [*(PANEL / (n + ".csv") for n in built), PANEL / "metrics.json"]:
                self.assertEqual(path.read_text(encoding="utf-8"), (Path(tmp)/path.name).read_text(encoding="utf-8"))
        def read(name):
            with (PANEL / (name+".csv")).open(encoding="utf-8", newline="") as stream:
                return list(csv.DictReader(stream))
        sources = {r["source"]: r for r in read("sources")}
        for key, source in sources.items():
            raw = (ROOT / "data/raw/m2_1" / (key+".json")).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(raw).hexdigest(), source["sha256_lf"])
            self.assertTrue(source["excerpt"] and source["url"].startswith("https://"))
        observations = read("observations")
        ids = {r["id"] for r in observations}
        self.assertEqual(len(ids),len(observations))
        self.assertTrue(all(r["source"] in sources for r in observations))
        self.assertTrue(all(r["id"] in ids for r in read("access")+read("prices")))
        self.assertEqual(len({r["id"] for r in read("prices")}),len(read("prices")))
        kinds = {"missing","dynamic","numerical","undisclosed","relative","documented unlimited"}
        self.assertEqual({r["allowance"] for r in read("access")}, kinds)

    def test_fixed_contract_and_missing_price(self):
        rows = read_panel()
        args = (rows,"2026-09-09","USD reference","USD","GPT-Live-1","hours","day")
        self.assertEqual(access_price(*args,10,"voice"),100)
        self.assertEqual(access_price(*args,16,"voice"),200)
        self.assertIsNone(access_price(*args,16,"p99 < 1 second"))
        self.assertFalse(bundle(rows,20,"EUR","US"))
        self.assertTrue(all(r["price"] is None for r in rows if r["source"]=="research"))

    def test_diffusion_and_censor(self):
        rows = read_panel()
        prefix = "OpenAI/ChatGPT/"
        lag = diffusion(rows,"Deep research (original)",prefix+"Pro 200",prefix+"Plus","2025-02-02","2025-02-25")
        self.assertEqual((lag["days"],lag["censored"]),(23,False))
        pending = diffusion(rows,"Astra Ultrafast",prefix+"Pro 500",prefix+"Pro 100","2026-09-29","2026-12-03")
        self.assertEqual((pending["days"],pending["censored"]),(65,True))


    def test_evidence_check_and_corrections(self):
        with (PANEL / "evidence_check.csv").open(encoding="utf-8", newline="") as stream:
            checks = list(csv.DictReader(stream))
        failures = {(r["source"], r["status"]) for r in checks if r["status"] != "verified"}
        # Only the two disclosed exceptions: a 403 page and a client-rendered page.
        self.assertEqual(failures, {("perplexity", "no local capture"), ("spain", "not found in capture")})
        plans = {r["plan_id"] for r in read_panel() if r["source"] == "credits"}
        self.assertEqual(plans, {"Anthropic/Claude/Max", "Anthropic/Claude/Ultra"})
        archived = [r for r in read_panel() if r["archive_url"]]
        self.assertTrue(archived and all(r["evidence"] for r in archived))

    def test_baselines_are_prior_only(self):
        def row(day, price, plan="P/X/A", basis="list"):
            return dict(plan_id=plan, region="R", currency="USD", date=day, price=price, price_basis=basis)
        rows = [row("2024-01-01", 10), row("2024-07-01", 20), row("2025-01-01", 40), row("2025-02-01", 99, basis="from")]
        result = chronological_baselines(rows)
        self.assertEqual(result["n_targets"], 2)
        first, second = result["targets"]
        self.assertIsNone(first["trend"])
        self.assertEqual((first["constant"], first["constant_abs_error"]), (10, 10))
        # Trend through 10 -> 20 over 182 days, extrapolated 184 days: slightly above 40.
        self.assertAlmostEqual(second["trend"], 20 * 2 ** (184 / 182), places=4)
        self.assertEqual(result["nominal_changes_within_series"], 2)

    def test_bundle_and_api_equivalent(self):
        rows = read_panel()
        timeline = bundle_timeline(rows)
        self.assertTrue(all(19.99 <= r["price"] <= 20 for r in timeline))
        self.assertEqual(len({r["plan"].split("/")[0] for r in timeline}), 5)
        self.assertIsNone(api_equivalent_value(None, 3))
        self.assertEqual(api_equivalent_value(2, 3), 6)
        with self.assertRaises(ValueError):
            api_equivalent_value(-1, 3)


class Subscriber(unittest.TestCase):
    work = Workload(100,5,.01,.2)
    supply = Supply(3,10,True)

    def offer(self, regime, supply=None, **changes):
        settings = dict(reference_cost=5,pass_through=.5,scarcity_surcharge=2,frontier_premium=80,frontier=False)
        return commercial(supply or self.supply,self.work,regime,20,2,.2,**(settings|changes))

    def test_budget_and_capacity_units(self):
        source = dict(sustainable=4,capacity=600,eligible=True,equilibrium=9999)
        self.assertEqual(Supply.from_m2(source,15,100,.75),Supply(3,12,True))
        quote = feasibility(self.supply,self.work,10,2,.2)
        self.assertEqual((quote["subscriber_cost"], quote["required_fee"], quote["max_sessions"],quote["max_agent_jobs"]),(8,10,100,5))
        self.assertTrue(quote["feasible"])
        self.assertFalse(feasibility(Supply(3,1,True),self.work,100,2,.2)["feasible"])

    def test_regimes(self):
        self.assertEqual([self.offer(r)["fee"] for r in REGIMES],[20,18,20,20])
        scarce = self.offer(REGIMES[2],Supply(3,1,True))
        self.assertEqual((scarce["fee"],scarce["sessions_served"],scarce["jobs_served"]),(22,100,0))
        self.assertEqual(self.offer(REGIMES[3],frontier=True)["fee"],100)
        cheap = self.offer(REGIMES[0],Supply(1,100,True))
        self.assertGreater(cheap["max_baskets"],self.offer(REGIMES[0])["max_baskets"])

    def test_allowance_series_bounds_and_ambiguous_reset(self):
        series = allowance_series(read_panel())
        pro = series["Anthropic/Claude/Pro"]["Claude Pro messages (short conversations)"]
        self.assertEqual([p["bound"] for p in pro], ["lower", "lower", "approx", "approx"])
        self.assertEqual([p["reset_unambiguous"] for p in pro], [True, False, True, True])
        self.assertFalse(like_for_like(pro[0], pro[2]))  # lower bound/8 h vs approx/5 h
        self.assertTrue(like_for_like(pro[2], pro[3]))
        helped = [p for caps in series.values() for pts in caps.values() for p in pts if "usage" in p["source"] or "limits" in p["source"]]
        self.assertEqual(len(helped), 16)  # 10 snapshots, 16 capability points
        self.assertTrue(all(p["bound"] for p in helped))

    def test_capacity_only_service_when_cost_unknown(self):
        capacity_only = self.offer(REGIMES[0], Supply(None, 1, True))   # 2 baskets requested, 1 available
        self.assertEqual(capacity_only["served_basis"], "capacity only")
        self.assertAlmostEqual(capacity_only["sessions_served"], 50)
        self.assertAlmostEqual(capacity_only["jobs_served"], 2.5)
        self.assertEqual(self.offer(REGIMES[0], Supply(None, 1, False))["sessions_served"], 0)
        self.assertEqual(self.offer(REGIMES[0])["served_basis"], "budget and capacity")

    def test_unknowns_and_extremes(self):
        self.assertIsNone(feasibility(Supply(None,1,True),self.work,20,2,.2)["required_fee"])
        zero = feasibility(Supply(0,0,False),self.work,20,2,.2)
        self.assertEqual(zero["max_baskets"],0)
        self.assertFalse(zero["feasible"])
        self.assertFalse(feasibility(Supply(0,10,True),self.work,1,2,0)["feasible"])
        for bad in (-1,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                Workload(1,bad,1,1)
        with self.assertRaises(ValueError):
            feasibility(self.supply,self.work,20,2,1)

    def test_affordability_dimensions(self):
        result = affordability(self.offer(REGIMES[0]),self.supply,10,"frontier",90,8)
        self.assertFalse(result["Within monthly budget"])
        self.assertFalse(result["Capability requirement"])
        self.assertTrue(result["Human session allowance"])
        self.assertFalse(result["Agent job allowance"])
        self.assertIsNone(result["Two equivalent providers"])
