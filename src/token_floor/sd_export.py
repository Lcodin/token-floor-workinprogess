"""Rows for the three M4a exports (sd_paths, sd_regimes, sd_capex_validation); contract 2.2.0 (additive)."""
import csv
import json
from dataclasses import asdict, replace

from .sd import PARAMETERS, REGIME_NAMES, SDParams
from .sd_runs import all_runs, config, rule_from
from .sd_validation import LABEL, PROCESSED

VALIDATION_LIMITATIONS = (
    "Cash PP&E purchases; finance-lease additions are excluded (Microsoft finance-lease additions were about 30% of its cash capex in calendar 2025 and 34% in 2024 (this panel's supplementary "
    "series), not added). Meta's line is net of proceeds while Amazon's is gross purchases. Oracle's fiscal quarters end Aug/Nov/Feb/May, so its "
    "calendar quarter is offset by about one month. The five-company total is not AI compute capex.",
    "Criteria, data and results arrived in one uncommitted change, so 'declared before the hold-out was examined' is self-attested. "
    "For M5 the criteria will be committed before the hold-out is scored.",
    "alternative rows are declared-after or post-hoc specifications, not tests; they never change the official verdict or choose a parameter.")

SD_DATASETS = ("sd_paths", "sd_regimes", "sd_capex_validation")
SERIES = (("orders_usd", "orders"), ("capital_in_service_usd", "capital_in_service"),
          ("under_construction_usd", "under_construction"), ("completions_usd", "completions"),
          ("retirements_usd", "retirements"), ("capacity_baskets", "capacity_baskets"),
          ("demand_pressure", "demand_pressure"), ("perceived_pressure", "perceived_pressure"),
          ("utilization", "utilization"), ("price_usd_per_basket", "price_usd_per_basket"),
          ("unit_cost_owned_usd", "unit_cost_owned_usd"), ("planned_cost_owned_usd", "planned_cost_owned_usd"),
          ("unit_cost_rental_list_usd", "unit_cost_rental_list_usd"),
          ("unit_cost_rental_regime_usd", "unit_cost_rental_regime_usd"), ("margin", "margin"),
          ("efficiency_factor", "efficiency_factor"))
UNITS = {
    "orders_usd": "nominal USD/month (undeflated); ASSUMED identification: cash capex in the month equals orders (five-company scale)",
    "capital_in_service_usd": "USD of capital in service after the month's retirement, before its completions",
    "under_construction_usd": "USD under construction at the START of the month (sum of the three delay stages, before the month's orders and completions)",
    "completions_usd": "USD/month entering service", "retirements_usd": "USD/month leaving service (fixed economic life)",
    "capacity_baskets": "matched baskets per 30 days (M2 engine; capital times baskets per USD of capital)",
    "demand_pressure": "demand at the price-setting cost divided by capacity (dimensionless; above 1 = shortage)",
    "perceived_pressure": "first-order smooth of demand_pressure (regime state variable)",
    "utilization": "served / capacity (M2 market.settle), fraction",
    "price_usd_per_basket": "USD per basket, max(planned-load cost, clearing price) (M2 market module)",
    "unit_cost_owned_usd": "USD per basket at last month's utilization (M2 Owned basis)",
    "planned_cost_owned_usd": "USD per basket at the target utilization (price-setting cost)",
    "unit_cost_rental_list_usd": "USD per basket, Rental basis at last month's utilization, list price",
    "unit_cost_rental_regime_usd": "USD per basket, Rental basis with the regime's rental multiplier",
    "margin": "1 - realised unit cost / price (negative in a glut)", "efficiency_factor": "EfficiencyPath factor (ASSUMED 30%/yr)",
}


def sig6(value):
    return None if value is None else float(f"{value:.6g}")


def summary_row(summary):
    out = {k: sig6(v) for k, v in summary.items() if k != "overlay_2026"}
    out["overlay_2026"] = [{k: (v if k == "quarter" else sig6(v)) for k, v in o.items()} for o in summary["overlay_2026"]]
    return out


