import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from token_floor.structural import BASE,Profile,evaluate,compare
from token_floor.households import subscription
from token_floor.market import demand

# Synthetic unit fixture only.
P=Profile("fixture","fixture",1024,1024,32,8,1000,None,.2,8)
class Structural(unittest.TestCase):
    def test_unit_accounting(self):
        r=evaluate(P,dict(installed_gpus=8,pipeline_nodes=0,inference_share=1,hardware_availability=1,power_share=1,planned_load=1,serving_efficiency=1,rental_usd_gpu_hour=3.6))
        self.assertAlmostEqual(r["capacity"],8*30*24*3.6)
        self.assertAlmostEqual(r["sustainable"],1+BASE["variable_usd_m"])
        self.assertEqual(r["marginal"],BASE["variable_usd_m"])
    def test_equilibrium(self):
        for d,regime in [(1e7,"Scarcity"),(1,"Abundance")]:
            r=evaluate(P,dict(demand_m=d))
            self.assertEqual(r["regime"],regime)
            self.assertAlmostEqual(r["served"],demand(r["equilibrium"],r["demand_scale"],BASE["anchor_price"],BASE["elasticity"]))
            self.assertAlmostEqual(r["premium"]*r["spare"],0,places=6)
        self.assertAlmostEqual(demand(2,100,1,2),25)
    def test_rationing(self):
        r=evaluate(P,dict(demand_m=1e7,subsidy=.5))
        self.assertGreater(r["rationed"],0)
        self.assertEqual(r["commercial_served"],r["capacity"])
    def test_energy_and_shocks(self):
        r=evaluate(P)
        self.assertEqual(r["sustainable"],evaluate(P,shocks={"energy_shock":3})["sustainable"])
        self.assertEqual(r["sustainable"],evaluate(P,shocks={"gpu_tariff":1})["sustainable"])
        o=evaluate(P,dict(basis="Owned"))
        self.assertGreater(evaluate(P,dict(basis="Owned"),{"energy_shock":1})["marginal"],o["marginal"])
        self.assertGreater(evaluate(P,dict(basis="Owned"),{"gpu_tariff":1})["sustainable"],o["sustainable"])
        self.assertLess(evaluate(P,shocks={"grid_delay":30})["capacity"],r["capacity"])
        self.assertLess(evaluate(P,shocks={"export_loss":.5})["capacity"],r["capacity"])
    def test_extremes(self):
        for cfg in [dict(hardware_availability=0),dict(installed_gpus=0,pipeline_nodes=0)]:
            r=evaluate(P,cfg)
            self.assertEqual(r["served"],0)
            self.assertIsNone(r["equilibrium"])
        self.assertEqual(evaluate(P,dict(demand_m=0))["served"],0)
        for v in [math.nan,math.inf,-1]:
            with self.assertRaises(ValueError):evaluate(P,dict(elasticity=v))
    def test_slo_and_prompt_ceiling(self):
        self.assertEqual(evaluate(P,slo=(.1,10))["capacity"],0)
        self.assertIsNone(evaluate(P,slo=(.1,10))["sustainable"])
        self.assertAlmostEqual(evaluate(replace(P,input_tps=500))["rate"]*2,evaluate(P)["rate"])
    def test_subscription(self):
        s=subscription(10,1,5,.25,2,.2,3)
        self.assertEqual(s["usage"],2)
        self.assertEqual(s["max_cost"],3)
        self.assertTrue(s["meets_margin"])
        self.assertIsNone(subscription(5,0,0,.2,1,.2,1)["max_cost"])
    def test_reproducibility(self):
        self.assertEqual(compare(P,BASE,(1,10)),compare(P,BASE,(1,10)))
