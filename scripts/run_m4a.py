"""Run the M4a capex pattern check and write data/processed/m4a/capex_validation.json (deterministic, ~1.5 minutes).

    python scripts/run_m4a.py

Input: data/processed/m4a/capex_quarterly.csv (python scripts/build_m4a_capex.py). The export (scripts/export_m3.py)
reads the JSON written here; tests/test_m4a.py recomputes the pattern check and compares.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor import sd_validation as v

OUT = ROOT / "data/processed/m4a/capex_validation.json"


def main():
    panel = v.load_panel()
    record = v.pattern_check(panel)
    record["identification"] = v.identification(panel)
    record["alternatives"] = v.alternatives(panel, record)
    record["panel_quarters"] = [r["quarter"] for r in panel]
    OUT.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    h = record["holdout"]
    print("verdict", record["verdict"], "criteria", record["criteria"])
    print("holdout MAPE sd %.3f persistence %.3f trend %.3f" % (h["sd"]["mape"], h["persistence"]["mape"], h["trend"]["mape"]))


if __name__ == "__main__":
    main()
