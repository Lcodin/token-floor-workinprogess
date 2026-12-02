import unittest
from pathlib import Path
import sys
import json
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from analyze import RAW, ROOT, panel

class FrozenEvidence(unittest.TestCase):
    def test_weekly_gate(self):
        rows=panel()
        self.assertEqual(len(set(r["date"] for r in rows)),13)
        self.assertEqual([r["P_usd_m_requests"] for r in rows],[179.2]*6+[417.28]*7)
        self.assertTrue(all(r[k] is None for r in rows for k in ("H","R","C","W")))
    def test_provenance(self):
        records=[]
        for prefix in ("manifest","supplement","context","post"):
            records.extend(json.loads(next(RAW.glob(prefix+"-*.json")).read_text()))
        keys={r["key"] for r in records if r["sha256"]}
        for row in panel():
            self.assertIn(row["source_key"],keys)
        for r in records:
            if r.get("path") and (ROOT/r["path"]).exists():
                self.assertEqual(hashlib.sha256((ROOT/r["path"]).read_bytes()).hexdigest(),r["sha256"])
