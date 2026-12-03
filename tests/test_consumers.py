import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from build_consumer import build
from token_floor.consumer_history import PANEL, access_price, bundle, diffusion, read_panel
from token_floor.households import REGIMES, Supply, Workload, affordability, commercial, feasibility


class Panel(unittest.TestCase):
    def test_build_and_traceability(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(out=Path(tmp))
            for path in [ *PANEL.glob("*.csv"), PANEL / "metrics.json"]:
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
