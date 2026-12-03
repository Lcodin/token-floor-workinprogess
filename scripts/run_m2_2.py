"""Rebuild the M2.2 event-simulator paths. All outputs are conditional on ASSUMED inputs (config/m2_2_events.json)."""
from pathlib import Path
import csv
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from token_floor.audit import load_comparisons
from token_floor.events import ScenarioSpec
from token_floor.simulator import THRESHOLD_FEES, first_month_thresholds, load_config, month_label, run
from token_floor.structural import BASE, profile_from_row

FIELDS=["month","scenario","regime","eur_per_basket","baskets_per_subscriber","fee","sessions_served","jobs_served",
        "feasible","clipped","efficiency"]
NOT_REACHED="not reached by 2036-12"

def label(month):
    return NOT_REACHED if month is None else month_label(month)

def main(out=ROOT/"data/processed/m2_2"):
    row=next(r for r in load_comparisons() if r["id"]==BASE["profile_id"])
    profile=profile_from_row(row)
    efficiencies,ca,scenarios,note=load_config()
    out.mkdir(parents=True,exist_ok=True)
    summary={"label":"CONDITIONAL on ASSUMED inputs in config/m2_2_events.json. Illustrative scenarios, not forecasts; "
                     "no probabilities. EUR 5/10/20 are illustrative thresholds, not observed or Spotify prices. "
                     "No cost of capital is modelled.",
             "scenario_note":note,"profile_id":BASE["profile_id"],"horizon":"2026-01..2036-12 (months 0..131)",
             "workload":{"human_sessions":ca.human_sessions,"agent_jobs":ca.agent_jobs,
                         "baskets_per_session":ca.baskets_per_session,"baskets_per_job":ca.baskets_per_job},
             "thresholds_eur":list(THRESHOLD_FEES),"results":{}}
    with (out/"paths.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n")
        w.writeheader()
        for eff_name,eff in efficiencies.items():
            for name,events in scenarios.items():
                records=run(ScenarioSpec(eff,events),profile,BASE,ca)
                for rec in records:
                    for regime,o in rec.outcomes.items():
                        w.writerow(dict(month=month_label(o.month),scenario=name,regime=regime,
                            eur_per_basket="" if o.eur_per_basket is None else f"{o.eur_per_basket:.6f}",
                            baskets_per_subscriber=f"{o.baskets_per_subscriber:.6f}",fee=f"{o.fee_eur:.4f}",
                            sessions_served="" if o.sessions_served is None else f"{o.sessions_served:.4f}",
                            jobs_served="" if o.jobs_served is None else f"{o.jobs_served:.4f}",
                            feasible=int(o.feasible),clipped=";".join(o.clipped_channels),efficiency=eff_name))
                first=first_month_thresholds(records,ca)
                summary["results"].setdefault(eff_name,{})[name]={
                    "cost_feasible_first_month":{f"EUR {int(k)}":label(v) for k,v in first["cost_feasible"].items()},
                    "regime_fee_and_feasible_first_month":{r:{f"EUR {int(k)}":label(v) for k,v in d.items()}
                                                           for r,d in first["regime_fee"].items()}}
    (out/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
