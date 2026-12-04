"""M4a capex pattern check: calibrate on filings up to a declared cutoff, report the hold-out.

LABEL (must accompany every result): pattern check on OBSERVED aggregate hyperscaler capex, not empirical validation of
any 2026-2036 outcome.

Declared before the hold-out was examined (reports/M4a_validation.md):
- CUTOFF: a quarter enters calibration only if its calendar quarter is <= CUTOFF_QUARTER AND the last filing needed to
  form the five-company total was filed on or before CUTOFF_FILED. Everything later is hold-out and is never read by
  `calibrate` (it filters, then asserts).
- Fitted (initial conditions of the history run): annual demand growth g and capital-to-orders ratio k = K_init / O_init
  (months). Behavioural parameters (SDParams) stay at their ASSUMED defaults unless `identification` says the
  calibration window identifies them (rule below); they are never tuned on the hold-out.
- Objective: sum of squared log errors of quarterly total capex over the calibration quarters.
- Baselines fitted on the same window: persistence (last calibration quarter) and a log-linear trend.
- Criteria: C1 hold-out MAPE of the SD run <= 25%; C2 SD MAPE below both baselines; C3 quarter-on-quarter direction
  matches in at least 80% of hold-out quarters. PASS needs all three; otherwise FAIL. Never relaxed.
- Identification rule: a parameter is reported WEAKLY IDENTIFIED only if re-fitting (g, k) at five values across its ASSUMED
  range changes the calibration SSE by more than 20% (max/min - 1) and the minimum is not at a range edge. Otherwise
  NOT IDENTIFIED and it stays ASSUMED.
"""
import csv
import json
import math
from dataclasses import replace
from pathlib import Path

from .audit import load_comparisons
from .sd import PARAMETERS, CostTables, DemandPath, RegimeRule, SDModel, SDParams, solve_initial, spin_up
from .structural import BASE, profile_from_row

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/processed/m4a"
CUTOFF_QUARTER = "2024Q4"
CUTOFF_FILED = "2025-03-31"
FIRST_QUARTER = "2019Q1"
HISTORY_FIRST_MONTH = -84          # 2019-01 relative to 2026-01
G_BOUNDS = (-.2, 1.5)              # fitted annual demand growth search bounds
LNK_BOUNDS = (math.log(3.), math.log(600.))
OFFICIAL_SUBSTEPS = 4              # the pre-declared official path is pinned at 4 Euler substeps (N2); forward runs use 8
EFFICIENCY_GAIN = .3               # ASSUMED, same as the M2.2 illustrative baseline
C1_MAPE, C3_AGREE, IDENT_TOL = .25, .8, .20
LABEL = "pattern check, not empirical validation of 2026-2036 outcomes"


def quarter_index(q):
    return int(q[:4]) * 4 + int(q[5]) - 1


