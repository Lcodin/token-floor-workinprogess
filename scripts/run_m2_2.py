"""Rebuild the M2.2 event-simulator paths and sensitivity table. All outputs are conditional on ASSUMED inputs
(config/m2_2_events.json). Two cost bases are always run: Rental (on-demand list price) and Owned (amortized)."""
from dataclasses import replace
from pathlib import Path
import csv
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from token_floor.audit import load_comparisons
from token_floor.events import EfficiencyPath, ScenarioSpec
from token_floor.simulator import THRESHOLD_FEES, first_month_thresholds, load_config, month_label, run
from token_floor.structural import BASE, profile_from_row

BASES=("Rental","Owned")
FIELDS=["month","basis","scenario","regime","eur_per_basket","baskets_per_subscriber","fee","sessions_served","jobs_served",
        "feasible","clipped","efficiency"]
SENS_FIELDS=["basis","parameter","value","provenance","fee_eur","first_reached","feasible_every_month_from"]
NOT_REACHED="not reached by 2036-12"
NEVER="never (infeasible in 2036-12)"
REGIME_FEE_NOTE=("Regime fee columns describe the assumed regimes, not cost feasibility. Under the default reference_cost "
                 "(EUR 5) and pass_through (0.5) the competitive pass-through fee cannot fall below "
                 "20 - 0.5*5*workload baskets = EUR 15 (EUR 5 and EUR 10 are unreachable by construction). At 2026-01 "
                 "under Rental pass-through gives EUR 18.16 against the assumed EUR 20 anchor (the observed flagship series is in USD).")
BASIS_NOTE_TEMPLATE=("Rental = on-demand list price 7.912 USD/GPU-h (provenance: on-demand list price; embeds lessor financing, "
            "utilisation risk and margin; energy_shock has no effect under Rental). Owned = amortized purchase plus facility "
            "and electricity at capital_rate 0 unless stated. Demand surge changes only market fields, so in consumer outputs "
            "it equals No events. Residual capacity is assumed sold at sustainable cost (planned load 75% vs subscriber "
            "fill {fill0:.1%} of capacity in 2026-01 falling to {fill1:.1%} by 2036-12 at 30%/yr).")

def label(month):
    return NOT_REACHED if month is None else month_label(month)

def every_label(month):
    return NEVER if month is None else month_label(month)

def spell_labels(spells):
    return [f"{month_label(a)}..{month_label(b)}" for a,b in spells]

def describe(r):
    return {"first_reached":label(r["first_reached"]),
            "last_infeasible_month":None if r["last_infeasible_month"] is None else month_label(r["last_infeasible_month"]),
            "infeasible_spells_after_first_reached":spell_labels(r["infeasible_spells"]),
            "feasible_every_month_from":every_label(r["feasible_every_month_from"])}

def sensitivity_cases(ca):
    """(parameter, value, provenance, ConsumerAssumptions, cfg changes, annual gain, bases). No events throughout."""
    g=.3
    rows=[("reference",None,"ASSUMED",ca,{},g,BASES)]
    for v in (.2,.4,.5):
        rows.append(("baseline efficiency g",v,"ASSUMED",ca,{},v,BASES))
    for v in (.1,.3,.4):
        rows.append(("margin",v,"ASSUMED",replace(ca,margin=v),{},g,BASES))
    for v in (1.,3.):
        rows.append(("overhead EUR",v,"ASSUMED",replace(ca,overhead=v),{},g,BASES))
    for v in (.85,.95):
        rows.append(("EUR per USD",v,"ASSUMED",replace(ca,eur_per_usd=v),{},g,BASES))
    for v in (200000,500000,1000000):
        rows.append(("subscribers",v,"ASSUMED fleet-per-subscriber ratio",replace(ca,subscribers=v),{},g,BASES))
    for v in (.25,.5):
        rows.append(("workload_rebound",v,"ASSUMED",replace(ca,workload_rebound=v),{},g,BASES))
    for v in (.06,.08,.10,.13):
        rows.append(("capital_rate (Owned only)",v,"ASSUMED",ca,{"capital_rate":v},g,("Owned",)))
    return rows

def sensitivity_rows(profile,ca):
    out=[]
    for parameter,value,prov,assumptions,changes,g,bases in sensitivity_cases(ca):
        for basis in bases:
            cfg={**BASE,"basis":basis,**changes}
            recs=run(ScenarioSpec(EfficiencyPath("historical trend",g)),profile,cfg,assumptions,regimes=("Sticky pricing",))
            first=first_month_thresholds(recs,assumptions)["cost_feasible"]
            for fee in THRESHOLD_FEES:
                out.append(dict(basis=basis,parameter=parameter,value="" if value is None else value,provenance=prov,
                                fee_eur=int(fee),first_reached=label(first[fee]["first_reached"]),
                                feasible_every_month_from=every_label(first[fee]["feasible_every_month_from"])))
    return out