def sd_paths_limitations(paths):
    """Caveats for the sd_paths envelope, with numbers computed from the rows (never typed)."""
    totals = {}
    for p in paths:
        if p["variant"] == "default" and p["life_years"] == 4 and p["status"] == "ok":
            totals[p["sd_scenario_id"]] = p["summary"]["orders_2036_usd"]
    obs = next(p["summary"]["observed_calendar_2025_usd"] for p in paths if p["status"] == "ok")
    listing = "; ".join(f"{k} {v / 1e12:.2f}tn" for k, v in totals.items())
    return [
        "Deterministic System Dynamics scenarios on ASSUMED behavioural parameters and ASSUMED exogenous demand paths; not forecasts "
        "and not probabilities. Hold-out pattern check of the investment response: FAIL (sd_capex_validation); " + LABEL + ".",
        "Orders are unconstrained by financing, energy, grid or chip supply, and orders above operating cash flow are not checked. "
        f"2036 annual orders (life 4, default parameters, 12 months of orders): {listing}; the observed calendar-2025 five-company "
        f"capex total is {obs / 1e12:.2f}tn.",
        "SD USD is nominal and undeflated (unlike the M3 real 2026 EUR). The efficiency factor applies to every vintage; hardware "
        "price-performance per USD of new capex is omitted (omitted progress, not double counting). Scale: five-company capex panel; "
        "dimensionless ratios are scale-free.",
        "under_construction_usd is the pipeline at the START of the month (before that month's orders and completions).",
        "Steady-growth demand pressure stays above target because of the lags: gamma (tau_a + w tau_c) is a first-order approximation "
        "and understates; measured values are in summary.z_over_target_last_24_months. Shortage regimes under steady growth are a "
        "property of the ASSUMED rule, see sd_regimes.",
        "Fixed-life cohort retirement produces replacement-echo oscillation in demand pressure at the default 12-month adjustment time "
        "(it comes from exact delta retirement; smoothing the replacement term does not damp it). A distributed (Erlang-k) life is an "
        "untested optional variant."]


def sd_regimes_limitations(paths):
    ok = {p["run_id"]: p for p in paths if p["status"] == "ok"}
    bias = lambda sid: ok[f"{sid}|life4"]["summary"]["z_over_target_last_24_months"]
    z0 = [p["initial"]["z0"] for p in ok.values()]
    entry = 1.05 / .75
    n_short = sum(p["regime"][0] == "shortage" for p in ok.values())
    return [
        f"Persistent shortage under steady/fast growth is a property of the ASSUMED lag rule (end-of-horizon z_p/z* of {bias('steady'):.2f} "
        f"steady, {bias('fast'):.2f} fast, against a shortage-entry ratio of {entry:.2f}); {n_short} of {len(ok)} runs start in shortage "
        f"because z0 is solved from 2025Q4 capex (z0 range {min(z0):.3f}-{max(z0):.3f}); not an empirical finding.",
        "Thresholds, channel values and demand paths are ASSUMED; spells are month counts, never probabilities."]


