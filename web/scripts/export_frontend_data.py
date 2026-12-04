"""Export committed TOKEN-FLOOR backend outputs into the versioned frontend data contract.

Read-only with respect to the quantitative engine: this script never imports src/token_floor and never runs a
simulation. It reshapes files under data/processed and config/ into compact JSON under web/public/data/.

Contract: FRONTEND_DATA_CONTRACT.md (contract_version below). Standard library only.

Integrity check: the frontend recomputes the documented feasibility identity
    P_sust(t) = (load * eur_per_basket(t) + overhead) / (1 - margin),  feasible(F) <=> capacity >= load and P_sust <= F
from exported per-month unit costs. Before writing, this script recomputes every first_reached threshold in
data/processed/m2_2/summary.json from paths.csv and aborts on any mismatch, so the browser identity is proven
equal to the engine's at the default assumptions.

Usage (from the repository root or web/):  python web/scripts/export_frontend_data.py [--m3 PATH/TO/exports/v2]

M3: with --m3 (default: <repo>/exports/v2 when present) the M3 quantitative exports (contract 2.0.0) are
reshaped into m3_paths.json (default-setting panel) and m3_ensemble.json (exhaustive scenario ensemble) by
m3_bridge.py, which recomputes statistics and grid shares and verifies shared M2 inputs before writing.
Without exports the existing M3 files are kept unchanged. When the exports carry the contract 2.1 datasets
(engine_manifest, variance_decomposition, frontier_sweep), m3_bridge.build_engine also writes engine.json.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

CONTRACT_VERSION = "2.2.0"
ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
CONFIG = ROOT / "config"
OUT = ROOT / "web" / "public" / "data"


def read_json(path: Path):
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def write_json(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    with path.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":"), ensure_ascii=False)
    print(f"  wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.1f} KiB)")


def num(value: str):
    """CSV empty string -> None (missing stays missing, never zero)."""
    if value is None or value == "":
        return None
    return float(value)


def git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:  # noqa: BLE001 - provenance is best effort; null when git is unavailable
        return None


# --------------------------------------------------------------------------------------------- history (M2.1)
def export_history() -> dict:
    prices = list(csv.DictReader((PROCESSED / "m2_1" / "prices.csv").open(encoding="utf-8")))
    obs = {r["id"]: r for r in csv.DictReader((PROCESSED / "m2_1" / "observations.csv").open(encoding="utf-8"))}
    rows = []
    for p in prices:
        plan_id, region, date = p["id"].split("|")
        provider, product, tier = (plan_id.split("/") + ["", ""])[:3]
        o = obs.get(p["id"], {})
        rows.append({
            "id": p["id"], "provider": provider, "product": product, "tier": tier, "region": region,
            "date": date, "amount": num(p["amount"]), "currency": p["currency"],
            "frequency": p["frequency"], "price_basis": p["price_basis"], "tax": p["tax"] or None,
            "source": o.get("source") or None, "provenance": "OBSERVED",
        })
    rows.sort(key=lambda r: (r["date"], r["provider"], r["amount"] or 0))
    validation = read_json(PROCESSED / "m2_3" / "validation.json")
    allowances = read_json(PROCESSED / "m2_1" / "metrics.json").get("Dated numerical allowances by plan", {})
    return {
        "label": "OBSERVED witnessed list prices from the frozen M2.1 panel. USD and EUR are separate series; never converted.",
        "prices": rows,
        "allowances": allowances,
        "validation": {
            "period": validation["period"],
            "coverage": validation["coverage"],
            "by_currency": validation["by_currency"],
            "verdict": validation["structural_eligibility"]["verdict"],
            "reasons": validation["structural_eligibility"]["reasons"],
        },
    }


# --------------------------------------------------------------------------------------------- scenarios (M2.2)
def export_scenarios() -> dict:
    events_cfg = read_json(CONFIG / "m2_2_events.json")
    summary = read_json(PROCESSED / "m2_2" / "summary.json")
    ca = events_cfg["consumer_assumptions"]
    w = summary["workload"]
    load = w["human_sessions"] * w["baskets_per_session"] + w["agent_jobs"] * w["baskets_per_job"]
    overhead, margin = ca["overhead"], ca["margin"]

    series: dict[tuple, dict] = {}
    months: list[str] = []
    for r in csv.DictReader((PROCESSED / "m2_2" / "paths.csv").open(encoding="utf-8")):
        key = (r["basis"], r["efficiency"], r["scenario"])
        s = series.setdefault(key, {"eur_per_basket": {}, "capacity": {}, "fees": defaultdict(dict),
                                    "clipped": {}})
        m = r["month"]
        s["eur_per_basket"][m] = num(r["eur_per_basket"])
        s["capacity"][m] = num(r["baskets_per_subscriber"])
        s["fees"][r["regime"]][m] = num(r["fee"])
        if r["clipped"]:
            s["clipped"][m] = r["clipped"]
        if m not in months:
            months.append(m)
    months.sort()

    def sust(c):
        return None if c is None else (load * c + overhead) / (1 - margin)

    # ---- integrity check against the engine's own threshold summary
    mismatches = 0
    for (basis, eff, scen), s in series.items():
        engine = summary["results"][basis][eff][scen]["cost_feasible"]
        for fee in summary["thresholds_eur"]:
            first = None
            for m in months:
                c, cap = s["eur_per_basket"][m], s["capacity"][m]
                ok = c is not None and cap is not None and cap >= load and sust(c) <= fee + 1e-12
                if ok:
                    first = m
                    break
            expected = engine[f"EUR {int(fee)}"]["first_reached"]
            got = first if first else "not reached by 2036-12"
            if got != expected:
                mismatches += 1
                print(f"  MISMATCH {basis}/{eff}/{scen} EUR {fee}: frontend {got} engine {expected}")
    if mismatches:
        sys.exit(f"Aborting: {mismatches} threshold mismatches between frontend identity and engine summary.")
    print("  integrity: frontend feasibility identity reproduces every engine first_reached threshold")

    regimes = sorted({r for s in series.values() for r in s["fees"]})
    out_series = []
    for (basis, eff, scen), s in sorted(series.items()):
        out_series.append({
            "basis": basis, "efficiency": eff, "scenario": scen,
            "eur_per_basket": [s["eur_per_basket"][m] for m in months],
            "capacity_baskets_per_subscriber": [s["capacity"][m] for m in months],
            "regime_fee_eur": {reg: [s["fees"][reg].get(m) for m in months] for reg in regimes},
            "clipped_months": s["clipped"],
            "engine_thresholds": summary["results"][basis][eff][scen]["cost_feasible"],
        })

    return {
        "label": summary["label"],
        "scenario_note": summary["scenario_note"],
        "basis_note": summary["basis_note"],
        "regime_fee_note": summary["regime_fee_note"],
        "provenance": "CONDITIONAL",
        "months": months,
        "thresholds_eur": summary["thresholds_eur"],
        "identity": {
            "formula": "P_sust = (load * eur_per_basket + overhead) / (1 - margin); feasible(F) iff capacity >= load and P_sust <= F",
            "load_baskets_per_subscriber_month": load,
            "overhead_eur": overhead, "margin": margin, "eur_per_usd": ca["eur_per_usd"],
            "provenance": "ASSUMED",
        },
        "efficiency_cases": events_cfg["efficiency_cases"],
        "capital_rate_scenarios": events_cfg["capital_rate_scenarios"],
        "events": {name: v["events"] for name, v in events_cfg["scenarios"].items()},
        "regimes": regimes,
        "series": out_series,
    }


# --------------------------------------------------------------------------------------------- life sweep (M2.3)
def export_life() -> dict:
    life = read_json(PROCESSED / "m2_3" / "life.json")
    keep = ["basis", "life_years", "capital_rate_per_year", "annual_speed_gain", "initial_eur_per_basket",
            "initial_required_eur_per_subscriber_month", "final_required_eur_per_subscriber_month",
            "min_required_eur_per_subscriber_month", "max_required_eur_per_subscriber_month",
            "initial_capacity_baskets_per_subscriber_month", "cost_feasible_by_fee_eur"]
    return {"scope": life["scope"], "horizon": life["horizon"], "threshold_units": life["threshold_units"],
            "assumptions": life["assumptions"], "provenance": "CONDITIONAL",
            "rows": [{k: r.get(k) for k in keep} for r in life["rows"]]}


# --------------------------------------------------------------------------------------------- static market (M2)
def export_market() -> dict:
    rows = []
    for r in csv.DictReader((PROCESSED / "m2" / "scenarios.csv").open(encoding="utf-8")):
        rows.append({k: (v if k in ("scenario", "regime") else num(v)) for k, v in r.items()})
    return {"label": "M2 deterministic comparative statics (USD per basket, CONDITIONAL on ASSUMED severities). "
                     "P = max(C_sustainable, P_market_clearing).",
            "provenance": "CONDITIONAL", "rows": rows}


def export_sensitivity() -> dict:
    rows = []
    for r in csv.DictReader((PROCESSED / "m2_2" / "sensitivity.csv").open(encoding="utf-8")):
        rows.append({"basis": r["basis"], "parameter": r["parameter"], "value": num(r["value"]),
                     "provenance": r["provenance"], "fee_eur": num(r["fee_eur"]),
                     "first_reached": r["first_reached"] or None,
                     "feasible_every_month_from": r["feasible_every_month_from"] or None})
    return {"label": "M2.2 one-at-a-time sensitivity of first-reached months (No events scenario). Each row varies one "
                     "ASSUMED parameter from the reference; CONDITIONAL, not a forecast.",
            "provenance": "CONDITIONAL", "rows": rows}


def main() -> None:
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m3_bridge

    parser = argparse.ArgumentParser(description="Export the frontend data contract.")
    parser.add_argument("--m3", type=Path, default=ROOT / "exports" / "v2",
                        help="Folder with the M3 exports (QUANT_DATA_CONTRACT.md); skipped when absent")
    args = parser.parse_args()
    print(f"Exporting frontend data contract v{CONTRACT_VERSION} from {ROOT}")
    m3 = None
    if (args.m3 / "metadata.json").exists():
        m3, ensemble = m3_bridge.build(args.m3, ROOT)
        print(f"  M3: {m3['source']['statistics_recomputed']} statistics and {m3['source']['ensemble_checks']} ensemble "
              f"checks recomputed; shared M2 inputs verified: {len(m3['source']['shared_inputs_verified'])}")
        write_json("m3_paths.json", m3)
        write_json("m3_ensemble.json", ensemble)
    elif (OUT / "m3_paths.json").exists():
        # Keep the committed, already-verified M3 export rather than deleting it (it is not rebuilt from data/processed).
        m3 = json.loads((OUT / "m3_paths.json").read_text(encoding="utf-8"))
        print(f"  M3: no exports at {args.m3}; keeping existing m3_paths.json (engine {m3['source']['commit']})")
    else:
        print(f"  M3: no exports at {args.m3}; m3_paths.json not produced")
    engine = None
    if all((args.m3 / f"{d}.json").exists() for d in m3_bridge.ENGINE_DATASETS):
        engine = m3_bridge.build_engine(args.m3)
        print(f"  engine: {engine['source']['integrity_checks']} integrity checks passed; "
              f"{len(engine['manifest']['modules'])} modules, {len(engine['manifest']['edges'])} data-flow edges")
        write_json("engine.json", engine)
        if (args.m3 / f"{m3_bridge.POINTS_DATASET}.json").exists():
            points = m3_bridge.build_engine_points(args.m3, engine)
            print(f"  engine points: {points['source']['integrity_checks']} integrity checks passed; "
                  f"{len(points['points'])} points x {len(points['sets'])} sets")
            write_json("engine_points.json", points)
        if all((args.m3 / f"{d}.json").exists() for d in m3_bridge.SD_DATASETS):
            sd = m3_bridge.build_engine_sd(args.m3, engine)
            print(f"  engine SD: {sd['source']['integrity_checks']} integrity checks passed; "
                  f"{len(sd['paths']['runs'])} default runs, verdict {sd['validation']['verdict']}")
            write_json("engine_sd.json", sd)
    elif (OUT / "engine.json").exists():
        print(f"  engine: no contract 2.1 datasets at {args.m3}; keeping existing engine.json")
        engine = True
    history, scenarios, life, market = export_history(), export_scenarios(), export_life(), export_market()
    write_json("sensitivity.json", export_sensitivity())
    write_json("history.json", history)
    write_json("scenarios.json", scenarios)
    write_json("life.json", life)
    write_json("market.json", market)
    write_json("meta.json", {
        "contract_version": CONTRACT_VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source_commit": git_commit(),
        "milestones": {"M2.1": "complete", "M2.2": "complete", "M2.3": "complete",
                       "M3": (("M3 v2 at " + str(m3['source']['commit'])
                               + (" + uncommitted changes" if m3['source'].get('uncommitted_changes') else ""))
                              if m3 else "not available")},
        "files": {"history.json": "M2.1 + M2.3 validation", "scenarios.json": "M2.2 deterministic paths",
                  "life.json": "M2.3 life x capital-rate sweep", "market.json": "M2 comparative statics",
                  "sensitivity.json": "M2.2 one-at-a-time sensitivity",
                  "m3_paths.json": "M3 default-setting analogue panel (exports/v2)" if m3 else None,
                  "m3_ensemble.json": ("M3 exhaustive scenario ensemble (exports/v2)"
                                       if m3 and (OUT / "m3_ensemble.json").exists() else None),
                  "engine.json": ("Engine manifest, grid variance decomposition and Sobol frontier sweep (exports/v2, "
                                  "contract 2.1)" if engine else None),
                  "engine_points.json": ("Point-level replay of the Sobol frontier sweep (exports/v2 frontier_points, "
                                         "contract 2.2)" if (OUT / "engine_points.json").exists() else None),
                  "engine_sd.json": ("M4a investment loop: SEC capex pattern check, forward SD runs, threshold regimes "
                                     "(exports/v2 family m4a_sd, contract 2.2)" if (OUT / "engine_sd.json").exists() else None)},
    })


if __name__ == "__main__":
    main()
