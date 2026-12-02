"""Reproduce the fixed gate from committed cost maps and source attestations."""
import csv
import hashlib
import json
import sys
from datetime import date
from math import log
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from token_floor.mathops import task_price, implied_per_dollar, forecasts, decomposition

RAW=ROOT/"data/raw"
OUT=ROOT/"data/processed"
DESIGN=json.loads((ROOT/"config/design.json").read_text())

def export(name,rows):
    with (OUT/name).open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def panel():
    manifest={r["key"]:r for r in json.loads((RAW/"manifest-20261202T153642924865Z.json").read_text())}
    rows=[]
    for idx in json.loads((RAW/"weekly-index.json").read_text()):
        day=idx["asof"]
        if idx["committed"][:10]>day:
            raise ValueError("future source revision")
        source=manifest["map-"+idx["sha"]]
        data=(ROOT/source["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=source["sha256"]:
            raise ValueError("cost map digest mismatch")
        mapping=json.loads(data)
        key=next(k for k in ("deepseek/deepseek-chat","deepseek-chat") if k in mapping and mapping[k]["litellm_provider"]=="deepseek")
        rates=mapping[key]
        pin,pout,hit=[round(rates[k]*1e6,9) for k in ("input_cost_per_token","output_cost_per_token","cache_read_input_token_cost")]
        # Historical provider USD tables, double-checked against the direct-provider map.
        initial=day<"2025-02-08"
        if (pin,pout,hit)!=((.14,.28,.014) if initial else (.27,1.10,.07)):
            raise ValueError("provider and cost map disagree; review required")
        notice="launch" if day<"2025-01-03" else "tariff-capture"
        if not initial:
            notice="post-20250209180613" if day<"2025-02-26" else "post-20250226111135"
        p=task_price(pin,pout,DESIGN["input_tokens"],DESIGN["output_tokens"])
        rows.append(dict(date=day,input_usd_m=pin,output_usd_m=pout,cache_hit_usd_m=hit,
                         reasoning_usd_m=None,P_usd_m_requests=round(p,8),H=None,R=None,C=None,W=None,
                         served_requests=None,source_key=notice,map_key=key,commit=idx["sha"],
                         committed=idx["committed"],url=source["url"],sha256=source["sha256"]))
    return rows

def analyze():
    rows=panel()
    export("panel.csv",rows)
    dates=[date.fromisoformat(r["date"]) for r in rows]
    prices=[r["P_usd_m_requests"] for r in rows]
    predictions=list(forecasts(dates,prices,DESIGN["minimum_training_dates"]))
    export("baselines.csv",predictions)
    sensitivity=[]
    for n in [DESIGN["input_tokens"],*DESIGN["other_mix_inputs"]]:
        for m in DESIGN["gross_margins"]:
            for row in [rows[0],rows[-1]]:
                p=task_price(row["input_usd_m"],row["output_usd_m"],n,DESIGN["output_tokens"])
                sensitivity.append(dict(date=row["date"],input_tokens=n,output_tokens=DESIGN["output_tokens"],
                                        assumed_margin=m,P=p,implied_R_per_H=implied_per_dollar(p,m),
                                        implied_W=1/(1-m)))
    export("sensitivity.csv",sensitivity)
    triples=[(r["P_usd_m_requests"],r["H"],r["R"],"independent") for r in rows]
    errors=[result[1] for before,after in zip(triples,triples[1:]) if (result:=decomposition(before,after))]
    result=dict(n=len(rows),complete=sum(h is not None and r is not None for _,h,r,_ in triples),
                reconciled_pairs=len(errors),max_abs_error=max(map(abs,errors),default=None),
                delta_log_price=log(prices[-1]/prices[0]),forecast_count=len(predictions),
                log_MAE={k:mean(abs(f[k]-f["actual"]) for f in predictions) for k in ("persistence","trend")})
    (OUT/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
if __name__=="__main__":
    analyze()
