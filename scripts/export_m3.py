"""Build the version 2 static quantitative interface (exports/v2) from frozen, local inputs."""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor import engine_manifest, frontier, grid_variance, m3, sd_export
from token_floor.structural import BASE

CONTRACT_VERSION = "2.2.0"
SD_MODEL_VERSION = json.loads((ROOT / "config/m4a.json").read_text(encoding="utf-8"))["sd_model_version"]
SCHEMA_VERSION = "2"
REAL = "real EUR at 2026 prices (euro-area HICP), net of VAT"
METRICS = ("unit_cost_eur", "sustainable_fee_eur", "commercial_fee_eur", "commercial_fee_nominal_eur",
           "resale_shortfall_eur", "subscriber_share_of_capacity",
           "capacity_baskets", "requested_baskets", "sessions_served", "jobs_served", "equilibrium_usd_per_basket")
PRICES = METRICS[:4]
UNITS = {
    "unit_cost_eur": f"{REAL} per matched basket",
    "sustainable_fee_eur": f"{REAL}/subscriber/30 days",
    "commercial_fee_eur": f"posted price, {REAL}/subscriber/30 days",
    "commercial_fee_nominal_eur": "posted price, nominal EUR of that month, net of VAT, per subscriber/30 days",
    "resale_shortfall_eur": f"{REAL}/subscriber/30 days charged for spare capacity resold below cost",
    "subscriber_share_of_capacity": "fraction of fleet capacity used by subscribers (requested / capacity)",
    "inference_eur": f"{REAL}/subscriber/30 days",
    "overhead_eur": f"{REAL}/subscriber/30 days",
    "capacity_baskets": "matched baskets/subscriber/30 days",
    "requested_baskets": "matched baskets/subscriber/30 days",
    "sessions_served": "human sessions/subscriber/30 days",
    "jobs_served": "agent jobs/subscriber/30 days",
    "equilibrium_usd_per_basket": "USD per matched basket at 2026 prices, theoretical M2 shadow price",
    "break_even_overhead_eur": f"{REAL}/subscriber/30 days: overhead at which the sustainable fee equals the fee",
    "threshold_eur": "real 2026 EUR/subscriber/30 days (commercial_feasible_nominal: nominal EUR)",
}
MODEL_SOURCES = ["config/m3.json", "config/m2.json", "config/m2_2_events.json",
                 "data/processed/m3/energy_windows.json", "data/processed/m1_2/gpt_oss_tail.csv",
                 "data/processed/m1_1/reference_costs.csv"]
CAUTION = ("Conditional on named ASSUMED scenario, tier and consumer settings. Spreads describe a finite library of 14 "
           "historical electricity analogues (CPI-deflated, equal ASSUMED weights). They carry no information about "
           "overall uncertainty and must not be shown as an uncertainty band; they are not probabilities. Money is "
           "real 2026 EUR net of VAT (HICP deflator) unless a field says nominal. Years are December snapshots.")
ENSEMBLE_CAUTION = ("Exhaustive enumeration of a declared ASSUMED grid, not a sample and not a probability "
                    "distribution. A share is the fraction of grid points (setting x analogue) meeting a condition; "
                    "it depends on which grid values were declared and must not be read as a likelihood. Real 2026 EUR "
                    "net of VAT; path values rounded to 4 significant digits, shares to 4 decimals; thresholds and shares are "
                    "computed from unrounded values.")
