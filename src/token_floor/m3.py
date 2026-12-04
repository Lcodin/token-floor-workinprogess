"""M3 conditional subscriber economics on the frozen M2 physical and accounting engine (model v2).

Money outputs are real, net-of-VAT EUR at 2026 prices (euro-area HICP deflator, month 0 = January 2026 = 1).
The M2 engine (production, market, structural, events, simulator, households) is wrapped, never modified:
`_physical` runs it once per month; `_consumer` turns one physical path into subscriber accounts for any number
of consumer settings (anchor indexation, pricing regime, resale of spare capacity, overhead).
"""
import json
import math
import random
from functools import lru_cache
from pathlib import Path

from .audit import load_comparisons
from .events import Event
from .households import ILLUSTRATIVE_FEES, Supply, Workload, feasibility
from .market import power_product
from .production import bound
from .simulator import _evaluate_month, combine, load_config, month_label, reach_summary, scaled_profile
from .structural import BASE, REGISTRY, ROOT, evaluate, profile_from_row

HORIZON = 132
INDEXATIONS = ("nominal_sticky", "real_constant", "step_reset")
REGIMES = ("sticky", "contestable_low_tier", "proportional")
RESALE_MODES = ("discount", "market")
FLEET_SIZING = ("right_sized", "fleet_not_right_sized")
MEASURES = ("cost_feasible", "commercial_feasible", "commercial_feasible_nominal")
# Consumer-layer settings. A config without a "defaults" block keeps the v1 behaviour (real-constant anchor,
# resale at cost), so earlier custom catalogues reproduce. config/m3.json declares the v2 defaults.
V1_DEFAULTS = {"anchor_indexation": "real_constant", "hicp": 0.02, "step_reset_threshold": 0.15,
               "pricing_regime": "sticky", "contestable_markup": 0.2, "proportional_rho": 1.0,
               "resale": "discount", "resale_discount": 0.0, "model_rd_eur": None,
               "fleet_sizing": "right_sized", "entrant_overhead": None,
               "anchor_tax_basis": "net_of_vat", "vat_rate": 0.21}
CAPITAL_RATE_MAX = REGISTRY["settings"]["capital_rate"][1]
EXTENSIONS = {"pipeline_nodes_added": REGISTRY["settings"]["pipeline_nodes"][1], "fee_markdown": 1.0,
              "capital_rate_added": CAPITAL_RATE_MAX}


def settings(path=None):
    """Read an editable, versioned scenario catalogue. No probability attaches to its entries."""
    return json.loads(Path(path or ROOT / "config/m3.json").read_text(encoding="utf-8"))


def real_rate(nominal, inflation):
    """Fisher relation: real = (1 + nominal)/(1 + inflation) - 1. Real outputs need a real capital rate."""
    bound("nominal rate", nominal, -.5, 1)
    bound("inflation", inflation, -.5, 1)
    return (1 + nominal) / (1 + inflation) - 1


def price_index(month, hicp):
    """Euro-area HICP level relative to January 2026 under a constant ASSUMED annual rate."""
    return (1 + hicp) ** (month / 12)


def anchor_path(anchor, indexation, hicp, threshold=None, months=HORIZON):
    """Per month (real anchor, nominal sticker, price index) for a posted anchor set in January 2026.

    nominal_sticky: the nominal sticker never moves, so its real value erodes at the HICP rate.
    real_constant: the sticker is indexed every month, so the real anchor is constant.
    step_reset: the sticker stays put until real erosion 1 - sticker/(anchor*index) exceeds `threshold`, then
        resets to restore the real anchor (ASSUMED rule; no rounding to price points).
    """
    bound("anchor", anchor, 0, 1e9, positive=True)
    bound("hicp", hicp, -.05, .25)
    if indexation not in INDEXATIONS:
        raise ValueError(f"Unknown anchor indexation {indexation}")
    if indexation == "step_reset":
        if threshold is None:
            raise ValueError("step_reset needs a real-erosion threshold")
        bound("step_reset_threshold", threshold, 0, 1, positive=True)
    sticker, out = anchor, []
    for month in range(months):
        index = price_index(month, hicp)
        if indexation == "real_constant":
            sticker = anchor * index
        elif indexation == "step_reset" and 1 - sticker / (anchor * index) > threshold:
            sticker = anchor * index
        out.append((sticker / index, sticker, index))
    return out


