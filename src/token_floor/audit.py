"""Frozen eight-way GPT OSS rental comparisons with full producer tail latency."""
import csv
from math import isfinite
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TAIL = ROOT / "data/processed/m1_2/gpt_oss_tail.csv"
REFERENCE = ROOT / "data/processed/m1_1/reference_costs.csv"


def positive(value, name):
    value = float(value)
    if not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def load_comparisons():
    """Join original frozen price/throughput rows with matched ID-level latency."""
    with TAIL.open(encoding="utf-8", newline="") as stream:
        tail = {}
        for record in csv.DictReader(stream):
            if record["id"] in tail:
                raise ValueError("Duplicate full-history record")
            tail[record["id"]] = record
    result = []
    with REFERENCE.open(encoding="utf-8", newline="") as stream:
        for record in csv.DictReader(stream):
            if record["source"] != "ix_gptoss":
                continue
            extra = tail.pop(record["id"])
            if record["run"] != extra["run"]:
                raise ValueError("Source workflow mismatch")
            record.update(extra)
            for name in ("concurrency", "gpus", "input_length", "output_length", "tp", "ep"):
                record[name] = int(record[name])
            for name in ("output_tps_gpu", "usd_gpu_h", "usd_m_output_at_full_load",
                         "api_usd_m_output_equal_mix", "input_usd_m", "output_usd_m"):
                record[name] = positive(record[name], name)
            for name in ("p99_ttft_s", "p99_e2e_s", "p99_tpot_s", "median_ttft_s", "median_e2e_s"):
                record[name] = positive(record[name], name) if record[name] else None
            result.append(record)
    if tail:
        raise ValueError("Unmatched full-history records")
    return result


def select_comparisons(rows, max_ttft_s=None, max_e2e_s=None):
    """Apply each configured tail requirement; unavailable measurements fail it."""
    limits = {"p99_ttft_s": max_ttft_s, "p99_e2e_s": max_e2e_s}
    checks = [(key, positive(value, key)) for key,value in limits.items() if value is not None]
    return [r for r in rows if all(r[key] is not None and r[key] <= bound for key,bound in checks)]


def comparison_summary(rows):
    rows = list(rows)
    costs = [r["usd_m_output_at_full_load"] for r in rows]
    return dict(count=len(rows), min_cost=min(costs, default=None), max_cost=max(costs, default=None),
                tariff_pairs=len({(r["input_usd_m"],r["output_usd_m"]) for r in rows}),
                workflows=len({r["run"] for r in rows}), dates=len({r["producer_date"] for r in rows}))
