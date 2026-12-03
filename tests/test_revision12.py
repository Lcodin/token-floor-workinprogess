import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"scripts")]
from token_floor.audit import load_comparisons, select_comparisons, comparison_summary, positive
from revise12 import gpu_count
from recover12 import DIGEST
from analyze11 import proxy

class TailRevision(unittest.TestCase):
    def test_exact_audit_reproduction(self):
        rows = load_comparisons()
        self.assertEqual(len(rows), 651)
        self.assertEqual(len({r["id"] for r in rows}),651)
        self.assertEqual(comparison_summary(rows)["workflows"],63)
        self.assertEqual(comparison_summary(rows)["tariff_pairs"],1)
        for limits,count,low in [((None,None),651,2.0880838185595176),((.25,10),335,5.400739876132384),((1,10),599,2.0880838185595176)]:
            s=comparison_summary(select_comparisons(rows,*limits))
            self.assertEqual(s["count"],count)
            self.assertAlmostEqual(s["min_cost"],low)
            self.assertAlmostEqual(s["max_cost"],28.737810778989633)
        self.assertIsNone(comparison_summary(select_comparisons(rows,.00001,.001))["min_cost"])

    def test_missing_and_invalid_constraints(self):
        row={"p99_ttft_s":None,"p99_e2e_s":1}
        self.assertEqual(select_comparisons([row],1,2),[])
        self.assertEqual(select_comparisons([row],None,1),[row])
        for x in [float("inf"),float("nan"),-1,0]:
            with self.assertRaises(ValueError):
                positive(x,"test")
            with self.assertRaises(ValueError):
                proxy(x,1000)
            with self.assertRaises(ValueError):
                proxy(3.6,x)

    def test_gpus_are_physical(self):
        r=dict(disagg=False,num_prefill_gpu=8,num_decode_gpu=8)
        self.assertEqual(gpu_count(r),8)
        self.assertEqual(gpu_count(dict(r,disagg=True)),16)
        with self.assertRaises(ValueError):
            gpu_count(dict(r,num_decode_gpu=4))

    def test_reported_endpoint_to_retail_cost(self):
        r=next(r for r in load_comparisons() if r["id"]=="95297")
        self.assertAlmostEqual(r["output_tps_gpu"],1052.5333122374052)
        self.assertAlmostEqual(r["p99_ttft_s"],.6182964537432417)
        self.assertAlmostEqual(r["usd_m_output_at_full_load"],63.296*1e6/(3600*8*1052.5333122374052))
        self.assertAlmostEqual(r["api_usd_m_output_equal_mix"],.75)

    def test_full_source_to_derived_rows_when_available(self):
        cache=ROOT/"data/raw/private"/DIGEST
        if not cache.exists():
            self.skipTest("Frozen upstream response is retained privately; endpoint fixture remains testable.")
        body=cache.read_bytes()
        self.assertEqual(hashlib.sha256(body).hexdigest(),DIGEST)
        raw={str(r["id"]):r for r in json.loads(body)}
        for r in load_comparisons():
            original=raw[r["id"]]
            self.assertEqual(r["run"],original["run_url"])
            self.assertEqual(r["p99_e2e_s"],original["metrics"]["p99_e2el"])
            self.assertEqual(r["p99_ttft_s"],original["metrics"]["p99_ttft"])
            self.assertAlmostEqual(r["usd_m_output_at_full_load"],r["usd_gpu_h"]*1e6/(3600*original["metrics"]["output_tput_per_gpu"]))

    def test_exclusion_and_calendar_boundary_counts(self):
        with (ROOT/"data/processed/m1_2/exclusions_by_date.csv").open() as stream:
            exclusions=list(csv.DictReader(stream))
        self.assertEqual(sum(int(r["missing_output_tps"]) for r in exclusions),227)
        self.assertEqual(sum(int(r["candidates"]) for r in exclusions),878)
        self.assertEqual(sum(r["price_source_covers_workflow_start"]=="False" for r in load_comparisons()),19)
