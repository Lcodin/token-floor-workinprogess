"""Reshape the M3 quantitative exports (exports/v2, QUANT_DATA_CONTRACT.md 2.x) into three frontend files.

  web/public/data/m3_paths.json     default-setting panel: 14 enumerated electricity analogues per case,
                                    statistics, thresholds, event impacts, sensitivity, sampler check
  web/public/data/m3_ensemble.json  exhaustive scenario ensemble: every declared setting x analogue path
                                    (December snapshots), grid shares and per-setting thresholds
  web/public/data/engine.json       contract 2.1 (build_engine): engine manifest with data-flow edges derived only
                                    from the manifest, exact grid variance decomposition, Sobol frontier sweep.
                                    Aborts unless module statuses are in the allowed set, decomposition terms sum to
                                    1 (and variances to the total), frontier shares equal n_feasible / n_points and
                                    pair bins partition the swept range and the sweep counts.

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


# ============================================================================================ engine.json (contract 2.1)
ENGINE_DATASETS = ("engine_manifest", "variance_decomposition", "frontier_sweep")
MODULE_STATUSES = {"IMPLEMENTED", "PARTIAL", "PLANNED", "REJECTED"}
DECOMP_STATUSES = {"decomposed", "zero_variance", "undefined_missing_values"}
SHARE_TOL = 1e-4          # exported shares carry 6 significant digits
FRONTIER_LABEL = "share of the swept space, uniform design measure; not a probability"
# Phrases the manifest itself uses in `inputs` to name another module. An edge is drawn only when an input string
# contains one of these phrases (or names a file listed in another module's source_files / data_files / outputs);
# the exact input string is kept on the edge as its evidence. Nothing else creates an edge.
MODULE_REFERENCES = {
    "M2 engine": "m2_engine",
    "M2.2 simulator": "m2_2_simulator",
    "M2.2 events": "m2_2_simulator",
    "M3 engine": "m3_ensemble",
}
# Roadmap stages, in the owner-approved order of DECISIONS #44 (quoted by the manifest's `specified_in`). This is an
# ordering of milestones, not a data flow; the UI draws it in a different style and never animates it.
ROADMAP = [
    {"stage": "M3", "modules": ["m3_ensemble"]},
    {"stage": "M3.1", "modules": ["m3_1_decomposition", "m3_1_sobol"]},
    {"stage": "M4a", "modules": ["m4a_system_dynamics", "threshold_regimes"]},
    {"stage": "M5 ABM", "modules": ["m5_abm"]},
]


def _sig(v, digits=6):
    return None if v is None else float(f"{v:.{digits}g}")


def _paths_in(text: str) -> list[str]:
    """File-like tokens of a manifest string ('config/m3.json (defaults)' -> ['config/m3.json'])."""
    out = []
    for tok in text.replace("(", " ").replace(")", " ").replace(",", " ").split():
        if "/" in tok:
            out.append(tok.rstrip("."))
    return out


def _edges(modules: list[dict]) -> tuple[list[dict], list[str]]:
    by_id = {m["id"]: m for m in modules}
    for target in MODULE_REFERENCES.values():
        if target not in by_id:
            raise SystemExit(f"Aborting: module reference target {target} is not in engine_manifest")
    produced = defaultdict(set)  # file path -> producing module ids
    for m in modules:
        for field in ("source_files", "data_files", "outputs"):
            for item in m.get(field) or []:
                for p in _paths_in(item):
                    produced[p].add(m["id"])
    edges, unresolved = {}, []
    for m in modules:
        for text in m.get("inputs") or []:
            sources = {(MODULE_REFERENCES[k], "named module") for k in MODULE_REFERENCES if k in text}
            for p in _paths_in(text):
                sources |= {(src, "file") for src in produced.get(p, ()) if src != m["id"]}
            sources = {s for s in sources if s[0] != m["id"]}
            if not sources and ("M2" in text or "M3" in text):
                unresolved.append(f"{m['id']}: {text}")
            for src, rule in sources:
                e = edges.setdefault((src, m["id"]), {"from": src, "to": m["id"], "evidence": [], "rules": []})
                if text not in e["evidence"]:
                    e["evidence"].append(text)
                if rule not in e["rules"]:
                    e["rules"].append(rule)
    return sorted(edges.values(), key=lambda e: (e["from"], e["to"])), unresolved


def build_engine(folder: Path) -> dict:
    manifest = _read(folder, "engine_manifest")
    decomp = _read(folder, "variance_decomposition")
    frontier = _read(folder, "frontier_sweep")
    meta = _read(folder, "metadata")["rows"][0]
    checks = 0

    # ---- labels for the controls: scenario labels and each tier's requested baskets (one value per tier)
    scenarios = [{"id": s["id"], "label": s["label"]} for s in _read(folder, "scenarios")["rows"]]
    baskets: dict[str, set] = defaultdict(set)
    for p in _read(folder, "paths")["rows"]:
        baskets[p["tier_id"]].add(p["annual"][0]["requested_baskets"])
    tiers = []
    for t in _read(folder, "tiers")["rows"]:
        vals = baskets.get(t["id"], set())
        if len(vals) != 1:
            raise SystemExit(f"Aborting: tier {t['id']} has requested baskets {sorted(vals)}")
        tiers.append({"id": t["id"], "label": t["label"], "requested_baskets": next(iter(vals)),
                      "overhead_eur": t.get("overhead")})

    # ---- manifest: statuses from the allowed set, unique ids, rejection reasons where rejected
    modules = manifest["rows"]
    ids = [m["id"] for m in modules]
    if len(set(ids)) != len(ids):
        raise SystemExit("Aborting: duplicate module id in engine_manifest")
    for m in modules:
        if m["status"] not in MODULE_STATUSES:
            raise SystemExit(f"Aborting: module {m['id']} has status {m['status']!r}, not in {sorted(MODULE_STATUSES)}")
        if m["status"] == "REJECTED" and not m.get("rejection_reason"):
            raise SystemExit(f"Aborting: rejected module {m['id']} has no rejection_reason")
        checks += 1
    edges, unresolved = _edges(modules)
    for e in edges:
        if by_status(modules, e["from"]) == "REJECTED" or by_status(modules, e["to"]) == "REJECTED":
            raise SystemExit(f"Aborting: data-flow edge touches a rejected module: {e}")
    for stage in ROADMAP:
        for mid in stage["modules"]:
            if mid not in ids:
                raise SystemExit(f"Aborting: roadmap module {mid} not in engine_manifest")

    # ---- decomposition: statuses, exact share sums, variance sums
    design = meta.get("variance_decomposition") or {}
    factor_sets: dict[str, list] = {}
    d_rows = []
    for r in decomp["rows"]:
        if r["status"] not in DECOMP_STATUSES:
            raise SystemExit(f"Aborting: decomposition status {r['status']!r}")
        terms = r["terms"]
        if r["status"] == "decomposed":
            share_sum = sum(t["share"] for t in terms) + r["higher_order"]["share"]
            if abs(share_sum - 1) > SHARE_TOL:
                raise SystemExit(f"Aborting: {_key(r)} {r['scope']} {r['outcome']} shares sum to {share_sum}")
            var_sum = sum(t["variance"] for t in terms) + r["higher_order"]["variance"]
            if not _close(var_sum, r["total_variance"], rel=1e-4):
                raise SystemExit(f"Aborting: {_key(r)} {r['scope']} {r['outcome']} variances sum to {var_sum}")
            if any(t["share"] < -1e-12 for t in terms):
                raise SystemExit(f"Aborting: negative share in {_key(r)} {r['outcome']}")
        elif r["status"] == "zero_variance":
            if r["total_variance"] != 0 or any(t["share"] is not None for t in terms):
                raise SystemExit(f"Aborting: zero_variance row with shares in {_key(r)} {r['outcome']}")
        if r["scope"] == "pooled" and "#42" not in r["label"]:
            raise SystemExit("Aborting: pooled decomposition row lacks the #42 caveat label")
        checks += 1
        fkey = r["scope"]
        fs = [[f["factor"], f["levels"]] for f in r["factors"]]
        if factor_sets.setdefault(fkey, fs) != fs:
            raise SystemExit(f"Aborting: factor levels differ within scope {fkey}")
        names = [f[0] for f in fs]
        # level means of the declared ASSUMED factors (the 14 analogue windows are summarised by their share only)
        lm = {f["factor"]: [_sig(l["mean"], 5) for l in f["levels"]] for f in (r.get("level_means") or [])
              if f["factor"] != "window"}
        d_rows.append({
            "scenario_id": r["scenario_id"], "basis": r["basis"], "tier_id": r["tier_id"], "scope": r["scope"],
            "outcome": r["outcome"], "kind": r["outcome_kind"], "unit": r["unit"], "measure": r["measure"],
            "fee_eur": r["threshold_eur"], "n_points": r["n_points"], "n_missing": r["n_missing"],
            "status": r["status"], "mean": r["mean"], "total_variance": r["total_variance"],
            "main": [next((t["share"] for t in terms if t["terms"] == [n]), None) for n in names],
            "pairs": [[names.index(t["terms"][0]), names.index(t["terms"][1]), t["share"]]
                      for t in terms if t["order"] == 2],
            "higher_order": r["higher_order"]["share"],
            "level_means": [lm.get(n) for n in names] if lm else None,
        })
    # overhead level ids ("oh0.5") -> declared multipliers of the tier overhead (metadata.ensemble.dimensions)
    multipliers = (meta.get("ensemble") or {}).get("dimensions", {}).get("overhead_multiplier", [])
    overhead_levels = {}
    for scope_factors in factor_sets.values():
        for name, levels in scope_factors:
            if name != "overhead":
                continue
            for lv in levels:
                mult = float(lv[2:]) if lv.startswith("oh") else None
                if mult is None or not any(_close(mult, float(m)) for m in multipliers):
                    raise SystemExit(f"Aborting: overhead level {lv!r} is not a declared multiplier {multipliers}")
                overhead_levels[lv] = mult
    labels = {}
    for r in decomp["rows"]:
        labels.setdefault(r["scope"], r["label"])

    # ---- frontier: shares recompute, bins partition the swept range, boundary gaps, label
    fmeta = meta.get("frontier_sweep") or {}
    dims = {d["id"]: d for d in fmeta.get("dimensions", [])}
    if not dims:
        raise SystemExit("Aborting: metadata.frontier_sweep.dimensions missing")
    n_bins = fmeta.get("bins_per_pair", 8)
    f_rows = []
    for r in frontier["rows"]:
        tag = (r["scenario_id"], r["basis"], r["measure"], r["threshold_eur"], r["deadline"])
        if r["label"] != FRONTIER_LABEL:
            raise SystemExit(f"Aborting: frontier row {tag} label {r['label']!r}")
        if not _close(r["share_of_swept_space"], r["n_feasible"] / r["n_points"], rel=1e-12):
            raise SystemExit(f"Aborting: frontier share {tag} != n_feasible / n_points")
        if set(r["active_dimensions"]) | set(r["inert_dimensions"]) != set(dims):
            raise SystemExit(f"Aborting: frontier dimensions {tag} do not cover the swept dimensions")
        pairs = []
        for p in r["pair_frontiers"]:
            lo, hi = dims[p["x"]]["low"], dims[p["x"]]["high"]
            ylo, yhi = dims[p["y"]]["low"], dims[p["y"]]["high"]
            if len(p["bins"]) != n_bins:
                raise SystemExit(f"Aborting: {tag} {p['x']}x{p['y']} has {len(p['bins'])} bins")
            if sum(b["n_points"] for b in p["bins"]) != r["n_points"] or \
                    sum(b["n_feasible"] for b in p["bins"]) != r["n_feasible"]:
                raise SystemExit(f"Aborting: {tag} {p['x']}x{p['y']} bin counts do not sum to the sweep")
            for i, b in enumerate(p["bins"]):
                if not (_close(b["x_low"], lo + i * (hi - lo) / n_bins) and _close(b["x_high"], lo + (i + 1) * (hi - lo) / n_bins)):
                    raise SystemExit(f"Aborting: {tag} {p['x']} bin {i} edges are not the uniform partition")
                if (b["n_feasible"] == 0) != (b["y_min_feasible"] is None):
                    raise SystemExit(f"Aborting: {tag} {p['x']}x{p['y']} bin {i} feasible extent inconsistent")
                if b["y_min_feasible"] is not None and not (ylo - 1e-9 <= b["y_min_feasible"] <= b["y_max_feasible"] <= yhi + 1e-9):
                    raise SystemExit(f"Aborting: {tag} {p['x']}x{p['y']} bin {i} extent outside the swept range")
            # bin i spans the i-th of n_bins equal slices of x's swept range (checked above): [n_points, n_feasible,
            # y_min_feasible, y_max_feasible]
            pairs.append({"x": p["x"], "y": p["y"],
                          "bins": [[b["n_points"], b["n_feasible"], _sig(b["y_min_feasible"], 5), _sig(b["y_max_feasible"], 5)]
                                   for b in p["bins"]]})
        for bp in r["boundary_points"]:
            if not bp["normalized_gap"] < 1e-3:
                raise SystemExit(f"Aborting: boundary point gap {bp['normalized_gap']} in {tag}")
        box = r["feasible_minimal_box"]
        if box is not None:
            for k, (a, b) in box.items():
                if not (dims[k]["low"] - 1e-9 <= a <= b <= dims[k]["high"] + 1e-9):
                    raise SystemExit(f"Aborting: minimal box {k} outside the swept range in {tag}")
        checks += 1
        f_rows.append({
            "scenario_id": r["scenario_id"], "basis": r["basis"], "tier_id": r["tier_id"], "measure": r["measure"],
            "fee_eur": r["threshold_eur"], "deadline": r["deadline"], "n_points": r["n_points"],
            "n_feasible": r["n_feasible"], "share": r["share_of_swept_space"],
            "unknown_months": r["n_points_with_unknown_months"],
            "active": r["active_dimensions"], "inert": r["inert_dimensions"],
            "box": None if box is None else {k: [_sig(a), _sig(b)] for k, (a, b) in box.items()},
            "pairs": pairs,
            "boundary": [{"f": {k: _sig(v) for k, v in bp["feasible_side"].items()},
                          "i": {k: _sig(v) for k, v in bp["infeasible_side"].items()},
                          "gap": _sig(bp["normalized_gap"], 3)} for bp in r["boundary_points"]],
        })

    commit = _git_commit(folder)
    return {
        "contract_version": manifest["contract_version"], "provenance": "MIXED",
        "source": {"commit": commit, "uncommitted_changes": _git_dirty(folder),
                   "model_version": manifest["model_version"], "integrity_checks": checks,
                   "datasets": [f"{d}.json" for d in ENGINE_DATASETS]},
        "scenarios": scenarios, "tiers": tiers,
        "manifest": {
            "classification": manifest["classification"], "limitations": manifest["limitations"],
            "modules": modules, "edges": edges, "unresolved_references": unresolved,
            "edge_rule": ("An edge A -> B is drawn only when one of B's manifest inputs names module A (phrases: "
                          + ", ".join(f"'{k}'" for k in MODULE_REFERENCES)
                          + ") or names a file listed in A's source_files, data_files or outputs. The input text is "
                            "kept as the edge's evidence."),
            "roadmap": ROADMAP,
            "roadmap_source": "DECISIONS.md #44 (owner-approved order); each milestone needs explicit authorization",
        },
        "decomposition": {
            "classification": decomp["classification"], "limitations": decomp["limitations"],
            "semantics": design.get("semantics"), "labels": labels, "factors": factor_sets,
            "overhead_levels": overhead_levels,
            "outcomes": design.get("outcomes"), "rows": d_rows,
        },
        "frontier": {
            "classification": frontier["classification"], "limitations": frontier["limitations"],
            "label": FRONTIER_LABEL,
            "design": {k: fmeta.get(k) for k in ("sequence", "n_points", "tier_id", "thresholds_eur", "deadlines",
                                                 "measures", "bins_per_pair", "boundary_points_per_set",
                                                 "bisection_steps", "dimensions", "pricing_regime", "electricity",
                                                 "share_semantics")},
            "rows": f_rows,
        },
    }


def by_status(modules: list[dict], mid: str) -> str | None:
    return next((m["status"] for m in modules if m["id"] == mid), None)
