"""M4a System Dynamics investment loop and deterministic threshold regimes (DECISIONS #44, #49-#53).

A monthly, deterministic stock-and-flow environment around the existing M2 cost engine (production.produce and
market.settle/demand; no M2 file is modified). It is built to be the environment of a later agent-based model: the
investment rule and the regime rule are pure functions of observable state, so agents can replace them.

Stocks (all USD of capital, a scale-free unit: no output ratio depends on the USD-to-capacity convention):
    K        capital in service
    p1,p2,p3 capital under construction: a THIRD-ORDER material (Erlang-3) delay with mean construction_delay months
    (perceived demand pressure z_p and perceived margin m_p are information stocks, first-order smooths)

Flows:
    orders O_t            = max(0, R_t + (K (z_p/z* - 1) - w (P - tau_c R_hat))/tau_a) * clip(1 + beta (m_p - m*), 0, 3)
                            R_t: retirements this month; P = p1+p2+p3 (start of month); R_hat first-order smooth of R_t with
                            perception_time; tau_c construction_delay; w supply_line_weight; tau_a adjustment_time.
                            At zero demand growth z_p converges to z* (tested). With steady growth the lags leave
                            z_p above z*: z_p/z* - 1 is about gamma (tau_a + w tau_c), gamma the monthly growth of K
                            (measured values in reports/M4a_validation.md). SDParams.supply_line_form="legacy" is the
                            pre-declared form without tau_c R_hat (z settles near 1 + w tau_c/L even without growth);
                            it is used only for the official hold-out check.
    construction          p_i drain at rate p_i / (construction_delay/3); stage 1 is fed by orders
    completions           outflow of p3, added to K (and recorded per month)
    retirement            fixed economic life L months: the completions of month t - L leave K at month t (cohort exact)
    cash capex            ASSUMED identification: cash capex in month t equals orders O_t (spending starts at the order;
                          the delay governs when capacity enters service)

Utilization feedback (existing engine relations, one-month lag to avoid an algebraic loop):
    capacity_t = K_t * kappa_t, kappa from production.produce (per-GPU basket rate with the efficiency factor)
    unit cost  = produce(planned_load = u)["sustainable"]; it is exactly B + A/u (see CostTables)
    price      = max(c_plan, clearing_t) via market.settle, c_plan = unit cost at planned load = target utilization
                 (the price-setting cost); u_t = served/capacity
    z_t        = demand(c_plan) / capacity_t       demand pressure at the price-setting cost (can exceed 1: shortage)
    realised   c_real = unit cost at last month's utilization u_{t-1} (one-month lag, no algebraic loop)
    margin_t   = 1 - c_real / price_t: positive in scarcity (rent plus high load), zero at u = z*, negative in a glut
    Pricing at the PLANNED load keeps demand from depending on realised utilization: pricing at realised load would give
    the engine's full-cost relation a utilization death spiral for elasticity > 1 (low load -> high cost -> less demand).

Regimes (RegimeRule): glut / balanced / shortage switch on z_p crossing declared thresholds with hysteresis; a regime
alters two declared channels only (rental price multiplier on the Rental unit cost, and an allowance-tightening pressure
indicator). No probabilities.

Every behavioural parameter below is an ASSUMED scenario input with a declared range unless data/validation identifies
it (reports/M4a_validation.md); nothing here is a forecast.
"""
import math
from dataclasses import dataclass, replace

from .market import demand, settle
from .production import bound, produce
from .simulator import scaled_profile
from .structural import BASE, ZERO

HORIZON = 132
N_REF = 80000            # reference installed GPUs for per-GPU rates (80000 * 0.75 / 8 is a whole number of nodes)
SLO = (1., 10.)
LOAD_FLOOR = .05         # planned_load is clipped to [LOAD_FLOOR, 1] when fed to the cost engine
ORDERS_MULTIPLIER_CAP = 3.

# name -> (low, high, default, unit, meaning). All ASSUMED.
PARAMETERS = {
    "adjustment_time": (3., 36., 12., "months", "tau_a: time over which the capital gap is closed"),
    "construction_delay": (6., 36., 18., "months", "mean of the third-order (Erlang-3) construction delay"),
    "perception_time": (1., 12., 3., "months", "first-order smoothing time of perceived demand pressure and margin"),
    "supply_line_weight": (0., 1., 1., "fraction", "w: weight of capital under construction when closing the gap"),
    "margin_sensitivity": (0., 5., 1., "per unit margin", "beta: orders multiplier slope on perceived margin"),
    "target_utilization": (.5, .9, .75, "fraction", "z*: demand pressure at which no growth order is placed"),
    "target_margin": (0., .3, 0., "fraction", "m*: perceived margin at which the multiplier is 1"),
}
LIFE_YEARS = (3, 4, 5, 6)   # M2.3 accounting-life sweep (reports/M2_3_validation.md)

