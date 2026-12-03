"""Rebuild deterministic scenario results from the frozen baseline."""
from pathlib import Path
import csv
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from token_floor.audit import load_comparisons
from token_floor.structural import BASE, compare, profile_from_row

def main():
    row=next(r for r in load_comparisons() if r["id"]==BASE["profile_id"])
    path=ROOT/"data/processed/m2/scenarios.csv"
    path.parent.mkdir(parents=True,exist_ok=True)
    fields=["regime","sustainable","marginal","clearing","equilibrium","premium","capacity","served","spare","rationed"]
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=["scenario",*fields],lineterminator="\n")
        writer.writeheader()
        for name,result in compare(profile_from_row(row),BASE,(1.,10.)).items():
            writer.writerow(dict(scenario=name,**{k:result[k] for k in fields}))
if __name__=="__main__":
    main()
