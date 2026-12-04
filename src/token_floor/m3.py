"""M3 conditional subscriber economics on the frozen M2 physical and accounting engine."""
import json
import math
import random
from pathlib import Path
from functools import lru_cache

from .audit import load_comparisons
from .events import Event
from .households import ILLUSTRATIVE_FEES, Supply, Workload, feasibility
from .production import bound
from .simulator import _evaluate_month, combine, load_config, month_label, reach_summary, scaled_profile
from .structural import BASE, REGISTRY, ROOT, evaluate, profile_from_row


def settings(path=None):
    """Read an editable, versioned scenario catalogue. No probability attaches to its entries."""
    return json.loads(Path(path or ROOT / "config/m3.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _reference():
    profile = profile_from_row(next(row for row in load_comparisons() if row["id"] == BASE["profile_id"]))
    return profile, load_config()[1]


def _event(event_id, body):
    # Reuse one validated, dimensionless M2 timing envelope for each additional channel.
    severity = dict(body["severity"])
    additions = {}
    for key, maximum in (("pipeline_nodes_added", REGISTRY["settings"]["pipeline_nodes"][1]),
                         ("fee_markdown", 1.0)):
        if key in severity:
            additions[key] = bound(key, severity.pop(key), 0, maximum)
    if "pipeline_nodes_added" in additions and int(additions["pipeline_nodes_added"]) != additions["pipeline_nodes_added"]:
        raise ValueError("Peak deployment must be a whole number of pipeline nodes")
    timing = {key: body[key] for key in ("start_month", "ramp_months", "duration_months",
                                         "recovery_months", "persistence")}
    structural = (Event(event_id, severity=severity, deviation_from_baseline="speed_gain" in severity,
                        **timing) if severity else None)
    envelope = Event(event_id, severity={"export_loss": 1}, **timing) if additions else None
    if structural is None and envelope is None:
        raise ValueError("An event needs at least one economic channel")
    return structural, (additions, envelope)


def _annual_levels(window):
    """Real relative electricity path of one window: (price/CPI)(year k) / (price/CPI)(first year)."""
    if window is None:
        return None
    levels, cpi = window["usd_per_kwh"], window.get("cpi_u")
    if (type(window["start_year"]) is not int or len(levels) != 11 or cpi is None or len(cpi) != 11 or
            any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <= 10 for v in levels) or
            any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0 for v in cpi)):
        raise ValueError("Window needs a start year, eleven positive USD/kWh levels <= 10 and eleven CPI values")
    real = [p / c for p, c in zip(levels, cpi)]
    return [r / real[0] for r in real]


