"""M1.1 independent engineering proxies; all amounts nominal USD."""
import csv
import io
import json
from math import isfinite
from evidence11 import ROOT, SOURCES, member, raw, study_archive

OUT=ROOT/"data/processed/m1_1"

def write(name,rows):
    OUT.mkdir(exist_ok=True)
    with (OUT/name).open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def aws(key):
    text=raw(key).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text[text.index('"SKU"'):])))

def rate(table,usage,unit):
    matches=[r for r in table if r["usageType"]==usage and r["Unit"]==unit and
             r["TermType"]=="OnDemand" and r["Currency"]=="USD" and r["Region Code"]=="us-west-2"]
    if len(matches)!=1:
        raise ValueError(f"{usage}: expected one regional SKU, found {len(matches)}")
    return matches[0]

def proxy(hourly,throughput,utilization=1):
    if not all(isfinite(x) for x in (hourly,throughput,utilization)) or hourly<=0 or throughput<=0 or not 0<utilization<=1:
        raise ValueError("positive price, rate and valid utilization required")
    return hourly*1e6/(3600*throughput*utilization)

def huggingface():
    table=aws("aws_sep")
    z=study_archive()
    results=[]
    for path in sorted(z.namelist()):
        if "/results/sagemaker/" not in path or not path.endswith(".json"):
            continue
        r=json.loads(z.read(path))
        machine=r["Instance"]
        sku=rate(table,"USW2-Host:"+machine,"Hrs")
        h=float(sku["PricePerUnit"])
        latency=r["Latency Request ms avg"]
        concurrency=r["Virtual Users"]
        tps=r["Thorughput (tokens/second)"]
        qps=1000*concurrency/latency
        if abs(qps*50-tps)>1e-6:
            raise ValueError("unexpected upstream throughput definition")
        results.append(dict(published="2023-09-26",run_date=None,model=r["Model Id"],machine=machine,
                            gpu_count=r["Tensor parallelism degree"],precision=r["quantization"],
                            concurrency=concurrency,request_logs=r["Number of requests"],mean_latency_ms=latency,
                            p95_latency_ms=r["Latency Request ms p(95)"],output_cap=50,batch_size=None,
                            estimated_qps=qps,assumed_output_tps=tps,node_usd_h=h,
                            usd_m_requests=proxy(h,qps),usd_m_output_if_50=proxy(h,tps),
                            rate_source="aws_sep",rate_sku=sku["SKU"],bench_source="hf_2023",member=path))
    return results

MACHINES={"h200":"ml.p5en.48xlarge","h100":"ml.p5.48xlarge"}
MONTHS={key[3:]:key[3:] for key in SOURCES if key.startswith("sm_20")}
MONTHS.update({"2025-10":"oct","2026-05":"may"})
MODELS={"ix_history":"Llama3-3-70B","ix_gptoss":"gpt-oss-120b","ix_v4":None,"ix_r1":None}

def eligible(row):
    return (row["date"][:7] in MONTHS and row["hardware"] in MACHINES and
            row["isl"]==1024 and row["osl"]==1024 and row["benchmark_type"]=="single_turn" and
            not row["disagg"] and not row["is_multinode"] and row["offload_mode"]=="off" and
            row["num_prefill_gpu"]==row["num_decode_gpu"]==8 and
            row["metrics"].get("output_tput_per_gpu",0)>0)

def reference():
    hosts={m:aws("sm_"+m) for m in MONTHS.values()}
    apis={m:aws("br_"+m) for m in MONTHS.values()}
    results=[]
    coverage=[]
    for key,alias in MODELS.items():
        seen=set()
        records=json.loads(raw(key))
        for r in records:
            if not eligible(r):
                continue
            # Curve snapshots may inherit producer results. Never date a run by curve_date.
            metric=r["metrics"]
            signature=tuple((k,json.dumps(v,sort_keys=True)) for k,v in sorted(r.items())
                            if k not in ("id","curve_date","curve_workflow_run_id","curve_run_started_at"))
            if signature in seen:
                continue
            seen.add(signature)
            period=MONTHS[r["date"][:7]]
            machine=MACHINES[r["hardware"]]
            sku=rate(hosts[period],"USW2-Host:"+machine,"Hrs")
            if sku["EffectiveDate"]>r["date"] or int(sku["GPU"])!=8:
                raise ValueError("ineligible host tariff or topology")
            hourly=float(sku["PricePerUnit"])/8
            throughput=metric["output_tput_per_gpu"]
            cost=proxy(hourly,throughput)
            pin=pout=pin_sku=pout_sku=None
            if alias:
                inp,out=[rate(apis[period],f"USW2-{alias}-{direction}-tokens","1K tokens") for direction in ("input","output")]
                if max(inp["EffectiveDate"],out["EffectiveDate"])>r["date"]:
                    raise ValueError("tariff effective after producer run")
                pin,pout=[float(s["PricePerUnit"])*1000 for s in (inp,out)]
                pin_sku,pout_sku=inp["SKU"],out["SKU"]
            # Equal nominal input/output counts: bill per million generated tokens includes one million inputs.
            price=pin+pout if pin is not None else None
            results.append(dict(producer_date=r["date"],source=key,id=r["id"],run=r["run_url"],model=r["model"],
                                hardware=r["hardware"],machine_proxy=machine,gpus=8,framework=r["framework"],
                                precision=r["precision"],spec=r["spec_method"],tp=r["decode_tp"],ep=r["decode_ep"],
                                concurrency=r["conc"],input_length=r["isl"],output_length=r["osl"],batch_size=None,
                                image=r["image"],recipe=r["recipe_fingerprint"],output_tps_gpu=throughput,
                                p99_ttft_s=metric.get("p99_ttft"),median_ttft_s=metric.get("median_ttft"),
                                median_e2e_s=metric.get("median_e2el"),p99_e2e_s=metric.get("p99_e2el"),
                                rental_source="sm_"+period,rental_sku=sku["SKU"],usd_gpu_h=hourly,
                                usd_m_output_at_full_load=cost,price_source="br_"+period if alias else None,
                                input_sku=pin_sku,output_sku=pout_sku,input_usd_m=pin,output_usd_m=pout,
                                api_usd_m_output_equal_mix=price,external_price_cost_ratio=price/cost if alias else None))
        dates=[r["date"] for r in records]
        coverage.append(dict(source=key,rows=len(records),producer_dates=len(set(dates)),
                             first=min(dates),last=max(dates),reference_rows=len(seen)))
    write("benchmark_coverage.csv",coverage)
    return results

def main():
    hf=huggingface()
    ref=reference()
    write("sagemaker_experiment.csv",hf)
    write("reference_costs.csv",ref)
    for group in sorted({r["model"] for r in ref}):
        rows=[r for r in ref if r["model"]==group]
        costs=[r["usd_m_output_at_full_load"] for r in rows]
        print(group,len(rows),len({r["producer_date"] for r in rows}),min(costs),max(costs),rows[0]["api_usd_m_output_equal_mix"])
    print("HF",len(hf),min(r["usd_m_output_if_50"] for r in hf),max(r["usd_m_output_if_50"] for r in hf))
if __name__=="__main__":
    main()
