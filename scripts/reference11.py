"""Fixed-recipe-family diagnostics and price-only temporal baselines."""
from collections import Counter
import csv
from math import log
from statistics import median
from datetime import date
from analyze11 import OUT,write,ROOT
import sys
sys.path.insert(0,str(ROOT/"src"))
from token_floor.mathops import forecasts

def main():
    rows=list(csv.DictReader((OUT/"reference_costs.csv").open()))
    examples=[]
    for model in ("llama70b","gptoss120b"):
        obs=[r for r in rows if r["model"]==model]
        def family(r):
            return tuple(r[k] for k in ("hardware","framework","precision","spec","tp","ep","concurrency"))
        counts=Counter(map(family,obs))
        selected=min(counts,key=lambda k:(-counts[k],k))
        selected_rows=[r for r in obs if family(r)==selected]
        by_date={}
        for r in selected_rows:
            by_date.setdefault(r["producer_date"],[]).append(r)
        days=sorted(by_date)
        values=[median(float(r['usd_m_output_at_full_load']) for r in by_date[d]) for d in days]
        price=[float(by_date[d][0]['api_usd_m_output_equal_mix']) for d in days]
        baseline=list(forecasts([date.fromisoformat(d) for d in days],price,4))
        for d,c,p in zip(days,values,price):
            examples.append(dict(model=model,date=d,settings="/".join(selected),n=len(by_date[d]),reference_C=c,posted_P=p,
                                 external_ratio=p/c))
        print(model,selected,len(days),values[0],values[-1],days[0],days[-1],len(baseline),
              {k:sum(abs(r[k]-r["actual"]) for r in baseline)/len(baseline) for k in ("persistence","trend")} if baseline else {})
    write("fixed_settings.csv",examples)
if __name__=="__main__":
    main()