def inverse_demand_usd(quantity, scale, anchor_price, elasticity):
    """M2 inverse demand P(Q) = anchor_price * (scale/Q)^(1/elasticity), USD per basket (market.py parameters)."""
    if quantity <= 0 or scale is None:
        return None
    if scale == 0:
        return 0.
    try:
        return power_product(anchor_price, math.log(scale / quantity) / elasticity)
    except ValueError:
        return math.inf  # beyond the representable range: the price exceeds any unit cost


def whole_node_spare(planned_load, capacity, node_share, baskets):
    """Exact whole-node spare per subscriber (DECISIONS #46; replaces the one-node bound of #39).

    An operator that scales to its subscribers provisions whole nodes at the planned load. With
    node = planned_load x capacity x node_share (one node's planned-load baskets per subscriber), the nodes needed
    are n = ceil(baskets / node) and the provisioned whole nodes carry n x node baskets, capped by the fleet's
    planned-load capacity. Spare = (provisioned whole nodes - nodes needed, fractional) x node
    = min(n x node, planned_load x capacity) - baskets, clipped at 0. It is < one node, so it never exceeds the
    old bound min(max(0, planned_load x capacity - baskets), node), and it is 0 when baskets use the whole planned-load
    capacity or when no node can be sold. n is rounded up with a 1e-12 relative tolerance so a demand that equals a
    whole number of nodes does not provision an extra node through floating-point noise.
    """
    ceiling = planned_load * capacity
    node = ceiling * node_share
    if node <= 0 or baskets <= 0:
        return 0.
    nodes = math.ceil(baskets / node * (1 - 1e-12))
    return max(0., min(nodes * node, ceiling) - baskets)


def resale_discount(mode, discount, cost_eur, spare_total, scale, anchor_price, elasticity, eur_per_usd):
    """Effective discount on spare capacity resold to third parties.

    discount: the ASSUMED fixed d. market: the spare quantity alone is sold into the M2 API demand curve that
    shares the fleet with subscribers, at min(unit cost, P_inv(Q_spare)): d = max(0, 1 - min(c, P_inv)/c).
    (M2 `equilibrium` = max(cost, clearing at full capacity) would always return the cost and prices the wrong
    quantity; DECISIONS #33, #39.)
    """
    if mode == "discount":
        return discount
    if mode != "market":
        raise ValueError(f"Unknown resale mode {mode}")
    if cost_eur is None:
        return None
    if cost_eur == 0 or spare_total <= 0:
        return 0.
    price = inverse_demand_usd(spare_total, scale, anchor_price, elasticity)
    if price is None:
        return None
    return max(0., 1 - min(cost_eur, price * eur_per_usd) / cost_eur)


@lru_cache(maxsize=1)
def _reference():
    profile = profile_from_row(next(row for row in load_comparisons() if row["id"] == BASE["profile_id"]))
    return profile, load_config()[1]


def _event(event_id, body):
    # Reuse one validated, dimensionless M2 timing envelope for each additional (M3-only) channel.
    severity = dict(body["severity"])
    additions = {}
    for key, maximum in EXTENSIONS.items():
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
    # Completeness: the replayed set is the whole frozen library unless an ASSUMED subset is declared.
    expected = set(library)
    subset = panel.get("assumed_subset")
    if subset is not None:
        years = subset.get("start_years")
        if (subset.get("classification") != "ASSUMED" or not subset.get("reason") or not years
                or not set(years) <= set(library)):
            raise ValueError("An analogue subset must be ASSUMED, give a reason and lie inside the frozen library")
        expected = set(years)
    if starts != expected:
        raise ValueError("Window set differs from the frozen library and no ASSUMED subset is recorded")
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


def scenario_cfg(config, scenario_id, basis):
    """M2 settings of a scenario: frozen BASE, then M3 structural defaults, then the scenario's own."""
    scenario = config["scenarios"][scenario_id]
    structural = {**config.get("structural_defaults", {}), **scenario.get("structural", {})}
    if structural.keys() - REGISTRY["settings"].keys():
        raise ValueError("Invalid structural scenario setting")
    return {**BASE, **structural, "basis": basis}


