import csv
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from analyze11 import OUT,proxy,eligible

def records(name):
    with (OUT/name).open(encoding="utf-8",newline="") as stream:
        return list(csv.DictReader(stream))

class Recovery(unittest.TestCase):
    def test_units_and_utilization(self):
        self.assertAlmostEqual(proxy(3.6,1000),1)
        self.assertAlmostEqual(proxy(3.6,1000,.5),2)
        with self.assertRaises(ValueError):
            proxy(3.6,0)
    def test_exclude_incompatible(self):
        row=dict(date="2025-10-01",hardware="h200",isl=1024,osl=1024,benchmark_type="single_turn",
                 disagg=False,is_multinode=False,offload_mode="off",num_prefill_gpu=8,num_decode_gpu=8,
                 metrics={"output_tput_per_gpu":10})
        self.assertTrue(eligible(row))
        for changes in ({"osl":128},{"num_decode_gpu":4},{"metrics":{"tput_per_gpu":10}},{"disagg":True}):
            self.assertFalse(eligible(dict(row,**changes)))
    def test_independent_cost_and_tariff_units(self):
        rows=records("reference_costs.csv")
        self.assertEqual(len(rows),1319)
        self.assertEqual(sum(bool(r["price_source"]) for r in rows),852)
        for r in rows:
            c=proxy(float(r["usd_gpu_h"]),float(r["output_tps_gpu"]))
            self.assertAlmostEqual(c,float(r["usd_m_output_at_full_load"]))
            if r["price_source"]:
                p=float(r["input_usd_m"])+float(r["output_usd_m"])
                self.assertAlmostEqual(p/c,float(r["external_price_cost_ratio"]))
            else:
                self.assertEqual(r["external_price_cost_ratio"],"")
    def test_sagemaker_rate_reconstruction(self):
        rows=records("sagemaker_experiment.csv")
        self.assertEqual(len(rows),60)
        for r in rows:
            self.assertAlmostEqual(float(r["estimated_qps"]),1000*int(r["concurrency"])/float(r["mean_latency_ms"]))
            self.assertAlmostEqual(float(r["usd_m_requests"]),50*float(r["usd_m_output_if_50"]))
            self.assertFalse(r["run_date"])
    def test_sources_and_missingness(self):
        sources={s["key"]:s for s in json.loads((OUT/"source_manifest.json").read_text())}
        for name in ("api_tariffs.csv","compute_quotes.csv"):
            for r in records(name):
                self.assertEqual(r["sha256"],sources[r["source"]]["sha256"])
                self.assertEqual(r["url"],sources[r["source"]]["url"])
        rows=records("api_tariffs.csv")
        self.assertTrue(all(not r["input"] and not r["output"] for r in rows if r["combined"]))
        self.assertEqual(len(rows),72)
        self.assertTrue(any(r["service"]=="batch" and r["cache_read"] for r in rows))
