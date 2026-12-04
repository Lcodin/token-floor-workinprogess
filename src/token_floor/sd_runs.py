"""M4a forward runs 2026-01..2036-12 from an observed-capex initial state, and the exportable run records."""
import json
from dataclasses import replace

from .audit import load_comparisons
from .sd import (HORIZON, PARAMETERS, REGIME_NAMES, CostTables, DemandPath, RegimeRule, SDModel, SDParams, solve_initial,
                 spells, spin_up, summary_stats)
from .sd_validation import ROOT, load_panel
from .structural import BASE, profile_from_row

CONFIG = ROOT / "config/m4a.json"
FINAL_INITIAL_QUARTER = "2025Q4"   # last full calendar quarter before the 2026-01 start (initial state, not calibration)


def config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def rule_from(cfg):
    r = cfg["regimes"]
    return RegimeRule(r["glut_enter"], r["glut_exit"], r["shortage_exit"], r["shortage_enter"],
                      tuple(r["rental_multiplier"][n] for n in REGIME_NAMES),
                      tuple(r["allowance_pressure"][n] for n in REGIME_NAMES))


def monthly_orders(panel, last_quarter=FINAL_INITIAL_QUARTER):
    """2019-01 .. last_quarter monthly orders (USD): quarterly totals spread equally over three months."""
    out = []
    for r in panel:
        if r["quarter"] <= last_quarter:
            out += [r["total_usd"] / 3] * 3
    return out


def run_scenario(panel, cfg, scenario_id, params, rule, substeps=8):
    sc = cfg["scenarios"][scenario_id]
    row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
    tb = CostTables(profile_from_row(row), None, cfg["efficiency_annual_gain"], 0, HORIZON - 1, params)
    model = SDModel(tb, params, DemandPath(sc["base"], tuple(tuple(o) for o in sc["overrides"])), rule, substeps)
    orders = monthly_orders(panel)
    stages, comp = spin_up(orders, params.construction_delay, substeps)
    K0 = sum(comp[-params.life_months:])
    try:
        state, z0 = solve_initial(model, K0, stages, comp, orders[-1])
    except ValueError as err:
        return dict(error=str(err), initial=dict(capital_in_service_usd=K0, target_orders_usd=orders[-1]))
    rows = model.run(state, HORIZON)
    k = state["cum"]
    stock_check = dict(
        capital_identity_residual=(state["K"] - K0 - k["completions"] + k["retirements"]),
        pipeline_identity_residual=(sum(state["stages"]) - sum(stages) - k["orders"] + k["completions"]))
    by_q = {r["quarter"]: r["total_usd"] for r in panel}
    q = [sum(r["orders"] for r in rows[i:i + 3]) for i in range(0, 9, 3)]
    overlay = [dict(quarter=f"2026Q{i + 1}", observed_usd=by_q[f"2026Q{i + 1}"], sd_usd=q[i],
                    gap_usd=q[i] - by_q[f"2026Q{i + 1}"], gap_fraction=q[i] / by_q[f"2026Q{i + 1}"] - 1)
               for i in range(3) if f"2026Q{i + 1}" in by_q]
    obs_2025 = sum(v for k, v in by_q.items() if k.startswith("2025"))
    extra = dict(orders_2036_usd=sum(r["orders"] for r in rows[120:132]), observed_calendar_2025_usd=obs_2025,
                 overlay_2026=overlay,
                 z_over_target_last_24_months=sum(r["perceived_pressure"] for r in rows[-24:]) / 24 / params.target_utilization)
    return dict(rows=rows, initial=dict(capital_in_service_usd=K0, under_construction_usd=sum(stages),
                                        target_orders_usd=orders[-1], z0=z0), stock_check=stock_check,
                spells=spells([r["regime"] for r in rows]), summary={**summary_stats(rows), **extra})


def sensitivity_params(base):
    """One-at-a-time low/high of each behavioural parameter, others at default."""
    out = []
    for name, (low, high, default, *_rest) in PARAMETERS.items():
        out += [(name, "low", replace(base, **{name: low})), (name, "high", replace(base, **{name: high}))]
    return out


def all_runs(panel=None):
    panel = panel or load_panel()
    cfg = config()
    rule = rule_from(cfg)
    runs = []
    for sid in cfg["scenarios"]:
        for life in cfg["life_years"]:
            runs.append(dict(run_id=f"{sid}|life{life}", scenario_id=sid, variant="default", parameter=None,
                             life_years=life, params=SDParams(life_years=life),
                             result=run_scenario(panel, cfg, sid, SDParams(life_years=life), rule)))
    base = SDParams(life_years=cfg["sensitivity_life_years"])
    for name, side, params in sensitivity_params(base):
        sid = cfg["sensitivity_scenario"]
        runs.append(dict(run_id=f"{sid}|life{base.life_years}|{name}={side}", scenario_id=sid, variant=side, parameter=name,
                         life_years=base.life_years, params=params, result=run_scenario(panel, cfg, sid, params, rule)))
    for sid in cfg["pricing_sensitivity_scenarios"]:
        params = replace(base, pricing="variable_cost")
        runs.append(dict(run_id=f"{sid}|life{base.life_years}|pricing=variable_cost", scenario_id=sid,
                         variant="variable_cost_pricing", parameter="pricing", life_years=base.life_years, params=params,
                         result=run_scenario(panel, cfg, sid, params, rule)))
    return runs