PANEL = ROOT / MODEL_SOURCES[3]
HISTORY_DIR = ROOT / "data/processed/m2_1"
FEES = ("5", "10", "20", "100")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def csv_rows(name):
    with (HISTORY_DIR / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def r4(value):
    return None if value is None else round(value, 4)


def sig4(value):
    """Four significant digits for the ensemble payload (thresholds and shares use unrounded values)."""
    return None if value is None else float(f"{value:.4g}")


def historical():
    prices = {r["id"]: r for r in csv_rows("prices.csv")}
    sources = {r["source"]: r for r in csv_rows("sources.csv")}
    access = defaultdict(list)
    for row in csv_rows("access.csv"):
        allowance = {k: v or None for k, v in row.items() if k != "id"}
        # Keep the page's wording; a numeric amount only when the page states a single number.
        allowance["amount_as_stated"] = allowance["amount"]
        try:
            allowance["amount"] = None if allowance["amount"] is None else float(allowance["amount"])
        except ValueError:
            allowance["amount"] = None
        access[row["id"]].append(allowance)
    rows = []
    for obs in csv_rows("observations.csv"):
        p = prices.get(obs["id"], {})
        s = sources[obs["source"]]
        rows.append(dict(id=obs["id"], plan_id=obs["plan_id"], date=obs["date"],
                         effective_date=obs["effective_date"] or None, region=obs["region"],
                         amount=float(p["amount"]) if p else None, currency=p.get("currency"),
                         frequency=p.get("frequency"), price_basis=p.get("price_basis"),
                         tax=s["tax"] or None, source_id=obs["source"],
                         source=s["archive_url"] or s["url"], retrieved=s["retrieved"],
                         confidence=s["confidence"], classification=s["provenance"],
                         notes=obs["notes"] or None, access=access[obs["id"]]))
    return rows


def percentile(data, q):
    if not data:
        return None
    index = (len(data) - 1) * q
    lo, hi = math.floor(index), math.ceil(index)
    return data[lo] + (data[hi] - data[lo]) * (index - lo)


def summary(values):
    data = sorted(v for v in values if v is not None)
    return dict(n=len(data), mean=fmean(data) if data else None, min=data[0] if data else None,
                p05=percentile(data, .05), p50=percentile(data, .5), p95=percentile(data, .95),
                max=data[-1] if data else None)


def annually(months):
    return [r for r in months if r["month"].endswith("-12")]


ANNUAL_FIELDS = ("year", *METRICS, "full_service", "capacity_short", "fee_premium_fraction", "cost_proximity",
                 "substitutability")
BANDS = ("10", "20", "30")
CASES = lambda config: [(s, b, t) for s in config["scenarios"] for b in ("Owned", "Rental") for t in config["tiers"]]


def first_dates(months, fees=("5", "10", "20")):
    out = {}
    for t in m3.threshold_summary(months):
        if str(int(t["threshold_eur"])) in fees and t["measure"] in ("cost_feasible", "commercial_feasible"):
            out.setdefault(t["measure"], {})[str(int(t["threshold_eur"]))] = dict(
                first_reached=t["first_reached"], last_infeasible=t["last_infeasible"])
    return out


def build(config, panel, count, seed, path_limit, evidence, geography):
    """Default-setting datasets. count=None enumerates every library window once (exact, default)."""
    if (count is not None and count < 1) or (path_limit is not None and path_limit < 0):
        raise ValueError("count must be positive and path-limit nonnegative")
    rows = defaultdict(list)
    rows["historical_prices"] = historical()
    rows["evidence"] = evidence["parameters"]
    rows["scenarios"] = [dict(id=k, scenario_id=k, **v, classification="ASSUMED") for k, v in config["scenarios"].items()]
    rows["tiers"] = [dict(id=k, tier_id=k, **v, classification="ASSUMED") for k, v in config["tiers"].items()]
    graph(rows, config, geography)
    reference = "balanced" if "balanced" in config["scenarios"] else next(iter(config["scenarios"]))
    for scenario, basis, tier in CASES(config):
        dim = dict(scenario_id=scenario, basis=basis, tier_id=tier)
        simulation = dict(count=count, seed=seed, panel=panel)
        base = list(m3.simulate(config, scenario, basis, tier, **simulation))
        total = len(base)
        targets = defaultdict(Counter)
        summaries = {}
        sample = []
        distinct = {}
        for i, months in base:
            window = months[0]["window_id"]
            if window not in summaries:
                summaries[window] = m3.threshold_summary(months)
            for target in summaries[window]:
                key = (target["measure"], target["threshold_eur"])
                payload = {k: v for k, v in target.items() if k not in ("measure", "threshold_eur")}
                targets[key][json.dumps(payload, sort_keys=True)] += 1
            annual = annually(months)
            sample.append(annual)
            if path_limit is None or i < path_limit:
                # Draws that replay the same historical window give identical paths: export each
                # distinct path once with its draw multiplicity (exactly equivalent, far smaller).
                if window not in distinct:
                    distinct[window] = dict(**dim, path_index=i, window_id=window, draws=0,
                                            annual=[{k: r[k] for k in ANNUAL_FIELDS} for r in annual])
                    rows["paths"].append(distinct[window])
                distinct[window]["draws"] += 1
        for (measure, threshold), histories in targets.items():
            rows["thresholds"].append(dict(**dim, measure=measure, threshold_eur=threshold, count=total,
                histories=[dict(**json.loads(k), draws=n) for k, n in sorted(histories.items())]))
        for points in zip(*sample, strict=True):
            year = points[0]["year"]
            metrics = {k: summary(r[k] for r in points) for k in METRICS}
            record = dict(**dim, year=year, snapshot_month=f"{year}-12", metrics=metrics, count=total,
                          full_service_draws=sum(r["full_service"] is True for r in points),
                          not_full_service_draws=sum(r["full_service"] is False for r in points),
                          unknown_service_draws=sum(r["full_service"] is None for r in points),
                          # AGENTS.md M3: posted fee within 10/20/30% above the sustainable fee with full
                          # service (availability). Capacity-short years count as known "not within" (QR4).
                          cost_proximity_draws={b: sum(r["cost_proximity"][b] is True for r in points) for b in BANDS},
                          cost_proximity_unknown_draws=sum(r["cost_proximity"]["10"] is None for r in points),
                          substitutability=None)
            rows["trajectories"].append(record)
            if year in (2026, 2036):
                rows["overview"].append(record)
            if year == 2036:
                for k in PRICES:
                    frequencies = Counter(r[k] for r in points if r[k] is not None)
                    rows["analogue_support"].append(dict(**dim, year=year, metric=k, count=total,
                        support=[dict(value=x, draws=n) for x, n in sorted(frequencies.items())]))
            components = sorted(set().union(*(r["costs_eur_per_basket"] for r in points)))
            rows["cost_breakdown"].append(dict(**dim, year=year,
                components_eur_per_basket={k: summary(r["costs_eur_per_basket"].get(k) for r in points)["mean"]
                                           for k in components},
                subscriber_account={k: summary(r[k] for r in points)["mean"]
                                    for k in ("inference_eur", "overhead_eur", "resale_shortfall_eur", "margin",
                                              "sustainable_fee_eur")}))
        break_even(rows, dim, [months for _, months in base])
        sensitivity(rows, dim, config)
        if scenario == reference:
            for event_id in config["events"]:
                adjusted = m3.simulate(config, scenario, basis, tier, extra_events=[event_id], **simulation)
                impacts(rows, dim, event_id, sample, adjusted)
            if basis == "Owned":
                sampler_check(rows, dim, config, panel, seed)
    return rows


def break_even(rows, dim, paths):
    """Overhead at which the sustainable fee equals each fee, per month (arrays 2026-01..2036-12): min and max over
    the analogues, rounded to 4 decimals. Null where capacity is short in every analogue."""
    low, high, short = {fee: [] for fee in FEES}, {fee: [] for fee in FEES}, []
    for month_rows in zip(*paths, strict=True):
        for fee in FEES:
            known = [r["break_even_overhead_eur"][fee] for r in month_rows
                     if r["break_even_overhead_eur"][fee] is not None]
            low[fee].append(r4(min(known)) if known else None)
            high[fee].append(r4(max(known)) if known else None)
        short.append(sum(r["capacity_short"] for r in month_rows))
    rows["break_even_overhead"].append(dict(**dim, first_month=paths[0][0]["month"], months=len(short), count=len(paths),
                                            min_eur=low, max_eur=high, capacity_short_draws=short))


def impacts(rows, dim, event_id, sample, adjusted):
    per_year = defaultdict(lambda: defaultdict(list))
    metrics = (*PRICES[:3], "capacity_baskets", "sessions_served", "jobs_served", "equilibrium_usd_per_basket")
    for (i, months), baseline in zip(adjusted, sample, strict=True):
        for before, after in zip(baseline, annually(months), strict=True):
            if (before["window_id"], before["month"]) != (after["window_id"], after["month"]):
                raise ValueError("Shock comparison requires identical historical draws and dates")
            for metric in metrics:
                a, b = before[metric], after[metric]
                if a is None or b is None:
                    continue
                per_year[before["year"]][metric].append((a, b, b - a, 100 * (b - a) / a if a else None))
    for year in range(2026, 2037):
        values = {}
        for metric in metrics:
            pairs = per_year[year][metric]
            values[metric] = dict(zip(("baseline", "adjusted", "absolute_delta", "percent_delta"),
                                      [summary(items)["mean"] for items in zip(*pairs)] if pairs else [None] * 4))
            values[metric]["n_pairs"] = len(pairs)
            values[metric]["n_percent"] = sum(pair[3] is not None for pair in pairs)
        rows["event_impacts"].append(dict(**dim, event_id=event_id, year=year, metrics=values))


def sensitivity_grid(config, scenario_id, tier_id):
    """One-at-a-time ASSUMED perturbations around the default setting (QR3)."""
    tier = config["tiers"][tier_id]
    rate = m3.scenario_cfg(config, scenario_id, "Owned")["capital_rate"]
    rent = BASE["rental_usd_gpu_hour"]
    return [("annual_speed_gain", 0), ("pass_through", 0), ("margin", .3), ("life_years", 3),
            ("overhead", tier["overhead"] * .5), ("overhead", tier["overhead"] * 2),
            ("model_rd_eur", 1.0), ("model_rd_eur", 3.0),
            ("subscribers", tier["subscribers"] * .5), ("subscribers", tier["subscribers"] * 2),
            ("eur_per_usd", .8), ("eur_per_usd", 1.0), ("energy_usd_kwh", .12),
            ("rental_usd_gpu_hour", round(rent * .7, 4)), ("rental_usd_gpu_hour", round(rent * 1.3, 4)),
            ("anchor", tier["anchor"] * .75), ("anchor", tier["anchor"] * 1.25),
            ("capital_rate", 0.0), ("capital_rate", round(rate + .03, 4)),
            ("resale_discount", .5), ("resale", "market"),
            ("resale_discount+fleet_sizing", "0.5, fleet_not_right_sized",
             {"resale_discount": .5, "fleet_sizing": "fleet_not_right_sized"}),
            ("resale+fleet_sizing", "market, fleet_not_right_sized",
             {"resale": "market", "fleet_sizing": "fleet_not_right_sized"}),
            ("hicp", .03), ("anchor_indexation", "real_constant"),
            ("anchor_indexation", "step_reset"), ("pricing_regime", "contestable_low_tier"),
            ("pricing_regime", "proportional")]


def sensitivity(rows, dim, config):
    args = (config, dim["scenario_id"], dim["basis"], dim["tier_id"])
    control = m3.run_path(*args)
    control_dates = first_dates(control)
    for item in sensitivity_grid(config, dim["scenario_id"], dim["tier_id"]):
        key, value = item[:2]
        overrides = item[2] if len(item) == 3 else {key: value}
        treated = m3.run_path(*args, overrides=overrides)
        rows["sensitivity"].append(dict(**dim, year=2036, parameter=key, assumed_value=value,
            control=("Deterministic default-setting path at the scenario's electricity anchor (no window replay). "
                     "The pass-through reference c_ref ignores structural overrides (energy, rent, capital rate, life; "
                     "FX does move it), so under the sticky regime the month-0 posted price moves by pass_through x baskets x the "
                     "cost change."),
            baseline={k: control[-1][k] for k in PRICES}, adjusted={k: treated[-1][k] for k in PRICES},
            baseline_thresholds=control_dates, adjusted_thresholds=first_dates(treated)))


def sampler_check(rows, dim, config, panel, seed):
    """Sampler sanity check: seeded with-replacement draws versus the exact equal-weight library mean. It measures
    sampling error of the code path only; it is not validation evidence."""
    field = "sustainable_fee_eur"
    args = (config, dim["scenario_id"], dim["basis"], dim["tier_id"])
    exact = {w["start_year"]: m3.run_path(*args, annual_inputs=w)[-1][field] for w in panel["windows"]}
    target = fmean(exact.values())
    for n in (1, 16, 256, 4096):
        estimate = fmean(exact[w["start_year"]] for w in m3.draw_windows(panel, n, seed))
        rows["sampler_check"].append(dict(**dim, year=2036, metric=field, n=n, seed=seed, estimate=estimate,
            exact_finite_mean=target, library_size=len(exact), absolute_error=abs(estimate - target)))


def ensemble_grid(config):
    spec = config["ensemble"]
    return [(p, r, o) for p in spec["pricing"] for r in spec["resale"] for o in spec["overhead_multiplier"]]


def build_ensemble(config, panel, collect=None):
    """Scenario ensemble: exhaustive enumeration of the declared ASSUMED grid x every frozen analogue.
    `collect`, if given, receives per case {(pricing, resale, overhead, window position): outcomes} for M3.1."""
    rows = defaultdict(list)
    windows = m3.enumerate_windows(panel)
    grid = ensemble_grid(config)
    for scenario, basis, tier_id in CASES(config):
        dim = dict(scenario_id=scenario, basis=basis, tier_id=tier_id)
        tier = config["tiers"][tier_id]
        settings = []
        for pricing, resale, mult in grid:
            sid = f"{scenario}.{basis}.{tier_id}.{pricing['id']}.{resale['id']}.oh{mult:g}"
            knobs = {**{k: v for k, v in pricing.items() if k != "id"},
                     **{k: v for k, v in resale.items() if k != "id"}, "overhead": tier["overhead"] * mult}
            anchored = pricing["pricing_regime"] != "contestable_low_tier"
            settings.append((sid, knobs))
            rows["ensemble_settings"].append(dict(
                setting_id=sid, **dim, pricing_id=pricing["id"], pricing_regime=pricing["pricing_regime"],
                anchor_indexation=pricing.get("anchor_indexation") if anchored else None,
                hicp=pricing.get("hicp") if anchored else None,
                hicp_for_nominal=pricing.get("hicp", config.get("defaults", {}).get("hicp", .02)),
                contestable_markup=pricing.get("contestable_markup"), resale_id=resale["id"],
                resale=resale["resale"], resale_discount=resale.get("resale_discount"),
                overhead_multiplier=mult, overhead_eur=tier["overhead"] * mult))
        paths = defaultdict(dict)        # sid -> {(S, P): [windows]}
        histories = defaultdict(lambda: defaultdict(Counter))
        spell_free = defaultdict(lambda: defaultdict(lambda: True))
        physical = {}
        december = defaultdict(list)     # year -> [(setting, S, P, flags)]
        shape = (len(config["ensemble"]["resale"]), len(config["ensemble"]["overhead_multiplier"]))
        for wi, window in enumerate(windows):
            window_id = None if window is None else window["start_year"]
            results = m3.run_settings(config, scenario, basis, tier_id, [k for _, k in settings],
                                      annual_inputs=window)
            dec0 = annually(results[0])
            key = (tuple(sig4(r["unit_cost_eur"]) for r in dec0), tuple(sig4(r["capacity_baskets"]) for r in dec0))
            physical.setdefault(key, []).append(window_id)
            for si, ((sid, knobs), months) in enumerate(zip(settings, results, strict=True)):
                dec = annually(months)
                s_path = tuple(sig4(r["sustainable_fee_eur"]) for r in dec)
                p_path = tuple(sig4(r["commercial_fee_eur"]) for r in dec)
                paths[sid].setdefault((s_path, p_path), []).append(window_id)
                summary_rows = m3.threshold_summary(months)
                if collect is not None:
                    pi, rest = divmod(si, shape[0] * shape[1])
                    ri, oi = divmod(rest, shape[1])
                    collect.setdefault((scenario, basis, tier_id), {})[(pi, ri, oi, wi)] =                         grid_variance.extract(months, summary_rows)
                for t in summary_rows:
                    tkey = (t["measure"], str(int(t["threshold_eur"])))
                    histories[sid][tkey][(t["first_reached"], t["last_infeasible"])] += 1
                    # True only if, in every analogue, no infeasible spell follows first_reached and no month is unknown.
                    spell_free[sid][tkey] = spell_free[sid][tkey] and t["infeasible_spells"] == []
                for r in dec:
                    december[r["year"]].append((knobs, r))
        for (cost, capacity), window_ids in physical.items():
            rows["ensemble_physical"].append(dict(**dim, window_ids=window_ids, requested_baskets=sig4(dec0[0]["requested_baskets"]),
                                                  unit_cost_eur=list(cost), capacity_baskets=list(capacity)))
        for sid, _ in settings:
            # One row per setting; element i of each array is distinct analogue path i (identical rounded paths
            # share one entry and list all their window ids).
            distinct = list(paths[sid].items())
            rows["ensemble_paths"].append(dict(setting_id=sid, window_ids=[w for _, w in distinct],
                                               sustainable_fee_eur=[list(s) for (s, _), _ in distinct],
                                               commercial_fee_eur=[list(p) for (_, p), _ in distinct]))
            rows["ensemble_thresholds"].append(dict(setting_id=sid, thresholds={
                measure: {fee: [[f, l, n] for (f, l), n in sorted(histories[sid][(measure, fee)].items(),
                                                                  key=lambda x: (x[0][0] or "9999", x[0][1] or ""))]
                          for fee in FEES} for measure in m3.MEASURES},
                spell_free={measure: {fee: spell_free[sid][(measure, fee)] for fee in FEES} for measure in m3.MEASURES}))
        for year, points in sorted(december.items()):
            n = len(points)

            def share(measure, fee, subset=points):
                return None if not subset else sum(r[measure][fee] is True for _, r in subset) / len(subset)

            regimes = {}
            for regime in m3.REGIMES:
                subset = [x for x in points if x[0]["pricing_regime"] == regime]
                if subset:
                    regimes[regime] = dict(n=len(subset), commercial_feasible={f: r4(share("commercial_feasible", f, subset))
                                                                              for f in FEES})
            stats = lambda key: {k: sig4(v) for k, v in summary(r[key] for _, r in points).items() if k in ("min", "p50", "max")}
            rows["ensemble_summary"].append(dict(**dim, year=year, snapshot_month=f"{year}-12", grid_points=n,
                share_cost_feasible={f: r4(share("cost_feasible", f)) for f in FEES},
                share_commercial_feasible={f: r4(share("commercial_feasible", f)) for f in FEES},
                share_commercial_feasible_nominal={f: r4(share("commercial_feasible_nominal", f)) for f in FEES},
                by_pricing_regime=regimes, sustainable_fee_eur=stats("sustainable_fee_eur"),
                commercial_fee_eur=stats("commercial_fee_eur")))
    return rows


def graph(rows, config, geography):
    rows["geographic_nodes"] = list(geography)
    real_nodes = {r["id"]: r for r in geography}
    for event_id, event in config["events"].items():
        node_ids = []
        edge_ids = []
        source = "config/m3.json#events/" + event_id
        for n, label in enumerate(event["mechanism"]):
            node_id = f"{event_id}.stage.{n}"
            rows["geographic_nodes"].append(dict(id=node_id, label=label, country=None,
                region=None, latitude=None, longitude=None, coordinate_basis=None,
                category="scenario_transmission_stage", variables=list(event["severity"]) if n == 0 else [],
                source=source, observation_date=None, classification="ASSUMED",
                limitations="Logical stage in the conditional experiment. Physical location is unspecified."))
            node_ids.append(node_id)

        def edge(origin, destination, mechanism, sources, context=False):
            eid = event_id + ":" + origin + ">" + destination
            edge_ids.append(eid)
            rows["causal_edges"].append(dict(id=eid, origin=origin, destination=destination,
                event_id=event_id, direction="origin_to_destination", mechanism=mechanism,
                role="hypothetical_geographic_context" if context else "model_transmission",
                estimated_magnitude=None, lag_months=None,
                duration_months=None, uncertainty="Scenario hypothesis. No identified causal coefficient.",
                evidence=sources, classification="ASSUMED", scenario_ids=list(config["scenarios"])))
        for origin, destination in zip(node_ids, node_ids[1:]):
            edge(origin, destination, " → ".join(event["mechanism"][node_ids.index(origin):node_ids.index(destination) + 1]), [source])
        locations = []
        if event_id == "export_restrictions":
            locations = ["netherlands", "taiwan", "oregon"]
            for origin, destination in zip(locations, locations[1:]):
                edge(origin, destination, "Illustrative equipment-to-fabrication-to-serving dependency. Shipment route and customer identity unknown.",
                     [real_nodes[origin]["source"], real_nodes[destination]["source"], source], True)
        elif event_id == "electricity":
            locations = ["oregon"]
        if locations:
            edge(locations[-1], node_ids[0], "Conditional application to the illustrative Oregon serving case.",
                 [source, real_nodes[locations[-1]]["source"]], True)
        rows["events"].append(dict(id=event_id, **event, classification="ASSUMED",
                                   geographic_node_ids=locations, stage_node_ids=node_ids, edge_ids=edge_ids))


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    # One row per line keeps the static payload compact and allows meaningful diffs.
    if "rows" in obj and "dataset" in obj:
        header = {k: v for k, v in obj.items() if k != "rows"}
        prefix = json.dumps(header, ensure_ascii=False, allow_nan=False, indent=2)[:-1]
        lines = [json.dumps(r, ensure_ascii=False, allow_nan=False, separators=(",", ":")) for r in obj["rows"]]
        body = prefix.rstrip() + ',\n  "rows":[\n' + ',\n'.join(lines) + '\n  ]\n}\n'
    else:
        body = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    path.write_bytes(body.encode("utf-8"))


def publish(args):
    from m3_schemas import datasets_schemas
    config = m3.settings(args.config)
    panel = read(PANEL)
    evidence_path = ROOT / "config/m3_evidence.json"
    geography_path = ROOT / "config/m3_geography.json"
    rows = build(config, panel, args.count, args.seed, args.path_limit, read(evidence_path), read(geography_path))
    collect = {}
    rows.update(build_ensemble(config, panel, collect))
    windows = m3.enumerate_windows(panel)
    labels = [None if w is None else w["start_year"] for w in windows]
    for scenario, basis, tier_id in CASES(config):
        rows["variance_decomposition"].extend(grid_variance.case_rows(
            config, dict(scenario_id=scenario, basis=basis, tier_id=tier_id), collect[(scenario, basis, tier_id)], labels))
    rows["frontier_points"] = [frontier.design_row()]
    for scenario in config["scenarios"]:
        for basis in ("Owned", "Rental"):
            rows["frontier_sweep"].extend(frontier.sweep_rows(config, scenario, basis))
            rows["frontier_points"].extend(frontier.point_rows(config, scenario, basis))
    rows["engine_manifest"] = engine_manifest.rows()
    rows["sd_paths"], rows["sd_regimes"] = sd_export.run_rows()
    rows["sd_capex_validation"] = sd_export.validation_rows()
    evidence = "config/m3_evidence.json"
    sources = {
        "historical_prices": [f"data/processed/m2_1/{f}.csv" for f in ("observations", "prices", "sources", "access")],
        "geographic_nodes": ["config/m3_geography.json", "config/m3.json"],
        "causal_edges": ["config/m3_geography.json", "config/m3.json"],
        "evidence": [evidence],
        "variance_decomposition": ["config/m3.json", "src/token_floor/anova.py", "src/token_floor/grid_variance.py"],
        "frontier_sweep": ["config/m3.json", "src/token_floor/sobol.py", "src/token_floor/frontier.py"],
        "engine_manifest": ["src/token_floor/engine_manifest.py"],
        "frontier_points": ["config/m3.json", "src/token_floor/sobol.py", "src/token_floor/frontier.py"],
        "sd_paths": ["config/m4a.json", "data/processed/m4a/capex_quarterly.csv", "src/token_floor/sd.py",
                     "src/token_floor/sd_runs.py"],
        "sd_regimes": ["config/m4a.json", "data/processed/m4a/capex_quarterly.csv", "src/token_floor/sd.py"],
        "sd_capex_validation": ["data/raw/m4a/MSFT_capex_facts.json", "data/raw/m4a/GOOGL_capex_facts.json",
                                "data/raw/m4a/AMZN_capex_facts.json", "data/raw/m4a/META_capex_facts.json",
                                "data/raw/m4a/ORCL_capex_facts.json", "data/processed/m4a/capex_quarterly.csv",
                                "data/processed/m4a/capex_summary.json", "data/processed/m4a/capex_validation.json",
                                "src/token_floor/sd_validation.py"],
    }
    inputs = set(MODEL_SOURCES + [p for paths in sources.values() for p in paths])
    inputs.update(("config/m2_parameters.json", "data/raw/m3/manifest.json", "data/raw/m3/cpi_manifest.json"))
    inputs.update(("config/m4a.json", "data/processed/m4a/capex_validation.json"))
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    library = len(panel["windows"])
    grid = ensemble_grid(config)
    cases = len(CASES(config))
    rows["metadata"] = [dict(seed=args.seed, mode="exact" if args.count is None else "sampled",
        contract_version=CONTRACT_VERSION, price_level=REAL, simulation_count=library if args.count is None else args.count,
        path_limit=args.path_limit if args.path_limit is not None else (library if args.count is None else args.count),
        sampling_frame=panel["series_id"], deflator="CPIAUCNS (electricity analogue); euro-area HICP ASSUMED path (EUR outputs)",
        library_size=library, baseline_commit="776d3f2",
        scenario_ids=list(config["scenarios"]), tier_ids=list(config["tiers"]), input_sha256={
            p: digest(args.config if p == MODEL_SOURCES[0] else ROOT / p) for p in sorted(inputs)},
        configuration_name=args.config.name, annual_sampling="December monthly snapshot", horizon=[2026, 2036],
        datasets=sorted(set(rows) | {"metadata", "paths"}), historical_predictive_validation="INCONCLUSIVE",
        sources_of_uncertainty=["CPI-deflated electricity analogue selection (owned fleet only)"],
        unweighted_scenarios=True,
        default_setting={k: v for k, v in config.get("defaults", {}).items()},
        ensemble=dict(design=config["ensemble"]["design"], enumeration="exhaustive", sampling=None,
                      settings_per_case=len(grid), analogues=library, cases=cases,
                      grid_points_per_case=len(grid) * library, grid_points_total=len(grid) * library * cases,
                      dimensions={"pricing": [p["id"] for p in config["ensemble"]["pricing"]],
                                  "resale": [r["id"] for r in config["ensemble"]["resale"]],
                                  "overhead_multiplier": config["ensemble"]["overhead_multiplier"]},
                      share_semantics="share of the declared grid; depends on grid design; not a probability"),
        variance_decomposition=dict(factors=["pricing", "resale", "overhead", "window"], weights="equal",
                                    outcomes=grid_variance.outcome_ids(), scopes=list(grid_variance.SCOPE_FACTOR),
                                    semantics=grid_variance.LABEL),
        frontier_sweep=frontier.design(config),
        sd_model_version=json.loads((ROOT / "config/m4a.json").read_text(encoding="utf-8"))["sd_model_version"],
        sd=dict(horizon=[2026, 2036], capex_panel="data/processed/m4a/capex_quarterly.csv (SEC EDGAR XBRL company facts)",
                capex_pattern_check=rows["sd_capex_validation"][0]["verdict"],
                semantics="deterministic scenarios on ASSUMED behavioural parameters; no probabilities"))]
    rows.setdefault("paths", [])
    special_units = {
        "historical_prices": {"amount": "nominal monthly price in row currency, tax as stated", "access": "native units and resets"},
        "geographic_nodes": {"latitude": "decimal degrees north", "longitude": "decimal degrees east"},
        "events": {"start_month": "months after January 2026", "duration_months": "months; null denotes open-ended hold",
                   "persistence": "fraction of peak after recovery",
                   "severity": "per channel (config/m2_parameters.json); pipeline_nodes_added in nodes; capital_rate_added in real fraction/yr"},
        "causal_edges": {"lag_months": "months", "duration_months": "months", "estimated_magnitude": "unidentified"},
        "thresholds": {"threshold_eur": UNITS["threshold_eur"], "draws": "analogue count", "dates": "YYYY-MM"},
        "evidence": {"unit": "per parameter"},
        "scenarios": {"annual_speed_gain": "annual fraction", "pass_through": "fraction",
                      "scarcity_surcharge": UNITS["commercial_fee_eur"], "structural.capital_rate": "real fraction/yr"},
        "tiers": {"anchor": "EUR/subscriber/30 days net of VAT, January 2026 sticker", "margin": "fraction",
                  "human_sessions": "sessions/subscriber/30 days", "agent_jobs": "jobs/subscriber/30 days",
                  "overhead": UNITS["overhead_eur"], "subscribers": "people",
                  "subscriber_elasticity": "dimensionless absolute elasticity", "premium_eur": UNITS["commercial_fee_eur"],
                  "wtp_ceiling": UNITS["commercial_fee_eur"], "subsidy_eur": UNITS["commercial_fee_eur"]},
        "cost_breakdown": {"components_eur_per_basket": UNITS["unit_cost_eur"], "margin": "fraction", **UNITS},
        "metadata": {"seed": "integer", "simulation_count": "draws per case", "horizon": "calendar years"},
        "sensitivity": {"assumed_value": "unit of the named parameter (config/m3_evidence.json)",
                        "thresholds": "YYYY-MM, real 2026 EUR fees", **UNITS},
        "event_impacts": {"percent_delta": "percent relative to same-draw baseline", "absolute_delta": "underlying metric unit", **UNITS},
        "ensemble_settings": {"overhead_eur": UNITS["overhead_eur"] + "; for contestable rows also the entrant's overhead",
                              "hicp": "annual fraction (anchor indexation)", "hicp_for_nominal": "annual fraction used to convert real to nominal", "contestable_markup": "fraction",
                              "resale_discount": "fraction of sustainable unit cost"},
        "ensemble_physical": {"unit_cost_eur": UNITS["unit_cost_eur"], "capacity_baskets": UNITS["capacity_baskets"],
                              "requested_baskets": UNITS["requested_baskets"], "arrays": "December 2026..2036"},
        "ensemble_paths": {"sustainable_fee_eur": UNITS["sustainable_fee_eur"], "commercial_fee_eur": UNITS["commercial_fee_eur"],
                           "arrays": "December 2026..2036",
                           "nominal": "commercial_fee_eur * (1 + hicp)^((12*(year-2026)+11)/12), hicp from ensemble_settings (0.02 where null)"},
        "ensemble_thresholds": {"thresholds": "measure -> fee (real 2026 EUR; nominal for commercial_feasible_nominal) -> [[first_reached, last_infeasible, analogue count]]",
                                "spell_free": "measure -> fee -> true if no analogue has an infeasible spell after first_reached"},
        "ensemble_summary": {"share_*": "fraction of declared grid points (not a probability)",
                             "sustainable_fee_eur": UNITS["sustainable_fee_eur"], "commercial_fee_eur": UNITS["commercial_fee_eur"]},
    }
    special_units.update({
        "variance_decomposition": {"mean": "outcome unit", "total_variance": "outcome unit squared (indicator: 0/1 squared)",
                                   "variance": "outcome unit squared", "share": "fraction of total variance of the declared grid",
                                   "unit": "outcome unit", "first_*": "YYYY-MM"},
        "frontier_sweep": {"share_of_swept_space": "fraction of the 1024 Sobol points; uniform design measure",
                           "overhead_eur": "real 2026 EUR/subscriber/30 days", "resale_discount": "fraction",
                           "contestable_markup": "fraction", "capital_rate_real": "real fraction/yr",
                           "energy_multiplier": "multiple of the scenario electricity anchor",
                           "workload_scale": "multiple of the tier workload", "threshold_eur": UNITS["threshold_eur"],
                           "deadline": "YYYY-MM; first-reached month at or before it"},
        "engine_manifest": {"commits": "git commits of the listed source files", "equations": "plain text"},
        "frontier_points": {"points": "natural units per dimension, order = dimensions (see frontier_sweep design)",
                            "first_reached_month_index": "months after 2026-01 (0 = 2026-01); null = not reached through 2036-12",
                            "feasible_by_deadline": "0/1 string in point order for the deadline"},
        "sd_paths": {**sd_export.UNITS, "arrays": "months 2026-01..2036-12 (132 values)",
                     "initial": "USD (capital, pipeline, monthly orders); z0 dimensionless"},
        "sd_regimes": {"spells": "inclusive YYYY-MM endpoints and length in months",
                       "rule": "thresholds on perceived demand pressure (dimensionless); rental multiplier; allowance pressure"},
        "sd_capex_validation": {"observed_usd": "USD per calendar quarter, five filers summed", "value_usd": "USD per fiscal quarter, one filer",
                                "sd_usd": "USD per calendar quarter, SD history run", "mape": "fraction", "rmse_usd": "USD",
                                "filed": "YYYY-MM-DD"},
    })
    cautions = {
        "historical_prices": "Irregular dated quotes. Starting prices are lower bounds. Source-specific service, tax and region qualifiers apply.",
        "geographic_nodes": "Coordinate basis identifies regional or site display anchors. Scenario stages have null coordinates.",
        "causal_edges": "Hypothetical geographic routes lack matched shipment evidence. Numerical propagation uses only configured channels.",
        "evidence": "Parameter classifications apply separately to measurements and to their use as scenario inputs.",
        "analogue_support": ("Finite support of 14 equally weighted historical electricity analogues for one minor cost input. "
                             "Not a distribution of 2036 prices; carries no information about overall uncertainty. " + CAUTION),
        "sampler_check": ("Sampler sanity check: seeded with-replacement draws versus the exact library mean. Measures "
                          "sampling error of the code path only; it is not validation evidence."),
        "sensitivity": ("One-at-a-time ASSUMED perturbations of the default setting on the deterministic path. " + CAUTION),
        "break_even_overhead": ("Overhead per subscriber at which the sustainable fee equals each fee: fee*(1-margin) - "
                                "inference - resale shortfall. Null when capacity is short. Payment fees alone are "
                                "1.5% + EUR 0.25 (Stripe EEA, OBSERVED). " + CAUTION),
    }
    cautions["variance_decomposition"] = (
        "Exact ANOVA-style decomposition of the declared, equally weighted M3 v2 grid (pricing x resale x overhead x "
        "analogue window). Shares describe the grid design, not uncertainty in the world, and are not probabilities. "
        "Indicators 'reached by 2036-12' keep never as its own category; nothing is imputed. Real 2026 EUR net of VAT; "
        "values rounded to 6 significant digits. " + CAUTION)
    cautions["frontier_sweep"] = (
        "Deterministic unscrambled Sobol sweep (N = 1024, no seed) of ASSUMED continuous ranges, mainstream tier, flat "
        "electricity anchor. Scenario discovery: every share is a " + frontier.LABEL + ". Boundary points are crossings "
        "of chosen segments, not the complete boundary. Real 2026 EUR net of VAT.")
    cautions["engine_manifest"] = ("Factual list of engine modules read from this repository. PLANNED and REJECTED entries "
                                   "repeat only DECISIONS.md #44; unspecified fields are null.")
    cautions["frontier_points"] = ("Replay data for the deterministic Sobol sweep (frontier_sweep): the same 1,024 points in the "
                                   "engine's order. " + frontier.LABEL + ". Coordinates rounded to 4 significant digits for display.")
    cautions["sd_paths"] = ("Deterministic System Dynamics scenarios on ASSUMED behavioural parameters and ASSUMED demand paths; "
                            "not forecasts and not probabilities. Unit USD (hyperscaler-panel scale, scale-free ratios). The "
                            "hold-out verdict of the investment response (sd_capex_validation): " + rows["sd_capex_validation"][0]["verdict"] +
                            " (" + sd_export.LABEL + ").")
    cautions["sd_regimes"] = ("Deterministic threshold regimes (glut / balanced / shortage) with hysteresis on perceived demand "
                              "pressure; thresholds and channel values are ASSUMED. Spells are counts of months under one "
                              "scenario, never probabilities.")
    cautions["sd_capex_validation"] = ("OBSERVED: quarterly capital expenditure from SEC filings (as first reported, retrieval "
                                       "2026-12-04; derived quarters name their components). Model rows are a " + sd_export.LABEL +
                                       ". Calibration uses only quarters filed on or before the declared cutoff.")
    for name in ("ensemble_settings", "ensemble_physical", "ensemble_paths", "ensemble_thresholds", "ensemble_summary"):
        cautions[name] = ENSEMBLE_CAUTION
    schema_map = datasets_schemas(config["model_version"])
    if set(rows) != set(schema_map):
        raise ValueError(f"Missing schema or dataset: {set(rows) ^ set(schema_map)}")
    for name in sorted(rows):
        classification = ("OBSERVED" if name == "historical_prices" else "MIXED" if name in
                          ("geographic_nodes", "evidence", "metadata", "sd_capex_validation") else "ASSUMED" if name in
                          ("scenarios", "tiers", "events", "causal_edges", "ensemble_settings") else "CONDITIONAL")
        if name == "engine_manifest":
            classification = "MIXED"
        sd = name in sd_export.SD_DATASETS
        payload = dict(schema_version=SCHEMA_VERSION, contract_version=CONTRACT_VERSION,
                       model_version=SD_MODEL_VERSION if sd else config["model_version"],
                       family="m4a_sd" if sd else "m3", dataset=name,
                       units=special_units.get(name, UNITS), provenance=sources.get(name, MODEL_SOURCES),
                       classification=classification,
                       limitations=(sd_export.sd_paths_limitations(rows["sd_paths"]) if name == "sd_paths" else
                                    sd_export.sd_regimes_limitations(rows["sd_paths"]) + [cautions[name]] if name == "sd_regimes" else
                                    [cautions.get(name, CAUTION)] + (list(sd_export.VALIDATION_LIMITATIONS) if name == "sd_capex_validation" else [])),
                       rows=rows[name])
        write_json(args.out / (name + ".json"), payload)
        if args.schema_out:
            write_json(args.schema_out / (name + ".schema.json"), schema_map[name])


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "exports/v2")
    p.add_argument("--config", type=Path, default=ROOT / "config/m3.json")
    p.add_argument("--count", type=int, default=None,
                   help="Draws per case with replacement (default: exact enumeration of every window once)")
    p.add_argument("--seed", type=int, default=20261204)
    p.add_argument("--path-limit", type=int, default=None,
                   help="Draw-level paths to export per case (default: all draws, so quantiles are reproducible)")
    p.add_argument("--schema-out", type=Path, help="Also emit JSON Schemas (contracts/schemas for release)")
    return p


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    publish(parser().parse_args())