@lru_cache(maxsize=64)
def _reference_cost_cached(cfg_items, fx):
    profile, _ = _reference()
    return evaluate(profile, dict(cfg_items))["sustainable"] * fx


def reference_cost(config, scenario_id, basis, eur_per_usd):
    """January 2026 no-event, flat-electricity unit cost of the scenario (EUR/basket). It stays fixed through
    every paired intervention, energy replay and sensitivity override."""
    return _reference_cost_cached(tuple(sorted(scenario_cfg(config, scenario_id, basis).items())), eur_per_usd)


def _knobs(config, scenario_id, tier_id, overrides):
    _, consumer = _reference()
    scenario = config["scenarios"][scenario_id]
    knobs = {**V1_DEFAULTS, **config.get("defaults", {}), **config["tiers"][tier_id],
             "annual_speed_gain": scenario["annual_speed_gain"], "pass_through": scenario["pass_through"],
             "scarcity_surcharge": scenario["scarcity_surcharge"], "eur_per_usd": consumer.eur_per_usd}
    structural = {}
    for key, value in (overrides or {}).items():
        if key in knobs and key != "label":
            knobs[key] = value
        elif key in REGISTRY["settings"]:
            structural[key] = value
        else:
            raise ValueError(f"Unknown M3 override {key}")
    for key in ("anchor", "human_sessions", "agent_jobs", "overhead", "wtp_ceiling",
                "subsidy_eur", "premium_eur", "scarcity_surcharge"):
        bound(key, knobs[key], 0, 1e9)
    bound("anchor", knobs["anchor"], 0, 1e9, positive=True)
    bound("subscribers", knobs["subscribers"], 0, 1e9, positive=True)
    bound("subscriber_elasticity", knobs["subscriber_elasticity"], 0, 5)
    bound("pass_through", knobs["pass_through"], 0, 1)
    bound("margin", knobs["margin"], 0, .999999)
    bound("annual_speed_gain", knobs["annual_speed_gain"], -.95, 5)
    bound("eur_per_usd", knobs["eur_per_usd"], 0, 10, positive=True)
    bound("hicp", knobs["hicp"], -.05, .25)
    bound("resale_discount", knobs["resale_discount"], 0, 1)
    bound("contestable_markup", knobs["contestable_markup"], 0, 10)
    bound("proportional_rho", knobs["proportional_rho"], 0, 5)
    bound("vat_rate", knobs["vat_rate"], 0, 1)
    if knobs["model_rd_eur"] is not None:
        bound("model_rd_eur", knobs["model_rd_eur"], 0, 1e9)
    if knobs["anchor_indexation"] not in INDEXATIONS or knobs["pricing_regime"] not in REGIMES:
        raise ValueError("Unknown anchor indexation or pricing regime")
    if knobs["resale"] not in RESALE_MODES or knobs["fleet_sizing"] not in FLEET_SIZING:
        raise ValueError("Unknown resale mode or fleet sizing")
    if knobs["entrant_overhead"] is not None:
        bound("entrant_overhead", knobs["entrant_overhead"], 0, 1e9)
    if knobs["anchor_tax_basis"] != "net_of_vat":
        raise ValueError("Anchors are modelled net of VAT")
    return knobs, structural