@lru_cache(maxsize=1)
def _frozen_inputs():
    """Frozen EIA Oregon industrial prices (USD/kWh) and CPI-U annual averages, checksum-verified."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_m3_energy import build, cpi_by_year
    library = {w["start_year"]: w for w in build()["windows"]}
    return library, cpi_by_year()


def _validated_windows(panel):
    if (panel.get("series_id") != "eia_or_industrial_price" or panel.get("evidence_class") != "OBSERVED"
            or panel.get("window_selection_class") != "ASSUMED"):
        raise ValueError("Unregistered stochastic input or missing evidence classification")
    windows = panel["windows"]
    if not windows:
        raise ValueError("No complete EIA sampling windows")
    library, _ = _frozen_inputs()
    starts = set()
    for window in windows:
        _annual_levels(window)
        start = window["start_year"]
        if start in starts:
            raise ValueError("Duplicated historical window")
        starts.add(start)
        frozen = library.get(start)
        # Every replayed level and deflator must be the frozen observation for that source year.
        if frozen is None or any(abs(a - b) > 1e-9 for key in ("usd_per_kwh", "cpi_u")
                                 for a, b in zip(frozen[key], window[key])):
            raise ValueError("Window does not match the frozen EIA and CPI-U observations")
    return windows


def draw_windows(panel, count, seed):
    """Whole-window replay with replacement. One source-year offset drives all 11 years."""
    if type(count) is not int or count < 1 or type(seed) is not int:
        raise ValueError("Count must be a positive integer and seed an integer")
    if panel is None:
        return [None] * count
    windows = _validated_windows(panel)
    rng = random.Random(seed)
    return [windows[rng.randrange(len(windows))] for _ in range(count)]


def enumerate_windows(panel):
    """Exact enumeration: every admissible window once, equal ASSUMED weight. No sampling noise."""
    return [None] if panel is None else list(_validated_windows(panel))


def _reference_cost(profile, basis, ca):
    # The reference stays fixed through every paired intervention and energy replay.
    return evaluate(profile, {**BASE, "basis": basis})["sustainable"] * ca.eur_per_usd


def run_path(config, scenario_id, basis, tier_id, *, extra_events=(), overrides=None, annual_inputs=None):
    """Evaluate every month. annual_inputs is one historical window, never a scenario weight."""
    profile, consumer = _reference()
    scenario = config["scenarios"][scenario_id]
    tier = config["tiers"][tier_id]
    cfg = {**BASE, **scenario.get("structural", {}), "basis": basis}
    knobs = {**tier, "annual_speed_gain": scenario["annual_speed_gain"],
             "pass_through": scenario["pass_through"], "scarcity_surcharge": scenario["scarcity_surcharge"]}
    for key, value in (overrides or {}).items():
        if key in knobs and key != "label":
            knobs[key] = value
        elif key in REGISTRY["settings"]:
            cfg[key] = value
        else:
            raise ValueError(f"Unknown M3 override {key}")
    if cfg["profile_id"] != BASE["profile_id"]:
        raise ValueError("M3 baskets require the frozen profile")
    for key in ("anchor", "human_sessions", "agent_jobs", "overhead", "wtp_ceiling",
                "subsidy_eur", "premium_eur", "scarcity_surcharge"):
        bound(key, knobs[key], 0, 1e9)
    bound("anchor", knobs["anchor"], 0, 1e9, positive=True)
    bound("subscribers", knobs["subscribers"], 0, 1e9, positive=True)
    bound("subscriber_elasticity", knobs["subscriber_elasticity"], 0, 5)
    bound("pass_through", knobs["pass_through"], 0, 1)
    bound("margin", knobs["margin"], 0, .999999)
    bound("annual_speed_gain", knobs["annual_speed_gain"], -.95, 5)
    if scenario.get("structural", {}).keys() - REGISTRY["settings"].keys():
        raise ValueError("Invalid structural scenario setting")
    if cfg["days"] != 30:
        raise ValueError("M3 subscriber accounts require the fixed 30-day M2 period")
    levels = _annual_levels(annual_inputs)
    if levels is not None and "energy_usd_kwh" in (overrides or {}):
        raise ValueError("Choose either an energy-price window or a fixed override")
    reference_cost = _reference_cost(profile, basis, consumer)
    work = Workload(knobs["human_sessions"], knobs["agent_jobs"],
                    consumer.baskets_per_session, consumer.baskets_per_job)
    ids = list(scenario["events"]) + list(extra_events)
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate event in a single scenario")
    compiled = [_event(key, config["events"][key]) for key in ids]
    events = tuple(ev for ev, _ in compiled if ev is not None)
    extensions = [item for _, item in compiled if item[1] is not None]
    rows = []
    for month in range(132):
        monthly_cfg = cfg.copy()
        if levels is not None:
            # Replay the window's observed relative path from the engine's ASSUMED baseline price, never the
            # 2001-2014 nominal levels themselves; deflated by CPI-U (DECISIONS #22, #26).
            monthly_cfg["energy_usd_kwh"] = cfg["energy_usd_kwh"] * levels[month // 12]
        additions = {"pipeline_nodes_added": 0., "fee_markdown": 0.}
        extra_active = []
        for peaks, envelope in extensions:
            scale = envelope.channel_value("export_loss", month)
            if scale > 0 and any(peaks.values()):
                extra_active.append(envelope.name)
            for channel, peak in peaks.items():
                additions[channel] += peak * scale
        monthly_cfg["pipeline_nodes"] += math.floor(additions["pipeline_nodes_added"])
        shocks, clipped, active = combine(events, month)
        factor = (1 + knobs["annual_speed_gain"]) ** (month / 12)
        result, market, invalid = _evaluate_month(scaled_profile(profile, factor), monthly_cfg, factor, shocks, (1, 10))
        fx = consumer.eur_per_usd
        supply = Supply.from_m2(result, cfg["days"], knobs["subscribers"], fx)
        cost = supply.eur_per_basket
        scarce = not supply.service_eligible or supply.baskets_per_subscriber < work.baskets
        price = knobs["anchor"] + knobs["premium_eur"] - knobs["subsidy_eur"]
        if scarce:
            price += knobs["scarcity_surcharge"]
        if knobs["pass_through"] and cost is None:
            price = None
        else:
            if cost is not None:
                price += knobs["pass_through"] * work.baskets * (cost - reference_cost)
            price = min(knobs["wtp_ceiling"], max(0., price))
            price *= 1 - min(1., additions["fee_markdown"])
        # One-way demand response to the posted offer. No fixed-point repricing.
        elasticity = knobs["subscriber_elasticity"]
        active_subscribers = knobs["subscribers"]
        if elasticity:
            active_subscribers = (active_subscribers * (price / knobs["anchor"]) ** -elasticity
                                  if price is not None and price > 0 else None)
        offer = None
        if price is not None and active_subscribers is not None:
            offered_supply = Supply.from_m2(result, cfg["days"], active_subscribers, fx)
            offer = feasibility(offered_supply, work, price + knobs["subsidy_eur"], knobs["overhead"], knobs["margin"])
        delivered = None if offer is None else offer["max_baskets"]
        share = None if delivered is None else min(1., delivered / work.baskets) if work.baskets else 1.
        feasible = None if offer is None else offer["feasible"]
        inference = None if cost is None else cost * work.baskets
        sustainable = (None if inference is None else (inference + knobs["overhead"]) / (1 - knobs["margin"]))
        costs, fees = {}, {}
        for fee in ILLUSTRATIVE_FEES:
            key = str(int(fee))
            costs[key] = feasibility(supply, work, fee, knobs["overhead"], knobs["margin"])["feasible"]
            fees[key] = (False if feasible is False or (price is not None and price > fee)
                         else None if price is None else feasible)
        rows.append(dict(month=month_label(month), year=2026 + month // 12,
                         window_id=None if annual_inputs is None else annual_inputs["start_year"],
                         unit_cost_eur=cost, sustainable_fee_eur=sustainable, commercial_fee_eur=price,
                         capacity_baskets=supply.baskets_per_subscriber, requested_baskets=work.baskets,
                         active_subscribers=active_subscribers, full_service=feasible,
                         inference_eur=inference, overhead_eur=knobs["overhead"], margin=knobs["margin"],
                         sessions_served=None if share is None else work.human_sessions * share,
                         jobs_served=None if share is None else work.agent_jobs * share,
                         cost_feasible=costs, commercial_feasible=fees,
                         costs_eur_per_basket={k: v * fx for k, v in result["costs"].items()},
                         equilibrium_usd_per_basket=market["equilibrium"], market_out_of_bounds=invalid,
                         fee_premium_fraction=(None if price is None or not sustainable or feasible is not True
                                               else price / sustainable - 1),
                         cost_proximity={str(band): (None if price is None or not sustainable or feasible is not True
                                         else sustainable <= price <= sustainable * (1 + band / 100))
                                         for band in (10, 20, 30)},
                         substitutability=None, active_events=list(dict.fromkeys((*active, *extra_active))),
                         clipped_channels=list(clipped) + (["fee_markdown"] if additions["fee_markdown"] > 1 else [])))
    return rows


def simulate(config, scenario_id, basis, tier_id, *, count=None, seed=None, panel=None, extra_events=(),
             overrides=None):
    """Yield (path index, monthly records). count=None enumerates every window once (exact); otherwise draws
    `count` whole windows with replacement from `seed`. Repeated draws reuse one read-only path per window."""
    cache = {}
    windows = enumerate_windows(panel) if count is None else draw_windows(panel, count, seed)
    for index, window in enumerate(windows):
        key = None if window is None else window["start_year"]
        if key not in cache:
            cache[key] = run_path(config, scenario_id, basis, tier_id, extra_events=extra_events,
                                  overrides=overrides, annual_inputs=window)
        yield index, cache[key]


def threshold_summary(months):
    """Monthly first witnessed crossing and later infeasible spells at the full stated basket."""
    if not months:
        raise ValueError("Threshold summary needs a monthly path")
    results = []
    for measure in ("cost_feasible", "commercial_feasible"):
        for fee in ILLUSTRATIVE_FEES:
            flags = [m[measure][str(int(fee))] for m in months]
            unknown = [m["month"] for m, flag in zip(months, flags) if flag is None]
            complete = reach_summary(flags)
            def label(i):
                return None if i is None else months[i]["month"]
            first = next((i for i, flag in enumerate(flags) if flag is True), None)
            last_bad = max((i for i, flag in enumerate(flags) if flag is False), default=None)
            results.append(dict(threshold_eur=fee, measure=measure, first_reached=label(first),
                                last_infeasible=label(last_bad), unknown_months=unknown,
                                # Unknown months make "every month from" and spells undecidable: null, not False.
                                feasible_every_month_from=(None if unknown else
                                                           label(complete["feasible_every_month_from"])),
                                infeasible_spells=(None if unknown else
                                    [[label(a), label(b)] for a, b in complete["infeasible_spells"]])))
    return results