REGIME_NAMES = ("glut", "balanced", "shortage")


@dataclass(frozen=True)
class SDParams:
    adjustment_time: float = PARAMETERS["adjustment_time"][2]
    construction_delay: float = PARAMETERS["construction_delay"][2]
    perception_time: float = PARAMETERS["perception_time"][2]
    supply_line_weight: float = PARAMETERS["supply_line_weight"][2]
    margin_sensitivity: float = PARAMETERS["margin_sensitivity"][2]
    target_utilization: float = PARAMETERS["target_utilization"][2]
    target_margin: float = PARAMETERS["target_margin"][2]
    life_years: int = 4
    capital_rate: float = 0.   # ASSUMED, passed to the Owned amortization (same meaning as M2)
    # Supply-line form. "legacy": gap = K (z_p/z* - 1) - w P, the rule declared before the hold-out check (kept only for
    # that official check). "anchored" (default, F2): gap = K (z_p/z* - 1) - w (P - tau_c R_hat), the standard
    # anchoring-and-adjustment form, R_hat = first-order smooth of retirements with `perception_time`. It is a
    # specification correction (the legacy form has no desired supply line), not tuning.
    supply_line_form: str = "anchored"
    # Pricing regime (ASSUMED, named). "normal_cost": price = max(unit cost at planned load, clearing) (default).
    # "variable_cost": price = max(variable cost, clearing), the glut sensitivity (the operator fills capacity at
    # marginal cost); the investment signal z stays defined at the normal-cost price.
    pricing: str = "normal_cost"

    def __post_init__(self):
        for name, (low, high, *_rest) in PARAMETERS.items():
            bound(name, getattr(self, name), low, high)
        bound("life_years", self.life_years, 1, 10)
        if int(self.life_years) != self.life_years:
            raise ValueError("life_years must be a whole number of years")
        bound("capital_rate", self.capital_rate, 0, .3)
        if self.supply_line_form not in ("legacy", "anchored") or self.pricing not in ("normal_cost", "variable_cost"):
            raise ValueError("Unknown supply_line_form or pricing")

    @property
    def life_months(self):
        return int(self.life_years) * 12


@dataclass(frozen=True)
class RegimeRule:
    """Deterministic threshold regimes on a state variable x (here perceived demand pressure z_p).
    Entering glut at x <= glut_enter, leaving it at x > glut_exit; entering shortage at x >= shortage_enter, leaving
    it at x < shortage_exit. glut_enter < glut_exit <= shortage_exit < shortage_enter gives hysteresis bands in which
    the previous regime is kept. Regimes alter declared channels (`effects`), never a probability."""
    glut_enter: float = .55
    glut_exit: float = .65
    shortage_exit: float = .95
    shortage_enter: float = 1.05
    # ASSUMED channel values per regime: rental price multiplier (glut mirrors the 10% rental-discount preset of
    # DECISIONS #18, shortage is its symmetric premium) and a unit-free allowance-tightening pressure indicator
    # (its effect on allowances is not identified and is not modelled).
    rental_multiplier: tuple = (.9, 1., 1.1)
    allowance_pressure: tuple = (0., 0., 1.)

    def __post_init__(self):
        if not 0 < self.glut_enter < self.glut_exit <= self.shortage_exit < self.shortage_enter:
            raise ValueError("Require 0 < glut_enter < glut_exit <= shortage_exit < shortage_enter")
        if len(self.rental_multiplier) != 3 or len(self.allowance_pressure) != 3:
            raise ValueError("One value per regime (glut, balanced, shortage)")
        for v in self.rental_multiplier:
            bound("rental_multiplier", v, .1, 3., positive=True)
        for v in self.allowance_pressure:
            bound("allowance_pressure", v, 0, 1)

    def classify(self, x):
        """Regime with no memory (used only to initialise): the hysteresis band counts as balanced."""
        if x <= self.glut_enter:
            return "glut"
        return "shortage" if x >= self.shortage_enter else "balanced"

    def step(self, regime, x):
        """Next regime given the previous one and the state variable. Pure function of (regime, x)."""
        if regime == "glut" and x > self.glut_exit:
            regime = "balanced"
        elif regime == "shortage" and x < self.shortage_exit:
            regime = "balanced"
        if regime == "balanced":
            if x <= self.glut_enter:
                return "glut"
            if x >= self.shortage_enter:
                return "shortage"
        return regime

    def effects(self, regime):
        i = REGIME_NAMES.index(regime)
        return dict(rental_multiplier=self.rental_multiplier[i], allowance_pressure=self.allowance_pressure[i])