def _physical(config, scenario_id, basis, cfg, speed_gain, extra_events, annual_inputs):
    """One pass of the frozen M2 engine per month. Independent of tier and consumer settings."""
    profile, _ = _reference()
    if cfg["profile_id"] != BASE["profile_id"]:
        raise ValueError("M3 baskets require the frozen profile")
    if cfg["days"] != 30:
        raise ValueError("M3 subscriber accounts require the fixed 30-day M2 period")
    levels = _annual_levels(annual_inputs)
    ids = list(config["scenarios"][scenario_id]["events"]) + list(extra_events)
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate event in a single scenario")
    compiled = [_event(key, config["events"][key]) for key in ids]
    events = tuple(ev for ev, _ in compiled if ev is not None)
    extensions = [item for _, item in compiled if item[1] is not None]
    months = []
    for month in range(HORIZON):
        monthly_cfg = cfg.copy()
        if levels is not None:
            # Replay the window's observed real relative path from the scenario's electricity anchor, never the
            # 2001-2014 nominal levels themselves; deflated by CPI-U (DECISIONS #22, #26).
            monthly_cfg["energy_usd_kwh"] = cfg["energy_usd_kwh"] * levels[month // 12]
        additions = dict.fromkeys(EXTENSIONS, 0.)
        extra_active = []
        for peaks, envelope in extensions:
            scale = envelope.channel_value("export_loss", month)
            if scale > 0 and any(peaks.values()):
                extra_active.append(envelope.name)
            for channel, peak in peaks.items():
                additions[channel] += peak * scale
        monthly_cfg["pipeline_nodes"] += math.floor(additions["pipeline_nodes_added"])
        rate = cfg["capital_rate"] + additions["capital_rate_added"]
        monthly_cfg["capital_rate"] = min(rate, CAPITAL_RATE_MAX)
        shocks, clipped, active = combine(events, month)
        factor = (1 + speed_gain) ** (month / 12)
        result, market, invalid = _evaluate_month(scaled_profile(profile, factor), monthly_cfg, factor, shocks, (1, 10))
        months.append(dict(result=result, market=market, invalid=invalid, markdown=additions["fee_markdown"],
                           capital_rate=monthly_cfg["capital_rate"], planned_load=monthly_cfg["planned_load"],
                           active=list(dict.fromkeys((*active, *extra_active))),
                           clipped=list(clipped) + (["fee_markdown"] if additions["fee_markdown"] > 1 else [])
                           + (["capital_rate_added"] if rate > CAPITAL_RATE_MAX else [])))
    return months


def _posted_real(knobs, anchor_real, cost, ref, baskets, short, entrant_overhead, markdown):
    """Real posted price under the named ASSUMED regime, before the subscriber response."""
    regime = knobs["pricing_regime"]
    if regime == "contestable_low_tier":
        # Explicit entrant (DECISIONS #41): an efficient open-weights host on the same unit-cost path, own overhead,
        # margin 0, right-sized fleet with no resale shortfall, cost-plus markup m: P = (b*c + overhead_e)*(1+m).
        if cost is None:
            return None
        price = (baskets * cost + entrant_overhead) * (1 + knobs["contestable_markup"])
    else:
        base = anchor_real
        if regime == "proportional":
            # posted = anchor * (c_t / c_0)^rho. No theoretical basis when inference is a small share of price.
            if cost is None:
                return None
            base = anchor_real * (cost / ref) ** knobs["proportional_rho"]
        price = base + knobs["premium_eur"] - knobs["subsidy_eur"]
        if short:
            price += knobs["scarcity_surcharge"]
        if regime == "sticky":
            # Additive two-sided pass-through of real unit-cost changes relative to the January 2026 reference.
            if knobs["pass_through"] and cost is None:
                return None
            if cost is not None:
                price += knobs["pass_through"] * baskets * (cost - ref)
    price = min(knobs["wtp_ceiling"], max(0., price))
    return price * (1 - min(1., markdown))


def _consumer(phys, cfg, knobs, ref, window_id):
    """Subscriber accounts for one consumer setting on one physical path."""
    _, consumer = _reference()
    fx = knobs["eur_per_usd"]
    work = Workload(knobs["human_sessions"], knobs["agent_jobs"],
                    consumer.baskets_per_session, consumer.baskets_per_job)
    b = work.baskets
    anchors = anchor_path(knobs["anchor"], knobs["anchor_indexation"], knobs["hicp"],
                          knobs["step_reset_threshold"])
    # model_rd_eur is unidentified (null): excluded from the account unless a sweep sets a value.
    overhead = knobs["overhead"] + (knobs["model_rd_eur"] or 0.)
    margin = knobs["margin"]
    keep = 1 - margin
    rows = []
    for month, (p, (anchor_real, sticker, index)) in enumerate(zip(phys, anchors)):
        result = p["result"]
        supply = Supply.from_m2(result, cfg["days"], knobs["subscribers"], fx)
        cost = supply.eur_per_basket
        cap = supply.baskets_per_subscriber
        eligible = supply.service_eligible
        short = not eligible or cap < b
        provisioned = result["provisioned_gpus"]
        node_share = cfg["gpus_per_node"] / provisioned if provisioned else 0.
        marginal = result["marginal"]
        avoidable = None if cost is None else max(0., cost - (marginal * fx if marginal is not None else 0.))

        def resale_cost(capacity, subscribers):
            """(shortfall per subscriber, effective discount). Spare = what the planned-load cost recovery assumes is
            sold beyond subscribers' baskets; with a right-sized fleet (default) the exact whole-node spare
            (whole_node_spare), always below one node's planned-load capacity per subscriber. No credit when subscribers use more than planned_load x capacity (F5).
            The loss per resold basket is capped at the avoidable cost c - marginal (F4)."""
            if not eligible:
                return 0., 0.
            if cost is None:
                return None, None
            if knobs["fleet_sizing"] == "right_sized":
                # Exact whole-node spare (M3.1, DECISIONS #46); capacity here is per subscriber at this subscriber count.
                spare = whole_node_spare(p["planned_load"], capacity, node_share, b)
            else:
                spare = max(0., p["planned_load"] * capacity - b)
            d = resale_discount(knobs["resale"], knobs["resale_discount"], cost, spare * subscribers,
                                p["market"]["demand_scale"], cfg["anchor_price"], cfg["elasticity"], fx)
            if d is None:
                return None, None
            return min(d * cost, avoidable) * spare, d

        shortfall, d = resale_cost(cap, knobs["subscribers"])
        inference = None if cost is None else cost * b
        spend = None if inference is None or shortfall is None else inference + overhead + shortfall
        sustainable = None if spend is None else spend / keep
        contestable = knobs["pricing_regime"] == "contestable_low_tier"
        entrant_overhead = knobs["entrant_overhead"] if knobs["entrant_overhead"] is not None else overhead
        price = _posted_real(knobs, anchor_real, cost, ref, b, short, entrant_overhead, p["markdown"])
        nominal = None if price is None else price * index
        # One-way demand response to the posted offer. No fixed-point repricing.
        elasticity = knobs["subscriber_elasticity"]
        active_subscribers = knobs["subscribers"]
        if elasticity:
            active_subscribers = (active_subscribers * (price / knobs["anchor"]) ** -elasticity
                                  if price is not None and price > 0 else None)
        offer = None
        if price is not None and active_subscribers is not None:
            offered = Supply.from_m2(result, cfg["days"], active_subscribers, fx)
            if contestable:
                # The entrant's own account: margin 0, its overhead, no resale shortfall.
                offer = feasibility(offered, work, price + knobs["subsidy_eur"], entrant_overhead, 0.)
            else:
                offered_shortfall, _ = resale_cost(offered.baskets_per_subscriber, active_subscribers)
                if offered_shortfall is not None:
                    offer = feasibility(offered, work, price + knobs["subsidy_eur"], overhead + offered_shortfall,
                                        margin)
        delivered = None if offer is None else offer["max_baskets"]
        share = None if delivered is None else min(1., delivered / b) if b else 1.
        feasible = None if offer is None else offer["feasible"]
        costs, fees, nominal_fees, break_even = {}, {}, {}, {}
        for fee in ILLUSTRATIVE_FEES:
            key = str(int(fee))
            # Closed form of households.feasibility at a fixed fee (tested equal): served in full and
            # overhead + inference + resale shortfall <= fee * (1 - margin).
            costs[key] = False if short else None if spend is None else spend <= fee * keep
            fees[key] = (False if feasible is False or (price is not None and price > fee)
                         else None if price is None else feasible)
            nominal_fees[key] = (False if feasible is False or (nominal is not None and nominal > fee)
                                 else None if nominal is None else feasible)
            break_even[key] = (None if short or inference is None or shortfall is None
                               else fee * keep - inference - shortfall)
        # Contestable rows never count toward cost proximity: the posted price is the entrant's, not this operator's.
        known = not contestable and price is not None and bool(sustainable) and feasible is not None
        rows.append(dict(
            month=month_label(month), year=2026 + month // 12, window_id=window_id,
            unit_cost_eur=cost, sustainable_fee_eur=sustainable, commercial_fee_eur=price,
            commercial_fee_nominal_eur=nominal, anchor_real_eur=anchor_real, anchor_nominal_eur=sticker,
            price_index=index, capacity_baskets=cap, requested_baskets=b, capacity_short=short,
            subscriber_share_of_capacity=None if not cap else b / cap,
            active_subscribers=active_subscribers, full_service=feasible,
            inference_eur=inference, overhead_eur=overhead, margin=margin, resale_shortfall_eur=shortfall,
            resale_discount_effective=d, capital_rate=p["capital_rate"],
            sessions_served=None if share is None else work.human_sessions * share,
            jobs_served=None if share is None else work.agent_jobs * share,
            cost_feasible=costs, commercial_feasible=fees, commercial_feasible_nominal=nominal_fees,
            break_even_overhead_eur=break_even,
            costs_eur_per_basket={k: v * fx for k, v in result["costs"].items()},
            equilibrium_usd_per_basket=p["market"]["equilibrium"], clearing_usd_per_basket=p["market"]["clearing"],
            demand_scale=p["market"]["demand_scale"], node_share=node_share, marginal_usd_per_basket=marginal,
            entrant_overhead_eur=entrant_overhead if contestable else None,
            market_out_of_bounds=p["invalid"],
            # Unknown only when the price or the sustainable fee is unknown; a capacity-short month is a known
            # failure of full service, so it is False, not None (QR4).
            fee_premium_fraction=None if price is None or not sustainable else price / sustainable - 1,
            cost_proximity={str(band): (None if not known else
                                        feasible is True and sustainable <= price <= sustainable * (1 + band / 100))
                            for band in (10, 20, 30)},
            substitutability=None, active_events=p["active"], clipped_channels=p["clipped"]))
    return rows


def run_settings(config, scenario_id, basis, tier_id, settings_list, *, extra_events=(), annual_inputs=None,
                 structural=None):
    """One physical M2 pass, then one subscriber account per consumer setting (dict of knob overrides).
    Settings may not change structural M2 inputs; pass those once as `structural`."""
    cfg = {**scenario_cfg(config, scenario_id, basis), **(structural or {})}
    resolved = []
    for setting in settings_list:
        knobs, extra = _knobs(config, scenario_id, tier_id, setting)
        if extra:
            raise ValueError("Consumer settings cannot change structural M2 inputs")
        resolved.append(knobs)
    speeds = {k["annual_speed_gain"] for k in resolved}
    if len(speeds) != 1:
        raise ValueError("All settings on one physical path share the efficiency path")
    if annual_inputs is not None and "energy_usd_kwh" in (structural or {}):
        raise ValueError("Choose either an energy-price window or a fixed override")
    phys = _physical(config, scenario_id, basis, cfg, speeds.pop(), extra_events, annual_inputs)
    window_id = None if annual_inputs is None else annual_inputs["start_year"]
    return [_consumer(phys, cfg, knobs, reference_cost(config, scenario_id, basis, knobs["eur_per_usd"]), window_id)
            for knobs in resolved]


def run_path(config, scenario_id, basis, tier_id, *, extra_events=(), overrides=None, annual_inputs=None):
    """Evaluate every month. annual_inputs is one historical window, never a scenario weight."""
    knobs, structural = _knobs(config, scenario_id, tier_id, overrides)
    consumer_overrides = {k: v for k, v in (overrides or {}).items() if k not in structural}
    return run_settings(config, scenario_id, basis, tier_id, [consumer_overrides], extra_events=extra_events,
                        annual_inputs=annual_inputs, structural=structural)[0]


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
    """Monthly first witnessed crossing and later infeasible spells at the full stated basket.
    Thresholds are real 2026 EUR, except `commercial_feasible_nominal` (nominal sticker <= nominal fee)."""
    if not months:
        raise ValueError("Threshold summary needs a monthly path")
    results = []
    for measure in (m for m in MEASURES if m in months[0]):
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
