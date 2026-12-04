"""M3.1 exact factorial variance decomposition of the declared M3 v2 ensemble grid (pricing x resale x overhead x window).

Variation WITHIN the declared box: equal weights on every grid point, no sampling, no probabilities. A share says how
much of the spread of an outcome over the declared grid is associated with a grid dimension (or a pair of them); it
describes the grid design, not uncertainty in the world.

Outcomes per case (scenario x basis x tier): the December 2036 sustainable fee and commercial price (real 2026 EUR),
and four "reached by 2036-12" indicators (EUR 5 and EUR 10, cost_feasible and commercial_feasible). A first-reached
month is only defined where the threshold is reached, so "never" is its own category: the indicator is decomposed
exactly, and the month is described by per-level tables (never kept separate, nothing imputed).
"""
from . import anova
from .simulator import month_label

FEES = (5, 10)
MEASURES = ("cost_feasible", "commercial_feasible")
NUMERIC = (("sustainable_fee_2036_12", "sustainable_fee_eur"), ("commercial_fee_2036_12", "commercial_fee_eur"))
FACTORS = ("pricing", "resale", "overhead", "window")
SCOPE_FACTOR = {"pooled": "pricing", "sticky": "anchor_path_variant", "contestable": "contestable_markup"}
LABEL = ("share of the variance of the declared, equally weighted grid; describes the grid design, not uncertainty "
         "in the world; not a probability")


POOLED_NOTE = ("; pooled scope: regimes weighted 5:3 by declared variant count (#42 caveat), so prefer the sticky and "
               "contestable scopes")


def month_index(label):
    return None if label is None else (int(label[:4]) - 2026) * 12 + int(label[5:7]) - 1


def outcome_ids():
    ids = [name for name, _ in NUMERIC]
    ids += [f"reached_by_2036_12.{m}.{fee}" for m in MEASURES for fee in FEES]
    return ids


def extract(months, summaries):
    """Per grid point: Dec 2036 fees and first-reached month index per measure/fee (None = never through 2036-12)."""
    last = months[-1]
    first = {(t["measure"], int(t["threshold_eur"])): month_index(t["first_reached"]) for t in summaries
             if t["measure"] in MEASURES and int(t["threshold_eur"]) in FEES}
    return dict(sustainable_fee_eur=last["sustainable_fee_eur"], commercial_fee_eur=last["commercial_fee_eur"],
                first=first)


def _term_name(axes, names):
    return " x ".join(names[a] for a in axes)


def _round(value):
    return None if value is None else float(f"{value:.6g}")


def _decompose_row(values, names, level_ids, group_of_level=None):
    """Decompose one outcome over the grid. values: {index tuple: number}; names: factor names per axis."""
    shape = tuple(len(l) for l in level_ids)
    result = anova.decompose(values, shape)
    variance = result["variance"]
    if abs(result["identity_gap"]) > 1e-9 * max(variance, 1e-300):
        raise ValueError("Variance decomposition does not sum to the total variance")
    if variance <= 1e-20 * result["mean"] ** 2:
        variance = 0.  # identical values up to rounding of the mean: no variance to decompose
    status = "decomposed" if variance > 0 else "zero_variance"
    # Components below 1e-12 of the total variance are floating-point residue of an exactly zero term (the outcome
    # cannot depend on that dimension by construction): reported as 0.0.
    tiny = 1e-12 * variance
    clean = lambda v: 0. if variance == 0 or v < tiny else v
    share = (lambda v: _round(clean(v) / variance)) if variance > 0 else (lambda v: None)
    _round_clean = lambda v: _round(clean(v))
    terms, higher = [], 0.
    for axes, v in sorted(result["terms"].items(), key=lambda kv: (len(kv[0]), kv[0])):
        if len(axes) <= 2:
            terms.append(dict(terms=[names[a] for a in axes], order=len(axes), variance=_round_clean(v), share=share(v)))
        else:
            higher += v
    out = dict(status=status, mean=_round(result["mean"]), total_variance=_round(variance), terms=terms,
               higher_order=dict(order="3 and 4", variance=_round_clean(higher), share=share(higher)),
               level_means=[dict(factor=names[a], levels=[dict(level=l, mean=_round(m))
                                                          for l, m in zip(level_ids[a], result["marginal_means"][a])])
                            for a in range(len(names))])
    if group_of_level is not None and variance > 0:
        split = anova.split_main_effect(result["marginal_means"][0], result["mean"], group_of_level)
        out["pricing_main_effect_split"] = dict(
            between_regime=dict(variance=_round_clean(split["between"]), share=share(split["between"])),
            within_regime={g: dict(variance=_round_clean(v), share=share(v)) for g, v in sorted(split["within"].items())})
    return out


