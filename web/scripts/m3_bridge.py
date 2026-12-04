"""Reshape the M3 quantitative exports (exports/v2, QUANT_DATA_CONTRACT.md 2.0.0) into two frontend files.

  web/public/data/m3_paths.json     default-setting panel: 14 enumerated electricity analogues per case,
                                    statistics, thresholds, event impacts, sensitivity, sampler check
  web/public/data/m3_ensemble.json  exhaustive scenario ensemble: every declared setting x analogue path
                                    (December snapshots), grid shares and per-setting thresholds

The bridge is read-only and never imports the engine. Every number is copied from exports/v2. Before writing,
it aborts if any check fails:
  1. every trajectory statistic recomputes from paths.json (draw multiplicities);
  2. ensemble grid shares and fee ranges in ensemble_summary recompute from ensemble_paths + ensemble_physical
     (within the rounding of the exported arrays);
  3. the ensemble's default setting reproduces the default-setting paths;
  4. the M2 inputs M3 was built on are byte-identical to this repository's copies;
  5. identifiers resolve and the grid is complete (settings x analogues = grid_points).
Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

CONTRACT = "2.0.0"
CONTRACT_MAJOR = "2"  # additive minor versions (e.g. 2.1.0) are accepted; their extra datasets are ignored
METRICS = {
    "sustainable": "sustainable_fee_eur",
    "commercial": "commercial_fee_eur",
    "commercial_nominal": "commercial_fee_nominal_eur",
    "unit_cost": "unit_cost_eur",
    "capacity": "capacity_baskets",
    "capacity_share": "subscriber_share_of_capacity",
    "resale_shortfall": "resale_shortfall_eur",
}
STATS = ("min", "p05", "p50", "p95", "max", "mean")
FEES = ("5", "10", "20", "100")
MEASURES = ("cost_feasible", "commercial_feasible", "commercial_feasible_nominal")


def _read(folder: Path, name: str) -> dict:
    with (folder / f"{name}.json").open(encoding="utf-8") as fh:
        data = json.load(fh)
    version = str(data.get("contract_version", CONTRACT))
    if version.split(".")[0] != CONTRACT_MAJOR:
        raise SystemExit(f"Aborting: {name}.json is contract {version}, bridge expects {CONTRACT_MAJOR}.x")
    return data


def _percentile(data: list[float], q: float):
    if not data:
        return None
    index = (len(data) - 1) * q
    lo, hi = math.floor(index), math.ceil(index)
    return data[lo] + (data[hi] - data[lo]) * (index - lo)


def _stats(values) -> dict:
    data = sorted(v for v in values if v is not None)
    return {"n": len(data), "mean": sum(data) / len(data) if data else None, "min": data[0] if data else None,
            "p05": _percentile(data, .05), "p50": _percentile(data, .5), "p95": _percentile(data, .95),
            "max": data[-1] if data else None}


def _close(a, b, rel=1e-9) -> bool:
    if a is None or b is None:
        return a is b
    return abs(a - b) <= rel * max(1.0, abs(a), abs(b))


def _git_commit(folder: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=folder, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:  # noqa: BLE001 - provenance is best effort
        return None


def _git_dirty(folder: Path) -> bool:
    try:
        out = subprocess.check_output(["git", "status", "--porcelain", "--", "."], cwd=folder, text=True,
                                      stderr=subprocess.DEVNULL)
        return bool(out.strip())
    except Exception:  # noqa: BLE001
        return False


def _key(r) -> tuple:
    return (r["scenario_id"], r["basis"], r["tier_id"])


def build(folder: Path, root: Path) -> tuple[dict, dict]:
    meta = _read(folder, "metadata")["rows"][0]
    traj = _read(folder, "trajectories")
    paths = _read(folder, "paths")["rows"]
    thresholds = _read(folder, "thresholds")["rows"]
    impacts = _read(folder, "event_impacts")["rows"]
    events = _read(folder, "events")["rows"]
    scenarios = _read(folder, "scenarios")["rows"]
    tiers = _read(folder, "tiers")["rows"]
    sampler = _read(folder, "sampler_check")["rows"]
    sensitivity = _read(folder, "sensitivity")["rows"]
    breakeven = _read(folder, "break_even_overhead")["rows"]
    e_settings = _read(folder, "ensemble_settings")["rows"]
    e_paths = _read(folder, "ensemble_paths")["rows"]
    e_physical = _read(folder, "ensemble_physical")["rows"]
    e_summary = _read(folder, "ensemble_summary")["rows"]
    e_thresholds = _read(folder, "ensemble_thresholds")["rows"]

    # 4. Same M2 inputs as this frontend's M2.2 export.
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
    by_case = defaultdict(list)
    for p in paths:
        by_case[_key(p)].append(p)

    # 1. Recompute every trajectory statistic from the paths.
    checked = 0
    for row in traj["rows"]:
        ps = by_case[_key(row)]
        i = years.index(row["year"])
        for metric, stats in row["metrics"].items():
            expanded = [p["annual"][i][metric] for p in ps for _ in range(p["draws"])]
            mine = _stats(expanded)
            for s in ("n", *STATS):
                if not _close(mine[s], stats[s]):
                    raise SystemExit(f"Aborting: {_key(row)} {row['year']} {metric}.{s} {mine[s]} != {stats[s]}")
                checked += 1

    # 5. Identifiers and grid completeness.
    scen_ids, tier_ids, event_ids = {s["id"] for s in scenarios}, {t["id"] for t in tiers}, {e["id"] for e in events}
    for row in [*traj["rows"], *paths, *thresholds, *impacts, *e_settings, *e_summary, *e_physical]:
        if row["scenario_id"] not in scen_ids or row["tier_id"] not in tier_ids:
            raise SystemExit(f"Aborting: unresolved identifier in {_key(row)}")
    if any(r["event_id"] not in event_ids for r in impacts):
        raise SystemExit("Aborting: unresolved event identifier")
    settings = {s["setting_id"]: s for s in e_settings}
    if len(settings) != len(e_settings):
        raise SystemExit("Aborting: duplicate setting_id")
    epaths = {p["setting_id"]: p for p in e_paths}
    ethr = {t["setting_id"]: t for t in e_thresholds}
    if set(epaths) != set(settings) or set(ethr) != set(settings):
        raise SystemExit("Aborting: ensemble paths/thresholds do not cover exactly the declared settings")
    physical = defaultdict(dict)
    for ph in e_physical:
        for w in ph["window_ids"]:
            physical[_key(ph)][w] = ph

    # 2. Recompute grid shares and fee ranges from the exported ensemble arrays.
    case_settings = defaultdict(list)
    for s in e_settings:
        case_settings[_key(s)].append(s)
    share_checks, boundary = 0, 0
    summary_by = {(_key(r), r["year"]): r for r in e_summary}
    for case, ss in case_settings.items():
        for y_i, year in enumerate(years):
            row = summary_by[(case, year)]
            pts = []  # (S, P_real, P_nominal, full_service, regime)
            for s in ss:
                ep = epaths[s["setting_id"]]
                hicp = s.get("hicp_for_nominal") or s.get("hicp") or 0.02
                index = (1 + hicp) ** ((12 * (year - years[0]) + 11) / 12)
                for k, wins in enumerate(ep["window_ids"]):
                    for w in wins:
                        ph = physical[case][w]
                        full = ph["capacity_baskets"][y_i] >= ph["requested_baskets"]
                        pts.append((ep["sustainable_fee_eur"][k][y_i], ep["commercial_fee_eur"][k][y_i],
                                    ep["commercial_fee_eur"][k][y_i] * index, full, s["pricing_regime"],
                                    abs(ph["capacity_baskets"][y_i] / ph["requested_baskets"] - 1) < 2e-3))
            if len(pts) != row["grid_points"]:
                raise SystemExit(f"Aborting: {case} {year} grid {len(pts)} != {row['grid_points']}")
            n = len(pts)

            def share_band(value_index, fee, subset=None):
                sel = [p for p in pts if subset is None or p[4] == subset]
                lo = sum(1 for p in sel if p[value_index] <= fee * (1 - 2e-3) and p[3] and not p[5])
                hi = sum(1 for p in sel if p[value_index] <= fee * (1 + 2e-3) and (p[3] or p[5]))
                return lo / len(sel), hi / len(sel), len(sel)

            for fee in FEES:
                f = float(fee)
                for field, vi in (("share_cost_feasible", 0), ("share_commercial_feasible", 1),
                                  ("share_commercial_feasible_nominal", 2)):
                    lo, hi, _ = share_band(vi, f)
                    if not (lo - 1e-4 <= row[field][fee] <= hi + 1e-4):
                        raise SystemExit(f"Aborting: {case} {year} {field}[{fee}] {row[field][fee]} outside "
                                         f"recomputed [{lo:.4f}, {hi:.4f}]")
                    boundary += lo != hi
                    share_checks += 1
                for regime, block in row["by_pricing_regime"].items():
                    lo, hi, m = share_band(1, f, regime)
                    if m != block["n"] or not (lo - 1e-4 <= block["commercial_feasible"][fee] <= hi + 1e-4):
                        raise SystemExit(f"Aborting: {case} {year} {regime} commercial_feasible[{fee}] mismatch")
                    share_checks += 1
            for field, vi in (("sustainable_fee_eur", 0), ("commercial_fee_eur", 1)):
                vals = sorted(p[vi] for p in pts)
                for s_name, mine in (("min", vals[0]), ("max", vals[-1]), ("p50", _percentile(vals, .5))):
                    if not _close(mine, row[field][s_name], rel=2e-3):
                        raise SystemExit(f"Aborting: {case} {year} {field}.{s_name} {mine} != {row[field][s_name]}")
                    share_checks += 1
            del n

    # 3. The ensemble's default setting reproduces the default-setting panel.
    d = meta["default_setting"]
    default_ids = {}
    for s in e_settings:
        if (s["pricing_regime"] == d["pricing_regime"] and s["anchor_indexation"] == d["anchor_indexation"]
                and _close(s.get("hicp") or 0, d["hicp"]) and s["resale"] == d["resale"]
                and _close(s.get("resale_discount") or 0, d["resale_discount"]) and s["overhead_multiplier"] == 1):
            default_ids[_key(s)] = s["setting_id"]
    if set(default_ids) != set(by_case):
        raise SystemExit("Aborting: default setting not found in the ensemble for every case")
    for case, sid in default_ids.items():
        ep = epaths[sid]
        panel = {p["window_id"]: p for p in by_case[case]}
        for k, wins in enumerate(ep["window_ids"]):
            for w in wins:
                for y_i in range(len(years)):
                    for field, arr in (("sustainable_fee_eur", ep["sustainable_fee_eur"]),
                                       ("commercial_fee_eur", ep["commercial_fee_eur"])):
                        if not _close(arr[k][y_i], panel[w]["annual"][y_i][field], rel=1e-3):
                            raise SystemExit(f"Aborting: default setting {sid} window {w} {field} differs from paths")

    commit = _git_commit(folder)
    source = {"commit": commit, "uncommitted_changes": _git_dirty(folder), "baseline_commit": meta["baseline_commit"],
              "model_version": traj["model_version"], "mode": meta["mode"], "seed": meta["seed"],
              "library_size": meta["library_size"], "deflator": meta.get("deflator"),
              "price_level": meta["price_level"],
              "historical_predictive_validation": meta["historical_predictive_validation"],
              "shared_inputs_verified": sorted(shared), "statistics_recomputed": checked,
              "ensemble_checks": share_checks}

    cases = []
    for case_key in sorted(by_case):
        ps = sorted(by_case[case_key], key=lambda p: (p["window_id"] is None, p["window_id"]))
        rows = sorted((r for r in traj["rows"] if _key(r) == case_key), key=lambda r: r["year"])
        be = next((b for b in breakeven if _key(b) == case_key), None)
        cases.append({
            "scenario_id": case_key[0], "basis": case_key[1], "tier_id": case_key[2],
            "requested_baskets": ps[0]["annual"][0]["requested_baskets"],
            "default_setting_id": default_ids[case_key],
            "windows": [p["window_id"] for p in ps],
            "draws": [p["draws"] for p in ps],
            "series": {name: [[y[field] for y in p["annual"]] for p in ps] for name, field in METRICS.items()},
            "full_service": [[y["full_service"] for y in p["annual"]] for p in ps],
            "stats": {name: {s: [r["metrics"][field][s] for r in rows] for s in STATS}
                      for name, field in METRICS.items()},
            "cost_proximity": {b: [r["cost_proximity_draws"][b] for r in rows] for b in ("10", "20", "30")},
            "cost_proximity_unknown": [r["cost_proximity_unknown_draws"] for r in rows],
            "not_full_service": [r["not_full_service_draws"] for r in rows],
            "thresholds": [{"measure": t["measure"], "fee_eur": t["threshold_eur"],
                            "histories": [{k: h.get(k) for k in ("first_reached", "last_infeasible",
                                                                  "infeasible_spells", "feasible_every_month_from",
                                                                  "unknown_months", "draws")}
                                          for h in t["histories"]]}
                           for t in thresholds if _key(t) == case_key],
            "break_even_overhead": None if be is None else {
                "first_month": be["first_month"], "min_eur": be["min_eur"], "max_eur": be["max_eur"],
                "capacity_short_draws": be["capacity_short_draws"]},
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

    ens_meta = meta.get("ensemble", {})
    common = {
        "contract_version": CONTRACT, "provenance": "CONDITIONAL", "source": source, "years": years,
        "snapshot": "December of each year (thresholds keep monthly resolution)",
        "price_level": "Real EUR at 2026 prices (euro-area HICP), net of VAT; nominal fields say so",
    }
    panel = {
        **common,
        "label": ("M3 default setting: each line replays one historical electricity analogue (14, enumerated "
                  "exactly, equal ASSUMED weights). Scenarios are ASSUMED and unweighted."),
        "sampling_note": ("Enumerated analogue layer: OBSERVED EIA Oregon industrial electricity levels, CPI-deflated, "
                          "replayed as real relative paths from an ASSUMED 0.082 USD/kWh anchor (2025 nominal value "
                          "used as the 2026 real anchor). Equal weights are ASSUMED. Rental quotes include power, so "
                          "Rental paths do not vary. Spreads carry no information about overall uncertainty."),
        "default_setting": meta["default_setting"],
        "limitations": [*traj["limitations"], "Ranges are not probabilities of future prices or of commoditization.",
                        "Historical predictive validation: INCONCLUSIVE."],
        "scenarios": [{**{k: s[k] for k in ("id", "label", "annual_speed_gain", "pass_through", "scarcity_surcharge",
                                            "events")}, "capital_rate": s.get("structural", {}).get("capital_rate")}
                      for s in scenarios],
        "tiers": [{k: t.get(k) for k in ("id", "label", "anchor", "human_sessions", "agent_jobs", "overhead", "margin",
                                         "wtp_ceiling", "subscribers")} for t in tiers],
        "events": [{**{k: e[k] for k in ("id", "label", "start_month", "ramp_months", "duration_months",
                                         "recovery_months", "persistence", "severity", "mechanism")},
                    "impacts": impact_out.get(e["id"], {})} for e in events],
        "impacts_scenario": "balanced",
        "cases": cases,
        "sampler_check": [{k: r[k] for k in ("scenario_id", "basis", "tier_id", "year", "metric", "n", "seed",
                                             "estimate", "exact_finite_mean", "library_size", "absolute_error")}
                          for r in sampler],
        "sampler_check_label": "Sampler sanity check, not validation evidence",
        "sensitivity": [{k: r[k] for k in ("scenario_id", "basis", "tier_id", "year", "parameter", "assumed_value",
                                           "control", "baseline", "adjusted", "baseline_thresholds",
                                           "adjusted_thresholds")} for r in sensitivity],
    }

    dims = ["pricing_id", "pricing_regime", "anchor_indexation", "hicp", "hicp_for_nominal", "contestable_markup",
            "resale_id", "resale", "resale_discount", "overhead_multiplier", "overhead_eur"]
    e_cases = []
    for case_key in sorted(case_settings):
        ss = sorted(case_settings[case_key], key=lambda s: s["setting_id"])
        e_cases.append({
            "scenario_id": case_key[0], "basis": case_key[1], "tier_id": case_key[2],
            "default_setting_id": default_ids[case_key],
            "physical": {str(w): {"unit_cost": ph["unit_cost_eur"], "capacity": ph["capacity_baskets"],
                                  "requested": ph["requested_baskets"]} for w, ph in sorted(physical[case_key].items())},
            "settings": [{"id": s["setting_id"], **{k: s.get(k) for k in dims},
                          "windows": epaths[s["setting_id"]]["window_ids"],
                          "sustainable": epaths[s["setting_id"]]["sustainable_fee_eur"],
                          "commercial": epaths[s["setting_id"]]["commercial_fee_eur"],
                          "thresholds": ethr[s["setting_id"]]["thresholds"],
                          "spell_free": ethr[s["setting_id"]].get("spell_free")} for s in ss],
            "summary": [{k: r[k] for k in ("year", "grid_points", "share_cost_feasible", "share_commercial_feasible",
                                           "share_commercial_feasible_nominal", "by_pricing_regime",
                                           "sustainable_fee_eur", "commercial_fee_eur")}
                        for r in sorted((r for r in e_summary if _key(r) == case_key), key=lambda r: r["year"])],
        })
    ensemble = {
        **common,
        "label": ("M3 scenario ensemble: exhaustive enumeration of every declared ASSUMED setting crossed with the 14 "
                  "electricity analogues. Nothing is sampled; shares are shares of the declared grid, never "
                  "probabilities, and they change if the grid changes."),
        "design": {k: ens_meta.get(k) for k in ("design", "enumeration", "sampling", "settings_per_case", "analogues",
                                                 "cases", "grid_points_per_case", "grid_points_total", "dimensions",
                                                 "share_semantics")},
        "dimensions": dims,
        "nominal_rule": "nominal = real x (1 + hicp_for_nominal)^((12*(year-2026)+11)/12)",
        "cases": e_cases,
    }
    return panel, ensemble
