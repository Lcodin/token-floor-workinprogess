"""Derive audit tables offline from frozen M1.1 and the pinned full InferenceX feed."""
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
import sys
from collect import RAW, ROOT
from recover12 import DIGEST
sys.path.insert(0, str(ROOT/"src"))
from token_floor.audit import positive

OUT = ROOT / "data/processed/m1_2"
PRIOR = ROOT / "data/processed/m1_1"


def original(key, manifest):
    r = manifest[key]
    body = (ROOT/r["path"]).read_bytes()
    if hashlib.sha256(body).hexdigest() != r["sha256"]:
        raise ValueError(f"Original digest mismatch: {key}")
    return body


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(name, rows):
    with (OUT/name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def gpu_count(run):
    pre, dec = run["num_prefill_gpu"], run["num_decode_gpu"]
    if min(pre, dec) < 1:
        raise ValueError("Invalid physical GPU count")
    if run["disagg"]:
        return pre + dec
    if pre != dec:
        raise ValueError("Shared-engine role counts disagree")
    return dec


def prepare():
    body = (RAW/"private"/DIGEST).read_bytes()
    if hashlib.sha256(body).hexdigest() != DIGEST:
        raise ValueError("Source differs from independent audit")
    full = json.loads(body)
    prior = {r["id"]:r for r in csv_rows(PRIOR/"reference_costs.csv") if r["source"]=="ix_gptoss"}
    manifest = {r["key"]:r for r in json.loads((PRIOR/"source_manifest.json").read_text())}
    versions = {k:json.loads(original(k, manifest))["versions"] for k in ("aws_versions","bedrock_versions")}
    quotes = csv_rows(PRIOR/"compute_quotes.csv")
    dates, tail, packing = Counter(), [], []
    for run in full:
        if (run["hardware"] not in ("h100","h200") or run["disagg"] or run["is_multinode"]
                or run["offload_mode"]!="off" or (run["isl"], run["osl"])!=(1024,1024)
                or run["benchmark_type"]!="single_turn" or run["model"]!="gptoss120b"):
            continue
        n = gpu_count(run)
        met = run["metrics"]
        day = run["date"]
        throughput = met.get("output_tput_per_gpu")
        if n == 8:
            dates[day,"candidate"] += 1
            if not throughput:
                dates[day,"missing_output"] += 1
                continue
            rec = prior.pop(str(run["id"]))
            utc = datetime.fromisoformat(run["curve_run_started_at"]).date().isoformat()
            if rec["run"]!=run["run_url"] or float(rec["output_tps_gpu"])!=throughput:
                raise ValueError("Full-history/cached producer mismatch")
            flags = {}
            for field, ix in (("rental_source","aws_versions"),("price_source","bedrock_versions")):
                url = manifest[rec[field]]["url"]
                version = url.split("/")[-3]
                v = versions[ix][version]
                begin, end = v["versionEffectiveBeginDate"][:10], v["versionEffectiveEndDate"][:10]
                if not begin <= day < (end or "9999"):
                    raise ValueError("Price interval excludes producer date")
                flags[field + "_covers_workflow_start"] = begin <= utc < (end or "9999")
            tail.append(dict(id=rec["id"],run=rec["run"],workflow_start_utc=run["curve_run_started_at"],
                             p99_ttft_s=positive(met["p99_ttft"],"ttft"),
                             p99_e2e_s=positive(met["p99_e2el"],"e2e"),p99_tpot_s=positive(met["p99_tpot"],"tpot"),
                             input_tps_gpu=met.get("input_tput_per_gpu"),**flags))
            dates[day,"recovered"] += 1
        if n in (1,2,4,8) and throughput:
            host = "ml.p5en.48xlarge" if run["hardware"]=="h200" else "ml.p5.48xlarge"
            same_month = [r for r in quotes if r["machine"]==host and r["date"][:7]==day[:7] and r["source"].startswith("sm_")]
            if len(same_month)!=1 or int(same_month[0]["gpus"])!=8:
                raise ValueError("Missing or ambiguous same-month node quote")
            quote = same_month[0]
            packing.append(dict(id=run["id"],run=run["run_url"],producer_date=day,hardware=run["hardware"],
                                framework=run["framework"],precision=run["precision"],gpus_per_replica=n,
                                assumed_replicas=8//n,concurrency_per_replica=run["conc"],p99_ttft_s=met.get("p99_ttft"),
                                p99_e2e_s=met.get("p99_e2el"),output_tps_gpu=throughput,rental_source=quote["source"],
                                sku=quote["sku"],node_usd_hour=quote["price"],
                                cost_usd_m_output=float(quote["price"])*1e6/(8*3600*positive(throughput,"throughput"))))
    if prior:
        raise ValueError("Missing full-history measurements")
    OUT.mkdir(exist_ok=True)
    write_csv("gpt_oss_tail.csv", sorted(tail,key=lambda r:int(r["id"])))
    write_csv("parallelism_sensitivity.csv", packing)
    write_csv("exclusions_by_date.csv", [dict(producer_date=d,candidates=dates[d,"candidate"],
              missing_output_tps=dates[d,"missing_output"],included=dates[d,"recovered"]) for d in sorted({d for d,_ in dates})])

if __name__=="__main__":
    prepare()
