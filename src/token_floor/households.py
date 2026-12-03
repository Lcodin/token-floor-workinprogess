"""Affordability uses total billed tokens in the chosen input/output mix."""
from dataclasses import dataclass
from math import isfinite

from .production import bound

def subscription(fee,low,high,heavy,overhead,margin,unit_cost):
    for k,v in (("fee",fee),("low",low),("high",high),("overhead",overhead)):
        bound(k,v,0,1e9)
    bound("heavy",heavy,0,1)
    bound("margin",margin,0,.999999)
    if high<low:
        raise ValueError("Heavy usage must be at least light usage")
    usage=(1-heavy)*low+heavy*high
    allowance=fee*(1-margin)-overhead
    ceiling=allowance/usage if usage else None
    spend=None if unit_cost is None else overhead+unit_cost*usage
    return dict(fee=fee,usage=usage,allowance=allowance,max_cost=ceiling,spend=spend,
                meets_margin=None if spend is None else spend<=fee*(1-margin),
                required_fee=None if spend is None else spend/(1-margin))

def indicators(result,cfg,profile):
    mix=1+profile.context/profile.generated
    cost=result["sustainable"]
    sub=subscription(cfg["monthly_budget"],cfg["usage_low"],cfg["usage_high"],cfg["heavy_share"],
                     cfg["subscription_overhead"],cfg["target_margin"],None if cost is None else cost/mix)
    gap=None if cost is None else result["posted"]/cost-1
    bill=result["posted"]/mix*sub["usage"]
    return dict(cost_per_total=None if cost is None else cost/mix,price_gap=gap,
                close=None if gap is None else abs(gap)<=cfg["cost_band"],monthly_api_bill=bill,
                affordable=bill<=cfg["monthly_budget"],substitutable=cfg["alternatives"]>=2 and cfg["quality_verified"],
                service_equivalent=result["eligible"] and cfg["quality_verified"],subscription=sub)


# M2.1 uses workload-equivalent baskets. Each basket carries the selected
# M2 profile's prompt burden and one million generated tokens.
REGIMES = ("Sticky pricing", "Competitive pass-through", "Scarcity and rationing", "Premium differentiation")


def nonnegative(**values):
    for name, value in values.items():
        if not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and nonnegative")


@dataclass(frozen=True)
class Supply:
    eur_per_basket: float | None
    baskets_per_subscriber: float
    service_eligible: bool

    def __post_init__(self):
        nonnegative(capacity=self.baskets_per_subscriber)
        if self.eur_per_basket is not None:
            nonnegative(cost=self.eur_per_basket)

    @classmethod
    def from_m2(cls, result, days, subscribers, eur_per_usd):
        for name, value in (("days", days), ("subscribers", subscribers), ("EUR per USD", eur_per_usd)):
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive")
        cost = result["sustainable"]
        return cls(None if cost is None else cost * eur_per_usd,
                   result["capacity"] * 30 / days / subscribers, result["eligible"])


@dataclass(frozen=True)
class Workload:
    human_sessions: float
    agent_jobs: float
    baskets_per_session: float
    baskets_per_job: float

    def __post_init__(self):
        nonnegative(**vars(self))
        if min(self.baskets_per_session, self.baskets_per_job) == 0:
            raise ValueError("Both workloads require positive basket intensity")

    @property
    def baskets(self):
        return self.human_sessions * self.baskets_per_session + self.agent_jobs * self.baskets_per_job


def feasibility(supply, work, fee, overhead, margin):
    """30-day EUR revenue net of tax. Net budget after margin and non-inference overhead."""
    nonnegative(fee=fee, overhead=overhead)
    bound("target margin", margin, 0, .999999)
    cost = supply.eur_per_basket
    use = work.baskets
    # Reuse the subscription budget identity with a single fixed expected load.
    account = subscription(fee, use, use, 0, overhead, margin, 0 if use == 0 else cost)
    budget = account["allowance"]
    available = supply.baskets_per_subscriber if supply.service_eligible else 0
    maximum = None
    if budget < 0 or available == 0:
        maximum = 0.
    elif cost is not None:
        maximum = available if cost == 0 else min(available, budget / cost)
    physically_possible = use <= available
    feasible = account["meets_margin"] if physically_possible else False
    if budget < 0:
        feasible = False

    def remaining(reserved, intensity):
        if maximum is None:
            return None
        return max(0., maximum - reserved) / intensity

    return dict(fee=fee, subscriber_cost=account["spend"], required_fee=account["required_fee"],
                basket_budget=budget, max_baskets=maximum, requested_baskets=use,
                max_sessions=remaining(work.agent_jobs * work.baskets_per_job, work.baskets_per_session),
                max_agent_jobs=remaining(work.human_sessions * work.baskets_per_session, work.baskets_per_job),
                physically_possible=physically_possible, feasible=feasible)


