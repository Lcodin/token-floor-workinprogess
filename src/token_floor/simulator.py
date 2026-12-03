"""M2.2 deterministic monthly simulator, 2026-01 (month 0) .. 2036-12 (month 131).

Chain per month: combine events -> scale profile throughput by the baseline efficiency factor ->
structural.evaluate -> households.Supply.from_m2 -> households.commercial. No randomness, no
probabilities. Every output is conditional on the ASSUMED inputs it was given.
"""
import json
from dataclasses import dataclass, replace

from .events import CHANNELS, HORIZON_MONTHS, ConsumerOutcome, ScenarioSpec, EfficiencyPath, Event
from .production import bound
from .households import REGIMES, Supply, Workload, commercial, thresholds
from .structural import BASE, REGISTRY, ROOT, ZERO, evaluate

EVENTS_CONFIG = ROOT / "config" / "m2_2_events.json"
THRESHOLD_FEES = (5., 10., 20.)


def month_label(month):
    return f"{2026 + month // 12}-{month % 12 + 1:02d}"


@dataclass(frozen=True)
class ConsumerAssumptions:
    """ASSUMED consumer-layer inputs (same meaning as the Subscription feasibility laboratory)."""
    subscribers: float = 100000
    eur_per_usd: float = .9
    anchor: float = 20.
    human_sessions: float = 100
    agent_jobs: float = 5
    baskets_per_session: float = .01
    baskets_per_job: float = .2
    overhead: float = 2.
    margin: float = .2
    reference_cost: float = 5.
    pass_through: float = .5
    scarcity_surcharge: float = 0.
    frontier_premium: float = 80.
    frontier: bool = False
    workload_rebound: float = 0.  # ASSUMED elasticity in [0, 2]: baskets per session/job scale by gain**it

    def __post_init__(self):
        bound("workload_rebound", self.workload_rebound, 0, 2)

    @property
    def workload(self):
        return Workload(self.human_sessions, self.agent_jobs, self.baskets_per_session, self.baskets_per_job)

    def workload_at(self, gain):
        """Workload when efficiency has improved by `gain` (baseline factor x (1+event speed_gain)): each session
        and job consumes gain**workload_rebound times the baskets. Unchanged at the default 0."""
        scale = gain ** self.workload_rebound
        return Workload(self.human_sessions, self.agent_jobs, self.baskets_per_session * scale,
                        self.baskets_per_job * scale)


@dataclass(frozen=True)
class MonthRecord:
    month: int
    supply: Supply
    efficiency_factor: float
    shocks: dict
    clipped_channels: tuple
    active_events: tuple
    outcomes: dict  # regime -> ConsumerOutcome
    workload: Workload = None  # workload actually applied this month (after workload_rebound)
    market: dict = None  # evaluate() market fields; all None when market_out_of_bounds
    market_out_of_bounds: bool = False


def combine(events, month):
    """Sum event deviations per channel, clip to registry bounds. Returns (shocks, clipped, active)."""
    shocks, clipped = dict(ZERO), []
    for channel in CHANNELS:
        total = sum(e.channel_value(channel, month) for e in events)
        low, high = REGISTRY["shocks"][channel][:2]
        if not low <= total <= high:
            clipped.append(channel)
            total = min(max(total, low), high)
        shocks[channel] = total
    active = tuple(e.name for e in events if any(e.channel_value(c, month) != 0 for c in e.severity))
    return shocks, tuple(clipped), active


def scaled_profile(profile, factor):
    """Baseline efficiency enters here, once: measured throughput x factor (input ceiling scaled too)."""
    changes = {"output_tps": profile.output_tps * factor}
    if profile.input_tps is not None:
        changes["input_tps"] = profile.input_tps * factor
    return replace(profile, **changes)


MARKET_FIELDS = ("demand_scale", "commercial_demand", "commercial_served", "rationed", "clearing", "equilibrium",
                 "premium", "served", "spare", "utilization", "regime")


def _evaluate_month(profile_t, cfg, factor, shocks, slo):
    """evaluate() with demand_m scaled by factor**rebound. If that scaled demand leaves the registry bounds or the
    representable price range, do not raise: evaluate with the unscaled demand for the supply side and return
    market fields None with market_out_of_bounds=True. Supply-side bound violations (e.g. output_tps) still raise."""
    scaled = {**cfg, "demand_m": cfg["demand_m"] * factor ** cfg["rebound"]}
    try:
        result = evaluate(profile_t, scaled, shocks, slo)
    except ValueError:
        result = evaluate(profile_t, cfg, shocks, slo)  # re-raises if the failure was not demand-related
        return result, {k: None for k in MARKET_FIELDS}, True
    return result, {k: result[k] for k in MARKET_FIELDS}, False


def _outcome(month, regime, supply, ca, work, shocks, clipped, active):
    try:
        offer = commercial(supply, work, regime, ca.anchor, ca.overhead, ca.margin,
                           reference_cost=ca.reference_cost, pass_through=ca.pass_through,
                           scarcity_surcharge=ca.scarcity_surcharge, frontier_premium=ca.frontier_premium,
                           frontier=ca.frontier)
    except ValueError:
        # Pass-through with no computable unit cost (ineligible service): no saving is measurable, so the
        # fee stays at the anchor and nothing is served or feasible.
        if regime != "Competitive pass-through" or supply.eur_per_basket is not None:
            raise
        # Nothing is served and nothing is feasible: 0.0, not None (None is reserved for unknown quantities).
        return ConsumerOutcome(month, regime, None, supply.baskets_per_subscriber, ca.anchor, 0., 0.,
                               False, clipped, active)
    return ConsumerOutcome(month, regime, supply.eur_per_basket, supply.baskets_per_subscriber, offer["fee"],
                           offer["sessions_served"], offer["jobs_served"], bool(offer["feasible"]),
                           clipped, active)


