"""Extract published comparison runs; the gate's R column deliberately stays empty."""
import json
import re
from analyze import RAW,ROOT,export

records=json.loads(next(RAW.glob("supplement-*.json")).read_text())
source=next(r for r in records if "benchmark_dsv3%2FREADME.md" in r["url"])
table=(ROOT/source["path"]).read_text(encoding="utf-8").split("## DeepSeek V3 on 8xH200 (single-node)")[1].split("## DeepSeek V3 on 2x8")[0]
rows=[]
for precision,section in re.findall(r"### (BF16|FP8)\s+(.*?)(?=### |\Z)",table,re.S):
    for line in section.splitlines():
        fields=[s.strip().replace(",","") for s in line.strip("|").split("|")]
        if len(fields)!=7 or not fields[0].isdigit():
            continue
        rate,n,e2e,ttft,tpot,itl,tps=map(float,fields)
        rows.append(dict(precision=precision,gpus=8,target_rps=rate,prompts=int(n),input_len=1024,output_len=1024,
                         median_e2e_ms=e2e,median_ttft_ms=ttft,median_tpot_ms=tpot,median_itl_ms=itl,
                         node_output_tokens_sec=tps,million_output_tokens_gpu_hour=tps*3600/8/1e6,
                         run_date=None,source_url=source["url"],sha256=source["sha256"]))
if len(rows)!=8:
    raise ValueError("unexpected published table")
export("excluded_benchmarks.csv",rows)