ILLUSTRATIVE_FEES = (5., 10., 20., 100.)


def thresholds(supply, work, overhead, margin, fees=ILLUSTRATIVE_FEES):
    """Feasibility conditions at illustrative EUR fees (not observed or Spotify prices).

    P_sustainable = (C_inference + C_other) / (1 - margin) is a feasibility identity, not a price forecast.
    For each fee: the highest EUR/basket at which the requested workload still meets the margin
    (break_even_unit_cost), and whether the active scenario's capacity and unit cost satisfy it.
    """
    rows = []
    for fee in fees:
        quote = feasibility(supply, work, fee, overhead, margin)
        budget = quote["basket_budget"]
        if budget < 0:  # overhead and margin alone exceed the fee: no unit cost can be afforded
            ceiling, condition = None, False
        else:
            ceiling = None if work.baskets == 0 else budget / work.baskets
            condition = (None if supply.eur_per_basket is None or ceiling is None
                         else supply.eur_per_basket <= ceiling)
        rows.append(dict(**quote, break_even_unit_cost=ceiling, overhead_covered=budget >= 0,
                         cost_condition=condition))
    return rows


def commercial(supply, work, regime, anchor, overhead, margin, *, reference_cost,
               pass_through, scarcity_surcharge, frontier_premium, frontier):
    nonnegative(anchor=anchor, reference_cost=reference_cost, surcharge=scarcity_surcharge,
                premium=frontier_premium)
    bound("pass through", pass_through, 0, 1)
    if regime not in REGIMES:
        raise ValueError("Unknown commercial regime")
    fee = anchor
    scarce = work.baskets > supply.baskets_per_subscriber or not supply.service_eligible
    if regime == "Competitive pass-through":
        if supply.eur_per_basket is None:
            raise ValueError("Pass-through needs a comparable current unit cost")
        saving = max(0., reference_cost - supply.eur_per_basket) * work.baskets
        fee = max(0., anchor - pass_through * saving)
    elif regime == "Scarcity and rationing" and scarce:
        fee += scarcity_surcharge
    elif regime == "Premium differentiation" and frontier:
        fee += frontier_premium
    result = feasibility(supply, work, fee, overhead, margin)
    # Explicit scarcity policy reserves human sessions before allocating agent jobs.
    cap = result["max_baskets"]
    served_basis = "budget and capacity"
    if cap is None and supply.baskets_per_subscriber >= 0:
        # Unit cost unknown: the budget may bind but cannot be evaluated; served quantities are upper bounds
        # set by physical capacity alone.
        cap = supply.baskets_per_subscriber if supply.service_eligible else 0.
        served_basis = "capacity only"
    if cap is None:
        sessions = jobs = None
    elif regime == "Scarcity and rationing":
        sessions = min(work.human_sessions, cap / work.baskets_per_session)
        jobs = min(work.agent_jobs, max(0., cap - sessions * work.baskets_per_session) / work.baskets_per_job)
    else:
        share = min(1., cap / work.baskets) if work.baskets else 0.
        sessions, jobs = work.human_sessions * share, work.agent_jobs * share
    return dict(**result, sessions_served=sessions, jobs_served=jobs, served_basis=served_basis,
                capability="frontier" if frontier else "legacy",
                agent_access=None if jobs is None else jobs > 0)


def affordability(offer, supply, budget, required_capability, min_sessions, min_jobs, providers=None):
    nonnegative(budget=budget, min_sessions=min_sessions, min_jobs=min_jobs)
    if required_capability not in ("legacy", "frontier"):
        raise ValueError("Unknown capability requirement")
    if providers is not None:
        nonnegative(providers=providers)
    def enough(value, minimum):
        return None if value is None else value >= minimum
    return {"Within monthly budget": offer["fee"] <= budget,
            "Capability requirement": required_capability == "legacy" or offer["capability"] == "frontier",
            "Human session allowance": enough(offer["sessions_served"], min_sessions),
            "Agent job allowance": enough(offer["jobs_served"], min_jobs),
            "Selected latency contract": supply.service_eligible and supply.baskets_per_subscriber > 0,
            "Two equivalent providers": None if providers is None else providers >= 2}
