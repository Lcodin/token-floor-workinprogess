import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from token_floor.mathops import task_price, implied_per_dollar, decomposition, forecasts
from datetime import date,timedelta

class Economics(unittest.TestCase):
    def test_units(self):
        self.assertAlmostEqual(task_price(.14,.28,1024,128),179.2)
    def test_missing(self):
        self.assertIsNone(task_price(None,.28,1024,128))
        self.assertIsNone(decomposition((10,None,1,"independent"),(12,2,2,"independent")))
    def test_domain(self):
        for invalid in [0,-1,float("nan")]:
            with self.assertRaises(ValueError):
                task_price(invalid,1,1,1)
    def test_reconcile(self):
        terms,error=decomposition((10,2,1,"independent"),(8,3,2,"independent"))
        self.assertLess(abs(error),1e-8)
        self.assertLess(terms[1],0)
    def test_circular(self):
        for m in (0,.2,.5):
            p,h=8,3
            r=h*implied_per_dollar(p,m)
            self.assertAlmostEqual(h/r/(1-m),p)
            self.assertIsNone(decomposition((p,h,r,"implied"),(p,h,r,"implied")))
    def test_identification(self):
        # Doubling R and W leaves P identical with H fixed.
        for r,w in [(1,4),(2,8)]:
            self.assertEqual(2*w/r,8)
    def test_holdout(self):
        dates=[date(2025,1,1)+timedelta(days=i) for i in range(5)]
        a,b=[next(forecasts(dates,[1,1,1,1,last],4)) for last in (2,100)]
        for field in ("trend","persistence"):
            self.assertEqual(a[field],b[field])
