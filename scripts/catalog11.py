"""Normalize source-linked prices and compute quotes without resampling dates."""
import csv
import io
import json
from pathlib import Path
from analyze11 import MONTHS, MACHINES, MODELS, OUT, aws, rate, write
from evidence11 import ROOT,RAW,SOURCES,raw

def catalog():
    sources=SOURCES.copy()
    for prefix in ("context","post"):
        for r in json.loads(sorted(RAW.glob(prefix+"-*.json"))[0].read_text()):
            sources[r["key"]]=r
    tariffs=list(csv.DictReader((ROOT/"config/m1_1_tariff_transcriptions.csv").open(encoding="utf-8")))
    quotes=[]
    months=sorted(MONTHS.items())
    for month,suffix in months:
        key="br_"+suffix
        table=aws(key)
        for stem in ("Llama3-3-70B","gpt-oss-120b"):
            for service,ending in (("standard",""),("batch","-batch")):
                inp,out=[rate(table,f"USW2-{stem}-{direction}-tokens{ending}","1K tokens") for direction in ("input","output")]
                tariffs.append(dict(source=key,date=inp["EffectiveDate"],date_role="AWS price-file effective date",provider="Amazon Bedrock",
                                    model_or_tier=inp["Model"],service=service,event="tariff observation",context="us-west-2 "+inp["SKU"]+"/"+out["SKU"],
                                    input=float(inp["PricePerUnit"])*1000,output=float(out["PricePerUnit"])*1000,
                                    cache_read=None,write_5m=None,write_1h=None,combined=None))
    for row in tariffs:
        source=sources[row["source"]]
        row.update(classification="OBSERVED",url=source["url"],sha256=source["sha256"])
    write("api_tariffs.csv",sorted(tariffs,key=lambda r:r["date"]))
    for key in ["aws_sep"]+["sm_"+suffix for _,suffix in months]:
        machines=["ml.g5.2xlarge","ml.g5.12xlarge","ml.g5.48xlarge","ml.p4d.24xlarge"] if key=="aws_sep" else MACHINES.values()
        table=aws(key)
        for machine in machines:
            r=rate(table,"USW2-Host:"+machine,"Hrs")
            quotes.append(dict(source=key,date=r["EffectiveDate"],machine=machine,gpus=int(r["GPU"]),
                               region="us-west-2",basis="advertised SageMaker hosting USD/node-hour",
                               price=float(r["PricePerUnit"]),sku=r["SKU"]))
    for name,count,price in [("A100 40GB",8,8.8),("H100 SXM 80GB",8,20.72),("H100 PCIe 80GB",1,1.99)]:
        quotes.append(dict(source="lambda_capture",date="2023-09-09",machine=name,gpus=count,region=None,
                           basis="archived on-demand USD/node-hour",price=price,sku=None))
    quotes.append(dict(source="ornn",date="2026-12-01",machine="H100 SXM",gpus=None,region=None,
                       basis="published transaction index USD/GPU-hour",price=2.87,sku=None))
    for key in ("poc_h100","poc_h200","poc_b200","poc_b300","poc_mi300"):
        for r in csv.DictReader(io.StringIO(raw(key).decode())):
            quotes.append(dict(source=key,date=r["day"],machine=key[4:],gpus=None,region=None,
                               basis=r["pricing_type"]+" listing median USD/GPU-hour",price=r["usd_per_gpu_hr"],sku=None))
    for q in quotes:
        source=sources[q["source"]]
        q.update(classification="OBSERVED",url=source["url"],sha256=source["sha256"])
    write("compute_quotes.csv",quotes)
    manifest=[dict(key=k,**{a:b for a,b in r.items() if a!="key"}) for k,r in sorted(sources.items())
              if k in SOURCES or k in {t["source"] for t in tariffs}]
    (OUT/"source_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(len(tariffs),"tariff rows",len(quotes),"quote rows",len(manifest),"sources")
if __name__=="__main__":
    catalog()
