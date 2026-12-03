"""M2.2 interface contract: event -> cost/capacity channels -> consumer layer -> price/allowances.

DEFINED, NOT IMPLEMENTED. This module fixes the data that an M2.2 dynamic simulator must accept and
return, and validates it. It contains no time stepping, no event probabilities and no forecasts.

Pipeline (one evaluation per month t, 2026-01 = month 0, through 2036-12 = month 131):
1. Event.channel_value(channel, t) gives each event's deviation on an M2 shock channel
   (config/m2_parameters.json "shocks"; same units and bounds).
2. Combination: deviations of simultaneous events on the same channel ADD, then the sum is clipped
   to the registry bounds. Clipping is reported, never silent. No interaction terms unless a later
   decision names them.
3. token_floor.structural.evaluate(profile, cfg_t, shocks_t) yields sustainable cost, capacity and
   service eligibility. cfg_t carries the baseline efficiency path (see EfficiencyPath).
4. token_floor.households.Supply.from_m2(...) converts that result to EUR per basket and baskets per
   subscriber; households.commercial(...) applies ONE named commercial regime with its named
   assumptions; households.affordability(...) tests the configured dimensions.
5. ConsumerOutcome records the fee, allowances served and feasibility per month and regime.

Double counting rule: technological progress enters exactly once. Either the baseline uses a
historical capability-cost trend (EfficiencyPath.basis == "historical trend") or a bottom-up
hardware/software path ("bottom-up"), never both. Events may move "speed_gain" only as a discrete
deviation from that baseline (e.g. a breakthrough or regression), flagged with deviation_from_baseline.
"""
from dataclasses import dataclass, field
from math import isfinite

from .structural import REGISTRY

CHANNELS = tuple(REGISTRY["shocks"])
HORIZON_MONTHS = 132  # 2026-01 .. 2036-12
BASES = ("historical trend", "bottom-up")


def _whole(name, value, low=0, high=HORIZON_MONTHS):
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise ValueError(f"{name} must be a whole number of months in [{low}, {high}]")


@dataclass(frozen=True)
class Event:
    """A conditional scenario shock. severity maps channel -> peak deviation in registry units.

    Shape (to be implemented in M2.2): linear ramp over ramp_months from start_month to the peak,
    held for duration_months (None = permanent), then linear recovery over recovery_months to
    persistence * peak, which remains thereafter. No probability attaches to any event.
    """
    name: str
    start_month: int
    severity: dict
    ramp_months: int = 0
    duration_months: int | None = None
    recovery_months: int = 0
    persistence: float = 0.0
    deviation_from_baseline: bool = False
    provenance: str = "ASSUMED"

    def __post_init__(self):
        if not self.name:
            raise ValueError("Event needs a name")
        _whole("start_month", self.start_month, 0, HORIZON_MONTHS - 1)
        _whole("ramp_months", self.ramp_months)
        _whole("recovery_months", self.recovery_months)
        if self.duration_months is not None:
            _whole("duration_months", self.duration_months)
        if not self.severity:
            raise ValueError("Event must move at least one channel")
        for channel, value in self.severity.items():
            if channel not in CHANNELS:
                raise ValueError(f"Unknown channel {channel}")
            low, high = REGISTRY["shocks"][channel][:2]
            if not isfinite(value) or not low <= value <= high:
                raise ValueError(f"{channel} severity outside registry bounds [{low}, {high}]")
        if "speed_gain" in self.severity and not self.deviation_from_baseline:
            raise ValueError("speed_gain events must be declared deviations from the efficiency baseline")
        if not 0 <= self.persistence <= 1:
            raise ValueError("persistence must lie in [0, 1]")
        if self.duration_months is None and (self.recovery_months or self.persistence):
            raise ValueError("Permanent events have no recovery phase")
        if self.provenance not in ("OBSERVED", "ESTIMATED", "ASSUMED"):
            raise ValueError("Unknown provenance label")

    def channel_value(self, channel, month):
        raise NotImplementedError("Event time profiles are an M2.2 deliverable")


@dataclass(frozen=True)
class EfficiencyPath:
    """The single source of technological progress in the baseline. Annual fractional change in serving
    speed at fixed quality/SLO. ASSUMED unless an M2.3 validation estimates it out of sample."""
    basis: str
    annual_speed_gain: float
    provenance: str = "ASSUMED"

    def __post_init__(self):
        if self.basis not in BASES:
            raise ValueError(f"basis must be one of {BASES}")
        if not isfinite(self.annual_speed_gain) or not -0.95 <= self.annual_speed_gain <= 5:
            raise ValueError("annual_speed_gain outside the speed_gain registry bounds")


@dataclass(frozen=True)
class ScenarioSpec:
    """Inputs an M2.2 run must receive. Combined events are a tuple; regime is one named commercial regime."""
    efficiency: EfficiencyPath
    events: tuple = ()
    regime: str = "Sticky pricing"
    assumptions: dict = field(default_factory=dict)

    def __post_init__(self):
        from .households import REGIMES
        if self.regime not in REGIMES:
            raise ValueError("Unknown commercial regime")
        names = [e.name for e in self.events]
        if len(names) != len(set(names)):
            raise ValueError("Event names must be unique")
        if not all(isinstance(e, Event) for e in self.events):
            raise ValueError("events must be Event instances")


@dataclass(frozen=True)
class ConsumerOutcome:
    """One month of M2.2 output for one regime. None means not computable, never zero."""
    month: int
    regime: str
    eur_per_basket: float | None
    baskets_per_subscriber: float
    fee_eur: float
    sessions_served: float | None
    jobs_served: float | None
    feasible: bool
    clipped_channels: tuple = ()
    active_events: tuple = ()
