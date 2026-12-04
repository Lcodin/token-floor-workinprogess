"""Reshape the M3 quantitative exports (exports/v1, QUANT_DATA_CONTRACT.md) into web/public/data/m3_paths.json.

Read-only: never imports the engine. Every number is copied from exports/v1. Before writing, the bridge:
  1. recomputes every annual statistic in trajectories.json from paths.json (draw multiplicities) and aborts on
     any mismatch;
  2. checks that the M2 inputs M3 was built on (input SHA-256 recorded in metadata.json) are byte-identical to the
     files this frontend's M2.2 data were exported from, so M2.2 and M3 panels describe the same engine;
  3. checks that identifiers resolve across datasets.
Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

M3_CONTRACT = "1.1.0"
METRICS = {"sustainable": "sustainable_fee_eur", "commercial": "commercial_fee_eur", "unit_cost": "unit_cost_eur",
           "capacity": "capacity_baskets"}
STATS = ("min", "p05", "p50", "p95", "max", "mean")


def _read(folder: Path, name: str) -> dict:
    with (folder / f"{name}.json").open(encoding="utf-8") as fh:
        return json.load(fh)


def _percentile(data: list[float], q: float):
    if not data:
        return None
    index = (len(data) - 1) * q
    lo, hi = math.floor(index), math.ceil(index)
    return data[lo] + (data[hi] - data[lo]) * (index - lo)


def _stats(values: list[float | None]) -> dict:
    data = sorted(v for v in values if v is not None)
    return {"n": len(data), "mean": sum(data) / len(data) if data else None, "min": data[0] if data else None,
            "p05": _percentile(data, .05), "p50": _percentile(data, .5), "p95": _percentile(data, .95),
            "max": data[-1] if data else None}


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def _git_commit(folder: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=folder, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001 - provenance is best effort
        return None


def build(folder: Path, root: Path) -> dict:
    meta = _read(folder, "metadata")["rows"][0]
    traj = _read(folder, "trajectories")
    paths = _read(folder, "paths")["rows"]
    thresholds = _read(folder, "thresholds")["rows"]
    impacts = _read(folder, "event_impacts")["rows"]
    events = _read(folder, "events")["rows"]
    scenarios = _read(folder, "scenarios")["rows"]
    tiers = _read(folder, "tiers")["rows"]
    convergence = _read(folder, "convergence")["rows"]
    sensitivity = _read(folder, "sensitivity")["rows"]

    # 2. Same M2 inputs as this frontend's M2.2 export.
    shared, mismatched = [], []
    for rel, digest in meta["input_sha256"].items():
        local = root / rel
        if local.exists():
            shared.append(rel)
            if hashlib.sha256(local.read_bytes()).hexdigest() != digest:
                mismatched.append(rel)
    if mismatched:
        raise SystemExit(f"Aborting: M3 was built on different M2 inputs: {mismatched}")

    years = sorted({r["year"] for r in traj["rows"]})
    key = lambda r: (r["scenario_id"], r["basis"], r["tier_id"])  # noqa: E731
    by_case = defaultdict(list)
    for p in paths:
        by_case[key(p)].append(p)

    # 1. Recompute every published statistic from the paths.
    checked = 0
    for row in traj["rows"]:
        ps = by_case[key(row)]
        i = years.index(row["year"])
        for metric, stats in row["metrics"].items():
            expanded = [p["annual"][i][metric] for p in ps for _ in range(p["draws"])]
            mine = _stats(expanded)
            for s in ("n", *STATS):
                if not _close(mine[s], stats[s]):
                    raise SystemExit(f"Aborting: {key(row)} {row['year']} {metric}.{s} {mine[s]} != {stats[s]}")
                checked += 1

    # 3. Identifiers resolve.
    scen_ids, tier_ids, event_ids = {s["id"] for s in scenarios}, {t["id"] for t in tiers}, {e["id"] for e in events}
    for row in [*traj["rows"], *paths, *thresholds, *impacts]:
        if row["scenario_id"] not in scen_ids or row["tier_id"] not in tier_ids:
            raise SystemExit(f"Aborting: unresolved identifier in {key(row)}")
    if any(r["event_id"] not in event_ids for r in impacts):
        raise SystemExit("Aborting: unresolved event identifier")

    cases = []
    for case_key in sorted(by_case):
        ps = sorted(by_case[case_key], key=lambda p: (p["window_id"] is None, p["window_id"]))
        rows = sorted((r for r in traj["rows"] if key(r) == case_key), key=lambda r: r["year"])
        cases.append({
            "scenario_id": case_key[0], "basis": case_key[1], "tier_id": case_key[2],
            "requested_baskets": ps[0]["annual"][0]["requested_baskets"],
            "windows": [p["window_id"] for p in ps],
            "draws": [p["draws"] for p in ps],
            "series": {name: [[y[field] for y in p["annual"]] for p in ps] for name, field in METRICS.items()},
            "full_service": [[y["full_service"] for y in p["annual"]] for p in ps],
            "stats": {name: {s: [r["metrics"][field][s] for r in rows] for s in STATS}
                      for name, field in METRICS.items()},
            "cost_proximity": {b: [r["cost_proximity_draws"][b] for r in rows] for b in ("10", "20", "30")},
            "cost_proximity_unknown": [r["cost_proximity_unknown_draws"] for r in rows],
            "thresholds": [{"measure": t["measure"], "fee_eur": t["threshold_eur"],
                            "histories": [{k: h[k] for k in ("first_reached", "last_infeasible", "infeasible_spells",
                                                             "unknown_months", "draws")} for h in t["histories"]]}
                           for t in thresholds if key(t) == case_key],
        })

    impact_out = defaultdict(dict)
    for r in impacts:
        cell = impact_out[r["event_id"]].setdefault(f"{r['basis']}|{r['tier_id']}",
                                                    {"sustainable": [None] * len(years), "commercial": [None] * len(years),
                                                     "capacity": [None] * len(years)})
        i = years.index(r["year"])
        for name, field in (("sustainable", "sustainable_fee_eur"), ("commercial", "commercial_fee_eur"),
                            ("capacity", "capacity_baskets")):
            cell[name][i] = r["metrics"][field]["absolute_delta"]

    total = sum(p["draws"] for p in by_case[next(iter(by_case))])
    return {
        "contract_version": M3_CONTRACT,
        "label": ("M3 constrained Monte Carlo: conditional subscriber economics 2026-2036. Each line replays one "
                  "historical electricity analogue; scenarios are ASSUMED and unweighted."),
        "provenance": "CONDITIONAL",
        "model_version": traj["model_version"],
        "source": {"commit": _git_commit(folder), "baseline_commit": meta["baseline_commit"],
                   "mode": meta["mode"], "seed": meta["seed"], "library_size": meta["library_size"],
                   "draws_per_case": total, "deflator": meta.get("deflator"),
                   "historical_predictive_validation": meta["historical_predictive_validation"],
                   "shared_inputs_verified": sorted(shared), "statistics_recomputed": checked},
        "years": years,
        "snapshot": "December of each year (thresholds keep monthly resolution)",
        "price_level": "EUR at the 2026 price level: every input held at its 2026 value; electricity replayed in real terms",
        "sampling_note": ("Only the owned fleet's electricity price is replayed: contiguous 11-year windows of the EIA "
                          "Oregon industrial retail price (OBSERVED), deflated by CPI-U and applied as a relative path "
                          "from the engine's ASSUMED 0.12 USD/kWh. Window weights are equal and ASSUMED. Rental quotes "
                          "include power, so Rental paths do not vary. Every other input is a named scenario assumption."),
        "limitations": [*traj["limitations"], "Ranges are not probabilities of future prices or of commoditization.",
                        "Historical predictive validation: INCONCLUSIVE."],
        "scenarios": [{k: s[k] for k in ("id", "label", "annual_speed_gain", "pass_through", "scarcity_surcharge", "events")}
                      for s in scenarios],
        "tiers": [{k: t[k] for k in ("id", "label", "anchor", "human_sessions", "agent_jobs", "overhead", "margin",
                                     "wtp_ceiling")} for t in tiers],
        "events": [{**{k: e[k] for k in ("id", "label", "start_month", "ramp_months", "duration_months",
                                         "recovery_months", "persistence", "severity", "mechanism")},
                    "impacts": impact_out.get(e["id"], {})} for e in events],
        "impacts_scenario": "balanced",
        "cases": cases,
        "convergence": [{k: c[k] for k in ("tier_id", "n", "estimate", "exact_finite_mean", "absolute_error")}
                        for c in convergence],
        "sensitivity": [{k: r[k] for k in ("basis", "tier_id", "parameter", "assumed_value", "baseline", "adjusted")}
                        for r in sensitivity],
    }