def load_panel(path=PROCESSED / "capex_quarterly.csv"):
    """Five-company calendar-quarter totals with the filing date that completed each total. A quarter is kept only
    when all five companies report it (never a partial sum)."""
    by_q = {}
    with Path(path).open(encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            by_q.setdefault(r["calendar_quarter"], {})[r["ticker"]] = r
    tickers = sorted({t for d in by_q.values() for t in d})
    out = []
    for q in sorted(by_q):
        got = by_q[q]
        if len(got) == len(tickers):
            out.append(dict(quarter=q, total_usd=float(sum(int(got[t]["value_usd"]) for t in tickers)),
                            filed=max(got[t]["filed"] for t in tickers), tickers=tickers))
    return out


def is_calibration(row, cutoff_quarter=CUTOFF_QUARTER, cutoff_filed=CUTOFF_FILED):
    return row["quarter"] <= cutoff_quarter and row["filed"] <= cutoff_filed


def split(panel, cutoff_quarter=CUTOFF_QUARTER, cutoff_filed=CUTOFF_FILED):
    cal = [r for r in panel if is_calibration(r, cutoff_quarter, cutoff_filed)]
    hold = [r for r in panel if not is_calibration(r, cutoff_quarter, cutoff_filed)]
    return cal, hold


def declared_params():
    """SDParams of the pre-declared official check: the legacy supply-line form (DECISIONS #51, #54)."""
    return SDParams(supply_line_form="legacy")


_TABLES = {}


def tables(life_years, capital_rate=0., gain=EFFICIENCY_GAIN, last_month=8):
    key = (life_years, capital_rate, gain, last_month)
    if key not in _TABLES:
        row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
        _TABLES[key] = CostTables(profile_from_row(row), None, gain, HISTORY_FIRST_MONTH, last_month,
                                  SDParams(life_years=life_years, capital_rate=capital_rate))
    return _TABLES[key]


def history_quarterly(params, growth, k_ratio, first_orders, months, rule=None):
    """History run from 2019-01: K_init = k * O_init with uniform pre-existing vintages, pipeline in steady state at
    O_init, initial demand pressure z0 solved so that the rule reproduces O_init in month 0 (an initial condition).
    Returns monthly rows, or None when the rule cannot reproduce O_init."""
    tb = tables(params.life_years, params.capital_rate)
    model = SDModel(tb, params, DemandPath(growth), rule, OFFICIAL_SUBSTEPS)
    K0, Lm, T = k_ratio * first_orders, params.life_months, params.construction_delay / 3
    comp = [K0 / Lm] * Lm
    try:
        s, _ = solve_initial(model, K0, [first_orders * T] * 3, comp, first_orders)
    except ValueError:
        return None  # the rule cannot reproduce the first observed order rate: infeasible initial condition
    return model.run(s, months)


def quarter_sums(rows):
    if rows is None:
        return None
    return [sum(r["orders"] for r in rows[i:i + 3]) for i in range(0, len(rows) - len(rows) % 3, 3)]


def sse(model_q, obs_q):
    if model_q is None:
        return float("inf")
    return sum(math.log(max(m, 1e-6 * o) / o) ** 2 for m, o in zip(model_q, obs_q))


def fit(params, cal_panel, months_total, rule=None, rounds=6, size=11):
    """Deterministic nested-grid minimisation over (g, ln k) of the calibration SSE. Only `cal_panel` is read."""
    obs = [r["total_usd"] for r in cal_panel]
    first = obs[0] / 3
    n = 3 * len(obs)
    (g_lo, g_hi), (k_lo, k_hi) = G_BOUNDS, LNK_BOUNDS
    best = None
    for _ in range(rounds):
        for i in range(size):
            g = g_lo + (g_hi - g_lo) * i / (size - 1)
            for j in range(size):
                lk = k_lo + (k_hi - k_lo) * j / (size - 1)
                value = sse(quarter_sums(history_quarterly(params, g, math.exp(lk), first, n, rule)), obs)
                if best is None or value < best[0] - 1e-15:
                    best = (value, g, lk)
        wg, wk = (g_hi - g_lo) * .25, (k_hi - k_lo) * .25
        g_lo, g_hi = max(G_BOUNDS[0], best[1] - wg), min(G_BOUNDS[1], best[1] + wg)
        k_lo, k_hi = max(LNK_BOUNDS[0], best[2] - wk), min(LNK_BOUNDS[1], best[2] + wk)
    return dict(sse=best[0], growth=best[1], k_ratio=math.exp(best[2]), first_orders=first)


def calibrate(panel, params, months_total, rule=None):
    """Filters to the declared cutoff, fits, and asserts nothing later was used."""
    cal, _ = split(panel)
    if not cal or max(r["quarter"] for r in cal) > CUTOFF_QUARTER or max(r["filed"] for r in cal) > CUTOFF_FILED:
        raise ValueError("Calibration set violates the declared cutoff")
    result = fit(params, cal, months_total, rule)
    result["used_quarters"] = [r["quarter"] for r in cal]
    result["max_filed_used"] = max(r["filed"] for r in cal)
    return result


def forecast_quarters(params, fitted, n_quarters, rule=None):
    return quarter_sums(history_quarterly(params, fitted["growth"], fitted["k_ratio"], fitted["first_orders"],
                                          3 * n_quarters, rule))


def baselines(cal_panel, n_hold):
    """Persistence and log-linear trend fitted on the calibration window only."""
    y = [math.log(r["total_usd"]) for r in cal_panel]
    n = len(y)
    xs = list(range(n))
    mx, my = sum(xs) / n, sum(y) / n
    slope = sum((x - mx) * (v - my) for x, v in zip(xs, y)) / sum((x - mx) ** 2 for x in xs)
    intercept = my - slope * mx
    persistence = [cal_panel[-1]["total_usd"]] * n_hold
    trend = [math.exp(intercept + slope * (n + i)) for i in range(n_hold)]
    return dict(persistence=persistence, trend=trend, trend_annual_growth=math.exp(4 * slope) - 1)


def metrics(pred, obs):
    err = [p - o for p, o in zip(pred, obs)]
    return dict(rmse_usd=math.sqrt(sum(e * e for e in err) / len(err)),
                mape=sum(abs(e) / o for e, o in zip(err, obs)) / len(err),
                mean_log_error=sum(math.log(p / o) for p, o in zip(pred, obs)) / len(err))


def declines(series):
    return [i for i in range(1, len(series)) if series[i] < series[i - 1]]


def direction_agreement(pred, obs, last_cal_obs):
    p, o = [last_cal_obs] + list(pred), [last_cal_obs] + list(obs)
    hits = sum((p[i] > p[i - 1]) == (o[i] > o[i - 1]) for i in range(1, len(p)))
    return hits / len(pred)


def pattern_check(panel, params=None, rule=None):
    """Calibrate at the cutoff and score the hold-out. Returns the full record (quarterly rows, metrics, verdict)."""
    params = params or declared_params()
    cal, hold = split(panel)
    n_total = len(cal) + len(hold)
    fitted = calibrate(panel, params, 3 * len(cal), rule)
    model_q = forecast_quarters(params, fitted, n_total, rule)
    base = baselines(cal, len(hold))
    obs_h = [r["total_usd"] for r in hold]
    sd_h = model_q[len(cal):]
    m = dict(sd=metrics(sd_h, obs_h), persistence=metrics(base["persistence"], obs_h), trend=metrics(base["trend"], obs_h))
    m_cal = metrics(model_q[:len(cal)], [r["total_usd"] for r in cal])
    agree = direction_agreement(sd_h, obs_h, cal[-1]["total_usd"])
    base_agree = {k: direction_agreement(base[k], obs_h, cal[-1]["total_usd"]) for k in ("persistence", "trend")}
    obs_all = [r["total_usd"] for r in cal + hold]
    path = dict(
        observed_growth_first_to_last_holdout=obs_h[-1] / obs_h[0] - 1, sd_growth_first_to_last_holdout=sd_h[-1] / sd_h[0] - 1,
        observed_annualised_growth_holdout=(obs_h[-1] / obs_h[0]) ** (4 / (len(obs_h) - 1)) - 1,
        sd_annualised_growth_holdout=(sd_h[-1] / sd_h[0]) ** (4 / (len(sd_h) - 1)) - 1,
        observed_qoq_declines=[(cal + hold)[i]["quarter"] for i in declines(obs_all)],
        sd_qoq_declines=[(cal + hold)[i]["quarter"] for i in declines(model_q)],
        observed_peak_quarter=(cal + hold)[max(range(len(obs_all)), key=obs_all.__getitem__)]["quarter"],
        sd_peak_quarter=(cal + hold)[max(range(len(model_q)), key=model_q.__getitem__)]["quarter"])
    criteria = dict(
        C1_sd_holdout_mape_at_most_25pct=m["sd"]["mape"] <= C1_MAPE,
        C2_sd_beats_both_baselines=m["sd"]["mape"] < min(m["persistence"]["mape"], m["trend"]["mape"]),
        C3_direction_agreement_at_least_80pct=agree >= C3_AGREE)
    rows = []
    for i, r in enumerate(cal + hold):
        in_cal = i < len(cal)
        rows.append(dict(quarter=r["quarter"], split="calibration" if in_cal else "holdout", observed_usd=r["total_usd"],
                         filed_max=r["filed"], sd_usd=model_q[i],
                         persistence_usd=None if in_cal else base["persistence"][i - len(cal)],
                         trend_usd=None if in_cal else base["trend"][i - len(cal)]))
    return dict(label=LABEL, cutoff_quarter=CUTOFF_QUARTER, cutoff_filed=CUTOFF_FILED, fitted=fitted,
                calibration_fit=m_cal, holdout=m, direction_agreement=agree,
                baseline_direction_agreement=base_agree,
                c3_note="C3 is uninformative here: the observed series never declines over the hold-out, so any rising path scores 100% and a flat path 0%.", growth_path=path,
                trend_annual_growth_calibration=base["trend_annual_growth"], criteria=criteria,
                verdict="PASS" if all(criteria.values()) else "FAIL", rows=rows,
                n_calibration=len(cal), n_holdout=len(hold))


def identification(panel, values=5, rule=None):
    """Re-fit (g, k) at `values` points across each behavioural parameter's ASSUMED range and apply the declared rule."""
    cal, hold = split(panel)
    n_total = len(cal) + len(hold)
    out = []
    for name, (low, high, default, unit, meaning) in PARAMETERS.items():
        grid = [low + (high - low) * i / (values - 1) for i in range(values)]
        points = []
        for v in grid:
            params = replace(declared_params(), **{name: v})
            fitted = calibrate(panel, params, 3 * len(cal), rule)
            model_q = forecast_quarters(params, fitted, n_total, rule)
            points.append(dict(value=v, calibration_sse=fitted["sse"], growth=fitted["growth"], k_ratio=fitted["k_ratio"],
                               holdout_mape=metrics(model_q[len(cal):], [r["total_usd"] for r in hold])["mape"]))
        sses = [p["calibration_sse"] for p in points]
        spread = max(sses) / min(sses) - 1 if min(sses) > 0 else None
        argmin = sses.index(min(sses))
        interior = 0 < argmin < len(points) - 1
        identified = spread is not None and spread > IDENT_TOL and interior
        out.append(dict(parameter=name, unit=unit, range=[low, high], default=default, points=points,
                        sse_spread=spread, argmin_index=argmin, minimum_interior=interior,
                        status="WEAKLY IDENTIFIED" if identified else "NOT IDENTIFIED (kept ASSUMED)"))
    return out


def monthly_orders_to(panel, last_quarter=CUTOFF_QUARTER):
    out = []
    for r in panel:
        if r["quarter"] <= last_quarter and r["filed"] <= CUTOFF_FILED:
            out += [r["total_usd"] / 3] * 3
    return out


def deployed_holdout(panel, params, growth, rule=None):
    """Hold-out under the DEPLOYED initialisation (the one the forward runs use): spin the pipeline up on observed capex
    through the cutoff, solve z0 so the rule reproduces the last pre-cutoff quarter, then run the hold-out months with
    demand growth `growth`. Quarterly USD for the hold-out quarters, or None if z0 is unreachable. Only calibration-window
    data are read. Declared after the official check; never used to choose g."""
    cal, hold = split(panel)
    orders = monthly_orders_to(panel)
    stages, comp = spin_up(orders, params.construction_delay, OFFICIAL_SUBSTEPS)
    start = HISTORY_FIRST_MONTH + len(orders)
    row = next(r for r in load_comparisons() if r["id"] == BASE["profile_id"])
    tb = CostTables(profile_from_row(row), None, EFFICIENCY_GAIN, start, 8, params)
    model = SDModel(tb, params, DemandPath(growth), rule, OFFICIAL_SUBSTEPS)
    try:
        state, _ = solve_initial(model, sum(comp[-params.life_months:]), stages, comp, orders[-1])
    except ValueError:
        return None
    return quarter_sums(model.run(state, 3 * len(hold)))


def alternatives(panel, official):
    """Post-hoc / declared-after alternative specifications. NOT tests: they never change the official verdict or choose a
    parameter; the official fitted g is reused unchanged."""
    cal, hold = split(panel)
    obs_h = [r["total_usd"] for r in hold]
    base = official["holdout"]
    out = []
    label = "declared-after alternative specification, not a test; the official verdict stands"
    for form in ("legacy", "anchored"):
        q = deployed_holdout(panel, SDParams(supply_line_form=form), official["fitted"]["growth"])
        out.append(dict(id=f"deployed_initialisation_{form}_rule", label=label,
                        supply_line_form=form, growth_used=official["fitted"]["growth"], growth_source="official fit (legacy history run)",
                        holdout=None if q is None else metrics(q, obs_h),
                        direction_agreement=None if q is None else direction_agreement(q, obs_h, cal[-1]["total_usd"]),
                        sd_usd=q))
    post = pattern_check(panel, SDParams(supply_line_form="anchored"))
    out.append(dict(id="post_hoc_anchored_rule_refit", label="post-hoc respecification (F2), not a test; g and K_init/O_init re-fitted on the calibration window only",
                    supply_line_form="anchored", growth_used=post["fitted"]["growth"], growth_source="re-fit on calibration window with the anchored rule",
                    holdout=post["holdout"]["sd"], direction_agreement=post["direction_agreement"],
                    sd_usd=[r["sd_usd"] for r in post["rows"] if r["split"] == "holdout"],
                    calibration_fit=post["calibration_fit"], k_ratio=post["fitted"]["k_ratio"], official_k_ratio=official["fitted"]["k_ratio"],
                    note="g coincides with the official fit only because both land on the same grid node; K_init/O_init differs (k_ratio vs official_k_ratio)"))
    return out