def main(out=ROOT/"data/processed/m2_2"):
    row=next(r for r in load_comparisons() if r["id"]==BASE["profile_id"])
    profile=profile_from_row(row)
    efficiencies,ca,scenarios,note=load_config()
    out.mkdir(parents=True,exist_ok=True)
    ref=run(ScenarioSpec(EfficiencyPath("historical trend",.3)),profile,BASE,ca,regimes=("Sticky pricing",))
    fill=lambda r:r.workload.baskets/r.supply.baskets_per_subscriber
    BASIS_NOTE=BASIS_NOTE_TEMPLATE.format(fill0=fill(ref[0]),fill1=fill(ref[-1]))
    summary={"label":"CONDITIONAL on ASSUMED inputs in config/m2_2_events.json. Illustrative scenarios, not forecasts; "
                     "no probabilities. EUR 5/10/20 are illustrative thresholds, not observed or Spotify prices. "
                     "capital_rate and residual_fraction are 0 unless stated (ASSUMED).",
             "scenario_note":note,"basis_note":BASIS_NOTE,"regime_fee_note":REGIME_FEE_NOTE,
             "profile_id":BASE["profile_id"],"horizon":"2026-01..2036-12 (months 0..131)",
             "workload":{"human_sessions":ca.human_sessions,"agent_jobs":ca.agent_jobs,
                         "baskets_per_session":ca.baskets_per_session,"baskets_per_job":ca.baskets_per_job,
                         "workload_rebound":ca.workload_rebound},
             "thresholds_eur":list(THRESHOLD_FEES),"results":{},
             "rental_discount_workload_check":{
                 "note":"ASSUMED workload_rebound 0.5. Work per subscriber scales with the square root of the "
                        "serving-speed multiplier. A rental discount alone does not increase work. Compare with "
                        "the same basis, efficiency and scenario in results (default workload_rebound 0).",
                 "workload_rebound":0.5,"cost_feasible":{}}}
    rebound_ca=replace(ca,workload_rebound=summary["rental_discount_workload_check"]["workload_rebound"])
    with (out/"paths.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n")
        w.writeheader()
        for basis in BASES:
            cfg={**BASE,"basis":basis}
            for eff_name,eff in efficiencies.items():
                for name,events in scenarios.items():
                    records=run(ScenarioSpec(eff,events),profile,cfg,ca)
                    for rec in records:
                        for regime,o in rec.outcomes.items():
                            w.writerow(dict(month=month_label(o.month),basis=basis,scenario=name,regime=regime,
                                eur_per_basket="" if o.eur_per_basket is None else f"{o.eur_per_basket:.6f}",
                                baskets_per_subscriber=f"{o.baskets_per_subscriber:.6f}",fee=f"{o.fee_eur:.4f}",
                                sessions_served="" if o.sessions_served is None else f"{o.sessions_served:.4f}",
                                jobs_served="" if o.jobs_served is None else f"{o.jobs_served:.4f}",
                                feasible=int(o.feasible),clipped=";".join(o.clipped_channels),efficiency=eff_name))
                    first=first_month_thresholds(records,ca)
                    summary["results"].setdefault(basis,{}).setdefault(eff_name,{})[name]={
                        "cost_feasible":{f"EUR {int(k)}":describe(v) for k,v in first["cost_feasible"].items()},
                        "regime_fee_and_feasible":{r:{f"EUR {int(k)}":describe(v) for k,v in d.items()}
                                                   for r,d in first["regime_fee"].items()}}
                    if not events or any("rental_discount" in event.severity for event in events):
                        rebound_records=run(ScenarioSpec(eff,events),profile,cfg,rebound_ca,regimes=("Sticky pricing",))
                        limits=first_month_thresholds(rebound_records,rebound_ca)["cost_feasible"]
                        check=summary["rental_discount_workload_check"]["cost_feasible"]
                        check.setdefault(basis,{}).setdefault(eff_name,{})[name]={
                            f"EUR {int(k)}":describe(v) for k,v in limits.items()}
    (out/"summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    with (out/"sensitivity.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=SENS_FIELDS,lineterminator="\n")
        w.writeheader()
        w.writerows(sensitivity_rows(profile,ca))

if __name__=="__main__":
    main()