def run(spec, profile, cfg, consumer_assumptions=None, regimes=REGIMES, slo=(1., 10.)):
    """All months for the requested regimes. Returns a list of MonthRecord (one evaluation per month)."""
    ca = consumer_assumptions or ConsumerAssumptions()
    if isinstance(ca, dict):
        ca = ConsumerAssumptions(**ca)
    cfg = {**BASE, **(cfg or {})}
    records = []
    for month in range(HORIZON_MONTHS):
        shocks, clipped, active = combine(spec.events, month)
        factor = spec.efficiency.factor(month)
        # Rebound symmetry (DECISIONS #13): evaluate multiplies demand by (1+speed_gain)**rebound for event
        # gains only; the baseline factor gets the same demand response via cfg["demand_m"], leaving the
        # event channels (and their clipping) untouched.
        result, market, out_of_bounds = _evaluate_month(scaled_profile(profile, factor), cfg, factor, shocks, slo)
        supply = Supply.from_m2(result, cfg["days"], ca.subscribers, ca.eur_per_usd)
        # Consumer-side rebound (DECISIONS #16): cheaper tokens raise baskets per session and job.
        work_m = ca.workload_at(factor * (1 + shocks["speed_gain"]))
        outcomes = {r: _outcome(month, r, supply, ca, work_m, shocks, clipped, active) for r in regimes}
        records.append(MonthRecord(month, supply, factor, shocks, clipped, active, outcomes, work_m, market,
                                   out_of_bounds))
    return records


def simulate(spec, profile, cfg, consumer_assumptions=None, slo=(1., 10.)):
    """Monthly ConsumerOutcome list for spec.regime."""
    return [r.outcomes[spec.regime] for r in run(spec, profile, cfg, consumer_assumptions, (spec.regime,), slo)]


def simulate_all_regimes(spec, profile, cfg, consumer_assumptions=None, slo=(1., 10.)):
    """{regime: [ConsumerOutcome]} for the four named commercial regimes."""
    records = run(spec, profile, cfg, consumer_assumptions, REGIMES, slo)
    return {regime: [r.outcomes[regime] for r in records] for regime in REGIMES}


def reach_summary(flags):
    """Non-monotone-safe summary of a monthly boolean series (True = condition met).

    first_reached: first month the condition holds (None = never).
    last_infeasible_month: last month it fails (None = never fails).
    infeasible_spells: maximal failing runs (start, end) that begin after first_reached (feasibility lost again).
    feasible_every_month_from: first month from which it holds in every remaining month (None = fails in the last month).
    """
    flags = list(flags)
    first = next((m for m, ok in enumerate(flags) if ok), None)
    last_bad = max((m for m, ok in enumerate(flags) if not ok), default=None)
    spells, start = [], None
    for m, ok in enumerate(flags):
        if not ok and first is not None and m > first and start is None:
            start = m
        if ok and start is not None:
            spells.append((start, m - 1))
            start = None
    if start is not None:
        spells.append((start, len(flags) - 1))
    every = 0 if last_bad is None else (None if last_bad == len(flags) - 1 else last_bad + 1)
    return {"first_reached": first, "last_infeasible_month": last_bad, "infeasible_spells": spells,
            "feasible_every_month_from": every}


def first_month_thresholds(records, consumer_assumptions=None, fees=THRESHOLD_FEES):
    """Per illustrative EUR threshold, reach_summary() of two monthly conditions. Feasibility is NOT monotone in time
    (event shocks can undo it), so report first_reached together with last infeasible month and spells.

    cost_feasible[fee]: households.thresholds() says the month's unit cost and capacity meet the margin at that
        fixed fee for that month's workload (regime independent).
    regime_fee[regime][fee]: the regime's own fee is <= fee and the offer is feasible.
    """
    ca = consumer_assumptions or ConsumerAssumptions()
    flags = {fee: [] for fee in fees}
    for rec in records:
        work = rec.workload or ca.workload
        for row in thresholds(rec.supply, work, ca.overhead, ca.margin, fees):
            flags[row["fee"]].append(bool(row["feasible"]))
    regime = {}
    for name in records[0].outcomes:
        regime[name] = {fee: reach_summary([r.outcomes[name].feasible and r.outcomes[name].fee_eur <= fee
                                            for r in records]) for fee in fees}
    return {"cost_feasible": {fee: reach_summary(v) for fee, v in flags.items()}, "regime_fee": regime}


def load_config(path=EVENTS_CONFIG):
    """Parse config/m2_2_events.json into (efficiency cases, ConsumerAssumptions, {scenario: events})."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    eff = {k: EfficiencyPath(**v) for k, v in raw["efficiency_cases"].items()}
    ca = {k: v for k, v in raw["consumer_assumptions"].items() if k not in ("provenance", "note")}
    scenarios = {name: tuple(Event(**e) for e in body["events"]) for name, body in raw["scenarios"].items()}
    return eff, ConsumerAssumptions(**ca), scenarios, raw["label"]
