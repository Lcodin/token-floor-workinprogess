"""M3.1 Sobol space-filling sweep of continuous ASSUMED inputs: where do EUR 5 and EUR 10 monthly fees become feasible?

Scenario discovery over a declared box, never a probability. Every output is a "share of the swept space under the
uniform design measure; not a probability". The M3 v2 engine (`m3.run_settings`) is called unchanged; this module
only chooses points (fixed, unscrambled Sobol sequence, no seed), reads first-reached months and summarises regions.

Per scenario x basis (mainstream tier), every point sets one consumer/structural setting from the box and runs the
132-month path on the flat electricity anchor (no analogue replay: the energy multiplier varies the level directly).
Two measures are read from the same run: `cost_feasible` (the operator's own account: spend <= fee x (1 - margin),
with fixed resale discount d) and `commercial_feasible` under the contestable regime (an efficient entrant posts
(baskets x c + overhead) x (1 + m); its own account at margin 0). markup is inert for cost_feasible and the resale
discount is inert for commercial_feasible; capital rate and energy are inert on the Rental basis (tested).
"""
import json
from functools import lru_cache
from itertools import combinations

from . import m3
from .sobol import sobol

N_POINTS = 1024
THRESHOLDS = (5, 10)
MEASURES = ("cost_feasible", "commercial_feasible")
DEADLINES = ("2030-12", "2033-12", "2036-12")
BINS = 8
BOUNDARY_POINTS = 5
BISECTION_STEPS = 14
TIER = "mainstream"
LABEL = "share of the swept space, uniform design measure; not a probability"
# Order = Sobol dimension 1..6. Ranges are ASSUMED scenario inputs (DECISIONS #45).
DIMENSIONS = (
    dict(id="overhead_eur", low=.5, high=4., unit="real 2026 EUR/subscriber/30 days (mainstream tier)"),
    dict(id="resale_discount", low=0., high=.5, unit="fraction of unit cost, fixed d"),
    dict(id="contestable_markup", low=.1, high=1., unit="fraction, entrant cost-plus markup m"),
    dict(id="capital_rate_real", low=.03, high=.14, unit="real fraction/yr (Owned only)"),
    dict(id="energy_multiplier", low=.5, high=1.5, unit="multiple of the scenario electricity anchor, 0.082 USD/kWh (Owned only)"),
    dict(id="workload_scale", low=.5, high=2., unit="multiple of the tier's 100 human sessions and 5 agent jobs"),
)
IDS = tuple(d["id"] for d in DIMENSIONS)
INERT = {"cost_feasible": {"contestable_markup"}, "commercial_feasible": {"resale_discount"}}
OWNED_ONLY = {"capital_rate_real", "energy_multiplier"}


def deadline_index(label):
    year, month = label.split("-")
    return (int(year) - 2026) * 12 + int(month) - 1


def active_dimensions(measure, basis):
    return [d for d in IDS if d not in INERT[measure] and not (basis == "Rental" and d in OWNED_ONLY)]


def real_values(unit_point):
    """Map a unit-cube point to the declared ranges (exact affine map)."""
    return {d["id"]: d["low"] + u * (d["high"] - d["low"]) for d, u in zip(DIMENSIONS, unit_point)}


def _setting(config, values):
    tier = config["tiers"][TIER]
    return {"pricing_regime": "contestable_low_tier", "contestable_markup": values["contestable_markup"],
            "resale": "discount", "resale_discount": values["resale_discount"], "overhead": values["overhead_eur"],
            "human_sessions": tier["human_sessions"] * values["workload_scale"],
            "agent_jobs": tier["agent_jobs"] * values["workload_scale"]}


def _first_months(rows):
    """{(measure, fee): first month index with a True flag or None, unknown flag seen}."""
    out = {}
    for measure in MEASURES:
        for fee in THRESHOLDS:
            flags = [r[measure][str(fee)] for r in rows]
            first = next((i for i, f in enumerate(flags) if f is True), None)
            out[(measure, fee)] = (first, any(f is None for f in flags))
    return out