def spells(regimes):
    """Maximal runs of one regime: [{regime, start, end}] with inclusive 0-based month indices."""
    out, start = [], 0
    for m in range(1, len(regimes) + 1):
        if m == len(regimes) or regimes[m] != regimes[start]:
            out.append(dict(regime=regimes[start], start=start, end=m - 1))
            start = m
    return out


@dataclass(frozen=True)
class DemandPath:
    """Exogenous ASSUMED demand-scale growth: annual rate `base`, with inclusive month overrides
    ((first_month, last_month, annual_rate), ...). G(0) = 1 and G(t) = prod_{m=1..t} (1 + g_m)^(1/12)."""
    base: float
    overrides: tuple = ()

    def __post_init__(self):
        for g in (self.base, *(o[2] for o in self.overrides)):
            if not math.isfinite(g) or g <= -1:
                raise ValueError("annual demand growth must be finite and greater than -1")

    def growth_at(self, month):
        for start, end, g in self.overrides:
            if start <= month <= end:
                return g
        return self.base

    def levels(self, first, last):
        """G for months first..last (months may be negative; G(first) = 1)."""
        out, level = [1.], 1.
        for m in range(first + 1, last + 1):
            level *= (1 + self.growth_at(m)) ** (1 / 12)
            out.append(level)
        return out


class CostTables:
    """Per-month engine quantities from production.produce, computed once per (profile, config, efficiency, life).

    Unit cost at planned load u is exactly c(u) = c(1) + A (1/u - 1) because every fixed item is divided by
    rate * planned_load * uptime (production.produce); A is read from produce at u = 0.5. Rental splits into a fixed
    rent part F (scaled by the regime multiplier) and the variable part V (produce with rental_discount = 1)."""

    def __init__(self, profile, cfg, annual_gain, first_month, last_month, params, shocks=None):
        self.first, self.last = first_month, last_month
        shocks = {**ZERO, **(shocks or {})}
        base = {**BASE, **(cfg or {})}
        base.update(installed_gpus=N_REF, pipeline_nodes=0, delay_days=0, life_years=params.life_years,
                    capital_rate=params.capital_rate)
        self.anchor, self.elasticity, self.rebound = base["anchor_price"], base["elasticity"], base["rebound"]
        self.posted = base["commercial_price"] * (1 + base["markup"]) * (1 - base["subsidy"])
        self.usd_per_gpu = base["gpu_purchase_usd"] + base["host_cost_gpu"]
        self.factor, self.kappa = [], []
        self.owned_c1, self.owned_a, self.rental_f, self.rental_v, self.rental_c1 = [], [], [], [], []
        for t in range(first_month, last_month + 1):
            factor = (1 + annual_gain) ** (t / 12)
            p = scaled_profile(profile, factor)
            owned = {**base, "basis": "Owned"}
            r1 = produce(p, {**owned, "planned_load": 1.}, shocks, SLO)
            r5 = produce(p, {**owned, "planned_load": .5}, shocks, SLO)
            rent = {**base, "basis": "Rental", "planned_load": 1.}
            q1 = produce(p, rent, shocks, SLO)
            qv = produce(p, rent, {**shocks, "rental_discount": 1.}, SLO)
            if r1["capacity"] <= 0 or r1["sustainable"] is None:
                raise ValueError("Profile ineligible under the latency limits: no capacity in the SD environment")
            self.factor.append(factor)
            self.kappa.append(r1["capacity"] / N_REF / self.usd_per_gpu)
            self.owned_c1.append(r1["sustainable"])
            self.owned_a.append(r5["sustainable"] - r1["sustainable"])
            self.rental_c1.append(q1["sustainable"])
            self.rental_v.append(qv["sustainable"])
            self.rental_f.append(q1["sustainable"] - qv["sustainable"])

    def idx(self, month):
        return month - self.first

    @staticmethod
    def load(u):
        return min(1., max(LOAD_FLOOR, u))

    def owned_cost(self, month, u):
        i = self.idx(month)
        return self.owned_c1[i] + self.owned_a[i] * (1 / self.load(u) - 1)

    def rental_cost(self, month, u, multiplier=1.):
        i = self.idx(month)
        return self.rental_v[i] + multiplier * self.rental_f[i] / self.load(u)