def _first_by_level(points, names, level_ids, measure_key):
    """Per factor level: grid points, never-reached count, and min/median/max first-reached month among reached."""
    tables = []
    for axis, name in enumerate(names):
        levels = []
        for li, level in enumerate(level_ids[axis]):
            firsts = [p["first"][measure_key] for idx, p in points.items() if idx[axis] == li]
            reached = sorted(f for f in firsts if f is not None)
            levels.append(dict(
                level=level, n_points=len(firsts), n_never=len(firsts) - len(reached),
                first_min=month_label(reached[0]) if reached else None,
                first_lower_median=month_label(reached[(len(reached) - 1) // 2]) if reached else None,
                first_max=month_label(reached[-1]) if reached else None))
        tables.append(dict(factor=name, levels=levels))
    return tables


def case_rows(config, dim, points, window_labels):
    """Rows for one case. points: {(pricing i, resale j, overhead k, window position l): extract(...) dict};
    window_labels: one label per window position (the analogue start years)."""
    spec = config["ensemble"]
    pricing = [p["id"] for p in spec["pricing"]]
    regimes = [p["pricing_regime"] for p in spec["pricing"]]
    resale = [r["id"] for r in spec["resale"]]
    overhead = [f"oh{m:g}" for m in spec["overhead_multiplier"]]
    window_levels = [str(w) for w in window_labels]
    scopes = {"pooled": [i for i in range(len(pricing))],
              "sticky": [i for i, r in enumerate(regimes) if r == "sticky"],
              "contestable": [i for i, r in enumerate(regimes) if r == "contestable_low_tier"]}
    rows = []
    for scope, keep in scopes.items():
        remap = {old: new for new, old in enumerate(keep)}
        sub = {(remap[i], j, k, l): p for (i, j, k, l), p in points.items() if i in remap}
        names = [SCOPE_FACTOR[scope], "resale", "overhead", "window"]
        level_ids = [[pricing[i] for i in keep], resale, overhead, window_levels]
        group = [regimes[i] for i in keep] if scope == "pooled" else None
        for outcome in outcome_ids():
            if outcome in dict(NUMERIC):
                key = None
                field = dict(NUMERIC)[outcome]
                raw = {idx: p[field] for idx, p in sub.items()}
                kind, unit, threshold, measure = "numeric", "real 2026 EUR/subscriber/30 days", None, None
            else:
                _, measure, fee = outcome.split(".")
                key = (measure, int(fee))
                raw = {idx: p["first"][key] is not None for idx, p in sub.items()}
                kind, unit, threshold = "indicator_reached_by_2036_12", "0/1 (1 = first-reached month exists)", float(fee)
                raw = {idx: float(v) for idx, v in raw.items()}
            missing = sum(v is None for v in raw.values())
            base = dict(**dim, scope=scope, outcome=outcome, outcome_kind=kind, unit=unit, measure=measure,
                        threshold_eur=threshold, n_points=len(raw), n_missing=missing,
                        factors=[dict(factor=n, levels=l) for n, l in zip(names, level_ids)],
                        label=LABEL + POOLED_NOTE if scope == "pooled" else LABEL)
            if missing:
                # Never imputed: a grid with unknown points has no exact decomposition.
                base.update(status="undefined_missing_values", mean=None, total_variance=None, terms=[],
                            higher_order=None, level_means=[])
            else:
                base.update(_decompose_row(raw, names, level_ids, group))
            base["first_reached_by_level"] = (_first_by_level(sub, names, level_ids, key)
                                              if key is not None and scope == "pooled" else None)
            rows.append(base)
    return rows