def evaluate_many(config, scenario_id, basis, unit_points):
    """First-reached month index (or None = not reached through 2036-12) per point, measure and fee."""
    values = [real_values(u) for u in unit_points]
    settings = [_setting(config, v) for v in values]
    if basis == "Rental":
        # Rental ignores the capital rate and electricity: one physical pass serves every setting.
        results = m3.run_settings(config, scenario_id, basis, TIER, settings)
    else:
        energy = m3.scenario_cfg(config, scenario_id, basis)["energy_usd_kwh"]
        results = [m3.run_settings(config, scenario_id, basis, TIER, [s],
                                   structural={"capital_rate": v["capital_rate_real"],
                                               "energy_usd_kwh": energy * v["energy_multiplier"]})[0]
                   for s, v in zip(settings, values)]
    return [_first_months(rows) for rows in results]


def feasible_by(first, deadline):
    return first is not None and first <= deadline_index(deadline)


def _distance2(a, b, axes):
    return sum((a[i] - b[i]) ** 2 for i in axes)


def _bisect(config, scenario_id, basis, measure, fee, deadline, feasible, infeasible, axes):
    """Bisect the segment feasible -> infeasible in unit coordinates of the active axes (others at the midpoint).
    Returns the final (feasible side, infeasible side) pair, within |segment| / 2^BISECTION_STEPS. A crossing of the
    segment, not necessarily the only boundary."""
    lo, hi = list(feasible), list(infeasible)
    for _ in range(BISECTION_STEPS):
        mid = [(a + b) / 2 for a, b in zip(lo, hi)]
        first = evaluate_many(config, scenario_id, basis, [mid])[0][(measure, fee)][0]
        if feasible_by(first, deadline):
            lo = mid
        else:
            hi = mid
    return lo, hi


def _boundary_points(config, scenario_id, basis, measure, fee, deadline, unit_points, flags, axes):
    good = [i for i, f in enumerate(flags) if f]
    bad = [i for i, f in enumerate(flags) if not f]
    if not good or not bad:
        return []
    pairs = []
    for g in good:
        nearest = min(bad, key=lambda b: (_distance2(unit_points[g], unit_points[b], axes), b))
        pairs.append((_distance2(unit_points[g], unit_points[nearest], axes), g, nearest))
    pairs.sort()
    chosen, seen = [], set()
    for _, g, b in pairs:
        if b in seen:
            continue  # one boundary point per distinct infeasible neighbour
        seen.add(b)
        chosen.append((g, b))
        if len(chosen) == BOUNDARY_POINTS:
            break
    out = []
    for g, b in chosen:
        mid = [.5] * len(DIMENSIONS)
        start = [unit_points[g][i] if i in axes else mid[i] for i in range(len(DIMENSIONS))]
        end = [unit_points[b][i] if i in axes else mid[i] for i in range(len(DIMENSIONS))]
        lo, hi = _bisect(config, scenario_id, basis, measure, fee, deadline, start, end, axes)
        pick = lambda u: {IDS[i]: real_values(u)[IDS[i]] for i in axes}
        out.append(dict(feasible_side=pick(lo), infeasible_side=pick(hi),
                        normalized_gap=_distance2(lo, hi, axes) ** .5))
    return out


def _pair_tables(values, flags, axes):
    tables = []
    for xi, yi in combinations(axes, 2):
        x, y = IDS[xi], IDS[yi]
        lo, span = DIMENSIONS[xi]["low"], DIMENSIONS[xi]["high"] - DIMENSIONS[xi]["low"]
        bins = [dict(x_low=lo + span * b / BINS, x_high=lo + span * (b + 1) / BINS, n_points=0, n_feasible=0,
                     y_min_feasible=None, y_max_feasible=None) for b in range(BINS)]
        for v, ok in zip(values, flags):
            b = min(BINS - 1, int((v[x] - lo) / span * BINS))
            row = bins[b]
            row["n_points"] += 1
            if ok:
                row["n_feasible"] += 1
                row["y_min_feasible"] = v[y] if row["y_min_feasible"] is None else min(row["y_min_feasible"], v[y])
                row["y_max_feasible"] = v[y] if row["y_max_feasible"] is None else max(row["y_max_feasible"], v[y])
        tables.append(dict(x=x, y=y, bins=bins))
    return tables