class SDModel:
    """One deterministic run. `step()` is split into observe/decide/advance so an ABM can replace `decide`."""

    def __init__(self, tables, params, demand_path, rule=None, substeps=8):
        if substeps < 1 or int(substeps) != substeps:
            raise ValueError("substeps must be a positive integer")
        self.t, self.p, self.dp, self.rule, self.n = tables, params, demand_path, rule or RegimeRule(), int(substeps)
        self.alpha = 1 - math.exp(-1 / params.perception_time)
        self.stage_time = params.construction_delay / 3
        self.g_levels = demand_path.levels(tables.first, tables.last)

    # ----- initial state -------------------------------------------------------------------------------------
    def initial_state(self, capital, stages, completions_history, z0, scale0, regime=None):
        """completions_history: completions per month for the L+ months before month 0 (oldest first, last = month -1)."""
        need = self.p.life_months
        if len(completions_history) < need:
            raise ValueError("completions history must cover at least one economic life")
        s = dict(month=0, K=capital, stages=list(stages), comp=list(completions_history), hist=len(completions_history),
                 z_p=z0, m_p=0., u_prev=min(1., z0), regime=regime or self.rule.classify(z0), scale0=scale0, r_hat=0.,
                 cum=dict(orders=0., completions=0., retirements=0.))
        s["r_hat"] = self.retirement(s)     # smoothed retirements start at this month's retirement
        return s

    def retirement(self, s):
        j = s["hist"] + s["month"] - self.p.life_months
        return s["comp"][j] if j >= 0 else 0.

    # ----- one month -----------------------------------------------------------------------------------------
    def observe(self, s, retire):
        """Engine and market relations for the current month given K after retirement. Returns a dict of readings."""
        tb, m = self.t, self.t.first + s["month"]
        i = tb.idx(m)
        cap = (s["K"] - retire) * tb.kappa[i]
        if cap <= 0:
            raise ValueError("No capital in service")
        plan = tb.owned_cost(m, self.p.target_utilization)   # price-setting cost: planned load = target utilization
        real = tb.owned_cost(m, s["u_prev"])                  # realised unit cost at last month's utilization
        scale = s["scale0"] * self.g_levels[i] * tb.factor[i] ** tb.rebound
        variable = tb.owned_c1[i] - tb.owned_a[i]            # B in c(u) = B + A/u: cost with no fixed-cost recovery
        price_cost = variable if self.p.pricing == "variable_cost" else plan
        mk = settle(cap, price_cost, scale, tb.anchor, tb.elasticity, tb.posted, 1.)
        z = demand(plan, scale, tb.anchor, tb.elasticity) / cap
        margin = 1 - real / mk["equilibrium"]
        return dict(capacity=cap, cost=real, plan_cost=plan, scale=scale, z=z, u=mk["utilization"],
                    price=mk["equilibrium"], margin=margin, market_regime=mk["regime"], efficiency=tb.factor[i])

    def decide(self, s, obs, retire, z_p, m_p):
        """Investment rule (ASSUMED behaviour): replacement plus stock adjustment, scaled by the perceived margin."""
        p, K = self.p, s["K"] - retire
        pipeline = sum(s["stages"])
        if p.supply_line_form == "legacy":
            gap = K * (z_p / p.target_utilization - 1) - p.supply_line_weight * pipeline
        else:
            gap = K * (z_p / p.target_utilization - 1) - p.supply_line_weight * (pipeline - p.construction_delay * s["r_hat"])
        mult = min(ORDERS_MULTIPLIER_CAP, max(0., 1 + p.margin_sensitivity * (m_p - p.target_margin)))
        return max(0., retire + gap / p.adjustment_time) * mult

    def advance(self, s, orders, retire):
        """Integrate the stocks over one month with `orders` held constant: exact bookkeeping."""
        dt, T = 1 / self.n, self.stage_time
        s["K"] -= retire
        p1, p2, p3 = s["stages"]
        done = 0.
        for _ in range(self.n):
            r1, r2, r3 = p1 / T, p2 / T, p3 / T
            p1 += (orders - r1) * dt
            p2 += (r1 - r2) * dt
            p3 += (r2 - r3) * dt
            done += r3 * dt
        s["stages"] = [p1, p2, p3]
        s["K"] += done
        s["comp"].append(done)
        s["cum"]["orders"] += orders
        s["cum"]["completions"] += done
        s["cum"]["retirements"] += retire
        s["month"] += 1
        return done

    def step(self, s):
        retire = self.retirement(s)
        obs = self.observe(s, retire)
        s["z_p"] += self.alpha * (obs["z"] - s["z_p"])
        s["m_p"] += self.alpha * (obs["margin"] - s["m_p"])
        s["regime"] = self.rule.step(s["regime"], s["z_p"])
        s["r_hat"] += self.alpha * (retire - s["r_hat"])
        orders = self.decide(s, obs, retire, s["z_p"], s["m_p"])
        eff = self.rule.effects(s["regime"])
        tb, m = self.t, self.t.first + s["month"]
        row = dict(month=s["month"], orders=orders, retirements=retire, capital_in_service=s["K"] - retire,
                   under_construction=sum(s["stages"]), pipeline_stages=tuple(s["stages"]),
                   capacity_baskets=obs["capacity"], efficiency_factor=obs["efficiency"],
                   demand_pressure=obs["z"], perceived_pressure=s["z_p"], utilization=obs["u"],
                   price_usd_per_basket=obs["price"], unit_cost_owned_usd=obs["cost"], planned_cost_owned_usd=obs["plan_cost"],
                   margin=obs["margin"],
                   perceived_margin=s["m_p"], market_regime=obs["market_regime"], regime=s["regime"],
                   unit_cost_rental_list_usd=tb.rental_cost(m, s["u_prev"]),
                   unit_cost_rental_regime_usd=tb.rental_cost(m, s["u_prev"], eff["rental_multiplier"]),
                   allowance_pressure=eff["allowance_pressure"])
        s["u_prev"] = obs["u"]
        row["completions"] = self.advance(s, orders, retire)
        return row

    def run(self, s, months):
        return [self.step(s) for _ in range(months)]