def run_rows(runs=None):
    runs = runs or all_runs()
    cfg = config()
    rule = rule_from(cfg)
    paths, regimes = [], []
    for run in runs:
        res = run["result"]
        sc = cfg["scenarios"][run["scenario_id"]]
        base = dict(run_id=run["run_id"], sd_scenario_id=run["scenario_id"], variant=run["variant"],
                    parameter=run["parameter"], life_years=run["life_years"])
        params = run["params"]
        ok = "rows" in res
        initial = {k: sig6(v) for k, v in res["initial"].items()}
        paths.append(dict(
            **base, scenario_label=sc["label"], demand_growth=dict(base=sc["base"], overrides=sc["overrides"]),
            params={k: (v if isinstance(v, (int, str)) else float(v)) for k, v in asdict(params).items()},
            status="ok" if ok else "initial_condition_unreachable", error=None if ok else res["error"], initial=initial,
            series={name: [sig6(r[key]) for r in res["rows"]] for name, key in SERIES} if ok else None,
            regime=[r["regime"] for r in res["rows"]] if ok else None,
            allowance_pressure=[r["allowance_pressure"] for r in res["rows"]] if ok else None,
            stock_check={k: float(f"{v:.3g}") for k, v in res["stock_check"].items()} if ok else None,
            summary=summary_row(res["summary"]) if ok else None))
        if ok:
            labels = [f"{2026 + m // 12}-{m % 12 + 1:02d}" for m in range(len(res["rows"]))]
            sp = [dict(regime=s["regime"], start_month=labels[s["start"]], end_month=labels[s["end"]],
                       months=s["end"] - s["start"] + 1) for s in res["spells"]]
            seq = [r["regime"] for r in res["rows"]]
        else:
            sp, seq, labels = [], [], []
        regimes.append(dict(**base, status="ok" if ok else "initial_condition_unreachable", spells=sp,
                            months_in_regime={n: seq.count(n) for n in REGIME_NAMES} if ok else None,
                            switches=max(0, len(sp) - 1) if ok else None,
                            first_month_in_regime={n: (labels[seq.index(n)] if n in seq else None) for n in REGIME_NAMES}
                            if ok else None))
    rule_record = dict(variable="perceived_pressure (demand pressure z_p)", glut_enter=rule.glut_enter,
                       glut_exit=rule.glut_exit, shortage_exit=rule.shortage_exit, shortage_enter=rule.shortage_enter,
                       rental_multiplier=dict(zip(REGIME_NAMES, rule.rental_multiplier)),
                       allowance_pressure=dict(zip(REGIME_NAMES, rule.allowance_pressure)),
                       semantics="deterministic threshold switching with hysteresis; no probabilities; thresholds and "
                                 "channel values are ASSUMED")
    for r in regimes:
        r["rule"] = rule_record
    return paths, regimes


def validation_rows():
    record = json.loads((PROCESSED / "capex_validation.json").read_text(encoding="utf-8"))
    summary = json.loads((PROCESSED / "capex_summary.json").read_text(encoding="utf-8"))
    rows = [dict(kind="summary", label=LABEL, cutoff_quarter=record["cutoff_quarter"], cutoff_filed=record["cutoff_filed"],
                 n_calibration=record["n_calibration"], n_holdout=record["n_holdout"],
                 fitted={k: record["fitted"][k] for k in ("growth", "k_ratio", "sse", "first_orders", "max_filed_used")},
                 calibration_fit=record["calibration_fit"], holdout=record["holdout"],
                 direction_agreement=record["direction_agreement"],
                 baseline_direction_agreement=record["baseline_direction_agreement"], c3_note=record["c3_note"],
                 growth_path=record["growth_path"],
                 trend_annual_growth_calibration=record["trend_annual_growth_calibration"],
                 criteria=record["criteria"], verdict=record["verdict"],
                 coverage={s: {t: dict(found=len(v["found"]), missing=v["missing"]) for t, v in d.items()}
                           for s, d in summary["coverage"].items()},
                 revisions=summary["revisions"])]
    rows += [dict(kind="quarter", **{k: r[k] for k in ("quarter", "split", "observed_usd", "filed_max", "sd_usd",
                                                         "persistence_usd", "trend_usd")}) for r in record["rows"]]
    rows += [dict(kind="identification", **{k: r[k] for k in ("parameter", "unit", "range", "default", "points", "sse_spread",
                                                              "argmin_index", "minimum_interior", "status")})
             for r in record["identification"]]
    for a in record["alternatives"]:
        rows.append(dict(kind="alternative", **{k: a.get(k) for k in ("id", "label", "supply_line_form", "growth_used",
                                                                      "growth_source", "holdout", "direction_agreement", "sd_usd")}))
    with (PROCESSED / "capex_quarterly.csv").open(encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            rows.append(dict(kind="observed", ticker=r["ticker"], fiscal_label=r["fiscal_label"],
                             calendar_quarter=r["calendar_quarter"], period_start=r["period_start"],
                             period_end=r["period_end"], value_usd=int(r["value_usd"]), method=r["method"],
                             filed=r["filed"], filing_form=r["filing_form"], accession=r["accession"],
                             filing_url=r["filing_url"], retrieved=r["retrieved"], xbrl_tag=r["xbrl_tag"],
                             line_item_label=r["filing_line_item_label"] or None))
    return rows