@lru_cache(maxsize=4)
def _sweep_cached(config_json, scenario_id, basis, n):
    config = json.loads(config_json)
    unit_points = sobol(n, len(DIMENSIONS))
    return unit_points, evaluate_many(config, scenario_id, basis, unit_points)


def sweep_rows(config, scenario_id, basis, n=N_POINTS):
    """One summary row per measure x fee x deadline for one scenario x basis (mainstream tier)."""
    unit_points, firsts = _sweep_cached(json.dumps(config, sort_keys=True), scenario_id, basis, n)
    values = [real_values(u) for u in unit_points]
    rows = []
    for measure in MEASURES:
        axes = [IDS.index(d) for d in active_dimensions(measure, basis)]
        for fee in THRESHOLDS:
            unknown = sum(f[(measure, fee)][1] for f in firsts)
            for deadline in DEADLINES:
                flags = [feasible_by(f[(measure, fee)][0], deadline) for f in firsts]
                feasible = [v for v, ok in zip(values, flags) if ok]
                names = [IDS[i] for i in axes]
                box = ({d: [min(v[d] for v in feasible), max(v[d] for v in feasible)] for d in names}
                       if feasible else None)
                rows.append(dict(
                    scenario_id=scenario_id, basis=basis, tier_id=TIER, measure=measure, threshold_eur=float(fee),
                    deadline=deadline, n_points=n, n_feasible=len(feasible),
                    share_of_swept_space=len(feasible) / n, label=LABEL, n_points_with_unknown_months=unknown,
                    active_dimensions=names,
                    inert_dimensions=[d for d in IDS if d not in names],
                    feasible_minimal_box=box,
                    pair_frontiers=_pair_tables(values, flags, axes),
                    boundary_points=_boundary_points(config, scenario_id, basis, measure, fee, deadline,
                                                     unit_points, flags, axes)))
    return rows


def sig4(value):
    return float(f"{value:.4g}")


def design_row():
    """Shared point design: the 1,024 Sobol points in natural units (4 significant digits), engine order. Identical
    for every scenario, basis, measure, fee and deadline (inert dimensions are still listed)."""
    values = [real_values(u) for u in sobol(N_POINTS, len(DIMENSIONS))]
    return dict(kind="design", n_points=N_POINTS, dimensions=list(IDS),
                units={d["id"]: d["unit"] for d in DIMENSIONS},
                points=[[sig4(v[d]) for d in IDS] for v in values],
                note="Coordinates rounded to 4 significant digits for display; feasibility was computed from unrounded values.")


def point_rows(config, scenario_id, basis, n=N_POINTS):
    """Per measure x fee: first-reached month index (0 = 2026-01, null = not reached through 2036-12) for every sweep point,
    and per deadline the feasible flags as a 0/1 string in point order. Same sweep as sweep_rows (shared cache)."""
    _, firsts = _sweep_cached(json.dumps(config, sort_keys=True), scenario_id, basis, n)
    rows = []
    for measure in MEASURES:
        for fee in THRESHOLDS:
            first = [f[(measure, fee)][0] for f in firsts]
            flags = {d: "".join("1" if feasible_by(x, d) else "0" for x in first) for d in DEADLINES}
            rows.append(dict(kind="set", scenario_id=scenario_id, basis=basis, tier_id=TIER, measure=measure,
                             threshold_eur=float(fee), first_reached_month_index=first, feasible_by_deadline=flags,
                             n_feasible={d: flags[d].count("1") for d in DEADLINES}))
    return rows


def design(config):
    """Dataset-level design record (exported in metadata)."""
    return dict(sequence="Sobol, unscrambled, Joe-Kuo new-joe-kuo-6.21201 direction numbers, Gray-code order, "
                         "point 0 = origin, no seed", n_points=N_POINTS, tier_id=TIER, thresholds_eur=list(THRESHOLDS),
                deadlines=list(DEADLINES), measures=list(MEASURES), bins_per_pair=BINS,
                boundary_points_per_set=BOUNDARY_POINTS, bisection_steps=BISECTION_STEPS,
                dimensions=[dict(d, classification="ASSUMED") for d in DIMENSIONS],
                pricing_regime="contestable_low_tier (entrant overhead = swept overhead)",
                electricity="flat scenario anchor x energy multiplier (no analogue replay)",
                share_semantics=LABEL)