# ----- initial states -------------------------------------------------------------------------------------------
def spin_up(orders, delay, substeps=8):
    """Pipeline response to a given monthly order series (USD), stages initially in steady state at orders[0]
    (orders before the first month are assumed equal to it). Returns (stages, completions per month)."""
    T, dt = delay / 3, 1 / substeps
    stages = [orders[0] * T] * 3
    comp = []
    for o in orders:
        p1, p2, p3 = stages
        done = 0.
        for _ in range(substeps):
            r1, r2, r3 = p1 / T, p2 / T, p3 / T
            p1 += (o - r1) * dt
            p2 += (r1 - r2) * dt
            p3 += (r2 - r3) * dt
            done += r3 * dt
        stages = [p1, p2, p3]
        comp.append(done)
    return stages, comp


def solve_initial(model, K0, stages, comp, target_orders, lo=.05, hi=6., iterations=80):
    """Initial demand pressure z0 such that the investment rule reproduces `target_orders` at month 0 (an initial
    condition, not a behavioural parameter). Returns (state, z0) or raises ValueError when the rule cannot reach it."""
    def build(z0):
        cap0 = (K0 - comp[len(comp) - model.p.life_months]) * model.t.kappa[model.t.idx(model.t.first)]
        cost0 = model.t.owned_cost(model.t.first, model.p.target_utilization)
        scale0 = z0 * cap0 * (cost0 / model.t.anchor) ** model.t.elasticity / model.g_levels[0] / \
            model.t.factor[0] ** model.t.rebound
        s = model.initial_state(K0, stages, comp, z0, scale0)
        retire = model.retirement(s)
        obs = model.observe(s, retire)
        s["m_p"] = obs["margin"]
        return s, model.decide(s, obs, retire, z0, obs["margin"])

    f_lo, f_hi = build(lo)[1] - target_orders, build(hi)[1] - target_orders
    if f_lo > 0 or f_hi < 0:
        raise ValueError("The investment rule cannot reproduce the observed order rate for these parameters")
    for _ in range(iterations):
        mid = (lo + hi) / 2
        if build(mid)[1] - target_orders < 0:
            lo = mid
        else:
            hi = mid
    z0 = (lo + hi) / 2
    return build(z0)[0], z0


def summary_stats(rows):
    """Peak and timing facts of one run (no probabilities)."""
    orders = [r["orders"] for r in rows]
    peak = max(range(len(rows)), key=lambda i: orders[i])
    return dict(peak_orders_month=peak, peak_orders_usd=orders[peak], final_orders_usd=orders[-1],
                min_utilization=min(r["utilization"] for r in rows), max_pressure=max(r["demand_pressure"] for r in rows))
