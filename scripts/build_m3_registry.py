"""Publish parameter provenance from the same frozen catalogues used by the engine."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor.audit import load_comparisons


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def build():
    records = []

    def add(id_, unit, value, source, *, classification="ASSUMED", source_url=None,
            geography="Hypothetical reference deployment", coverage="2026-01 to 2036-12",
            transformation="Fixed within each specified case", retrieved=None,
            uncertainty="Illustrative design choice. No matched calibration.",
            sampling="fixed", **extra):
        records.append(dict(id=id_, classification=classification, unit=unit, value=value,
                            source=source, source_url=source_url, geography=geography,
                            coverage=coverage, transformation=transformation, retrieved=retrieved,
                            uncertainty=uncertainty, sampling=sampling, **extra))

    registry = read("config/m2_parameters.json")
    base = read("config/m2.json")
    tariff = next(s for s in read("data/processed/m1_1/source_manifest.json")
                  if s["key"] == "sm_2026-02")
    for key, (low, high, unit, meaning) in registry["settings"].items():
        context = {}
        if key == "rental_usd_gpu_hour":
            context = dict(classification="OBSERVED", source_url=tariff["url"],
                           geography="US-OR", coverage="February 2026 quote",
                           retrieved=tariff["retrieved"], transformation="ml.p5.48xlarge list quote divided by eight GPUs",
                           uncertainty="Regional on-demand alternative. Forward use holds list price fixed absent a specified shock.")
        add("m2." + key, unit, base[key], "config/m2.json", meaning=meaning,
            allowed_bounds=[low, high], **context)
    profile = next(r for r in load_comparisons() if r["id"] == base["profile_id"])
    for key, unit in {"output_tps_gpu": "output tokens/s/GPU", "p99_ttft_s": "seconds",
                      "p99_e2e_s": "seconds", "input_length": "input tokens/request",
                      "output_length": "output tokens/request", "concurrency": "requests",
                      "gpus": "GPUs", "precision": "format", "hardware": "accelerator"}.items():
        add("profile." + key, unit, profile[key], "data/processed/m1_2/gpt_oss_tail.csv + data/processed/m1_1/reference_costs.csv",
            classification="OBSERVED", source_url=profile["run"], geography="Benchmark site unverified",
            coverage=profile["workflow_start_utc"], retrieved="2026-12-02",
            transformation="Match record 95297 by ID and workflow, producer date 2026-02-25",
            uncertainty="One offered-load setting; no measurements of forward quality, joint tail or production utilization.")
    add("service.tail_limits", "seconds [p99 TTFT, p99 end-to-end]", [1, 10], "src/token_floor/m3.py")
    add("consumer.thresholds", "EUR/subscriber/30 days", [5, 10, 20, 100], "src/token_floor/households.py")
    add("consumer.cost_proximity", "fraction above required fee", [.1,.2,.3], "AGENTS.md")
    spec = read("config/m3.json")
    default = read("config/m2_2_events.json")["consumer_assumptions"]
    units = {"annual_speed_gain":"fraction/year", "pass_through":"fraction of cost change",
             "subscribers":"subscribers", "human_sessions":"sessions/subscriber/30 days",
             "agent_jobs":"jobs/subscriber/30 days", "margin":"fraction of revenue",
             "subscriber_elasticity":"absolute price elasticity", "eur_per_usd":"EUR/USD",
             "baskets_per_session":"baskets/human session", "baskets_per_job":"baskets/agent job"}
    for section in ("tiers", "scenarios"):
        for id_, row in spec[section].items():
            for key, value in row.items():
                if key not in ("label", "events", "structural"):
                    add(f"{section}.{id_}.{key}", units.get(key, "EUR/subscriber/30 days"),
                        value, "config/m3.json")
    for key in ("eur_per_usd","baskets_per_session","baskets_per_job"):
        add("consumer." + key, units[key], default[key], "config/m2_2_events.json")
    for id_, row in spec["events"].items():
        for key in ("start_month","duration_months","ramp_months","recovery_months","persistence"):
            add(f"events.{id_}.{key}", "fraction" if key=="persistence" else "months",
                row[key], "config/m3.json", transformation="M2 event envelope; null duration denotes an ongoing event.")
        for key, value in row["severity"].items():
            unit = registry["shocks"].get(key, [None,None,{"pipeline_nodes_added":"nodes"}.get(key,"EUR/subscriber/30 days")])[2]
            add(f"events.{id_}.{key}", unit, value, "config/m3.json",
                uncertainty="Hypothetical intervention; no causal coefficient or event frequency established.")
    eia = read("data/raw/m3/manifest.json")
    add("eia_or_industrial_price", "nominal USD/kWh", None, "data/raw/m3/manifest.json",
        classification="OBSERVED", source_url=eia["source_url"], geography="US-OR", coverage=eia["coverage"],
        retrieved=eia["retrieved_at"], sampling="observed levels within a selected historical block",
        transformation="Divide cents/kWh by 100, deflate by CPI-U. Each window is used as a real relative path: (price/CPI)(year k) / (price/CPI)(first year) multiplies config/m2.json energy_usd_kwh (ASSUMED 0.12). Vectors in data/processed/m3/energy_windows.json.",
        uncertainty=eia["uncertainty"])
    cpi = read("data/raw/m3/cpi_manifest.json")
    add("cpi_u_annual", "index 1982-84=100", None, "data/raw/m3/cpi_manifest.json", classification="OBSERVED",
        source_url=cpi["source_url"], geography="US", coverage=cpi["coverage"], retrieved=cpi["retrieved_at"],
        sampling="deflator of the sampled window (moves with it)",
        transformation="Annual average of monthly CPI-U; a blank source year stays missing and excludes its windows.",
        uncertainty="National urban consumer prices, not an electricity-specific or Oregon deflator.")
    add("historical_window_start", "source calendar year", list(range(2001,2015)), "data/processed/m3/energy_windows.json",
        geography="US-OR", coverage="2001–2024 replayed on 2026–2036",
        sampling="exact enumeration of 14 starts (default) or uniform draws with replacement",
        transformation="All admissible contiguous eleven-year windows. Same draw in paired cases.",
        uncertainty="Overlapping windows preserve dependence and trend. Equal design weights have no predictive interpretation.")
    return {"model_version":spec["model_version"], "parameters":records}


if __name__ == "__main__":
    (ROOT / "config/m3_evidence.json").write_bytes((json.dumps(build(), indent=2) + "\n").encode())
