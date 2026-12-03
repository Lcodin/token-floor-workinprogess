# M2.2 · Deterministic monthly event simulator, 2026-01 to 2036-12

**Everything below is conditional on ASSUMED inputs. These are illustrative scenario paths, not forecasts. No event, scenario
or outcome has a probability.**

## Design
- `src/token_floor/events.py`: contract plus the pure `Event.channel_value` time profile.
- `src/token_floor/simulator.py`: `combine`, `scaled_profile`, `run` (records per month), `simulate` (one regime),
  `simulate_all_regimes`, `first_month_thresholds`, `load_config`.
- `config/m2_2_events.json`: ASSUMED dated Event examples translating `config/m2_scenarios.json` (same severities), a "No events"
  baseline, two baseline-efficiency cases and the consumer assumptions (laboratory defaults).
- `scripts/run_m2_2.py` writes `data/processed/m2_2/paths.csv` and `summary.json`. Dashboard page "Event simulator 2026–2036".

## Equations (month t = 0..131, s = t − start)
1. Event profile for channel c with peak p: ramp `p·s/ramp` for `0 ≤ s < ramp`; hold `p` for `duration` months after the ramp
   (`None` = forever); then `p·(1 − (1 − persistence)·min(1, r/recovery))`, `r = s − ramp − duration`, held at
   `persistence·p` (recovery 0 steps to it at r = 0). Zero for s < 0.
2. `shock_c(t) = clip(Σ_events value_c(t), registry low, high)`; clipped channels are listed per month.
3. `factor(t) = (1+g)^(t/12)`; profile `output_tps ← output_tps·factor` (and `input_tps` if set; latencies unchanged, i.e. speed at
   fixed SLO). Event `speed_gain` then acts inside `structural.evaluate` on top: gains compose multiplicatively.
4. Rebound (DECISIONS #13): `evaluate` scales demand by `(1+speed_gain)^rebound` for events only. The simulator sets
   `cfg["demand_m"] ← demand_m·factor^rebound`, so baseline and event gains are treated alike. `structural.evaluate` is unchanged;
   the alternative of altering `demand_shock` would be clipped at [-0.95, 5] and mix with events. If the scaled `demand_m` exceeds
   the registry bound (1e8) evaluation raises, never silently clips. Default rebound is 0 and consumer outputs do not depend on demand
   scale, so rebound only changes the market-equilibrium fields of `evaluate`.
5. `Supply.from_m2(result, days, subscribers, EUR/USD)` → `commercial(regime)` → `ConsumerOutcome`. Affordability is not run (optional).

## Assumptions (all ASSUMED, 2026-12-03)
Event start/ramp/duration/recovery/persistence in the JSON; baseline efficiency 0%/yr and 30%/yr (30% is an illustrative round
number, not estimated); the laboratory consumer defaults (100,000 subscribers share the fleet, EUR 0.90/USD, EUR 20 anchor, 100 sessions ×
0.01 basket + 5 jobs × 0.2 basket, EUR 2 overhead, 20% margin, reference cost EUR 5, 50% pass-through, no scarcity surcharge,
frontier not supplied). Profile 95297 (M2 base). An `efficiency` column is added to `paths.csv`.

## Results (rebuild: `python scripts/run_m2_2.py`)
Workload = 2 baskets per subscriber-month. First month at which the month's cost and capacity meet the margin at a fixed illustrative fee
(regime independent):
- No baseline progress: EUR 20 from 2026-01; EUR 10 and EUR 5 not reached by 2036-12 in any scenario except "Efficiency breakthrough"
  (EUR 10 in 2029-03; EUR 5 not reached).
- Illustrative 30%/yr baseline: EUR 10 from 2026-04 and EUR 5 from 2030-08 with no events; 2029-08 with the efficiency breakthrough
  (gain +0.6 ramped from month 36); 2030-09 with the tariff shock; 2031-01 with the combined adverse scenario.
- Regime fees: Sticky stays at EUR 20. Pass-through cannot fall below EUR 15 under these defaults because the saving is capped by
  `pass_through × reference_cost × baskets` (0.5 × 5 × 2). So no regime fee reaches EUR 10 or EUR 5; that column describes the assumed
  regimes, not cost feasibility. Both are in `summary.json`.

## Limitations
- No cost of capital: hardware amortized without interest; an Economist memo on rates and macro channels is pending.
- Event timing and severities are illustrative; no historical or out-of-sample validation (M2.3). Passing tests is not validation.
- One benchmark profile, flat 30-day months, constant fleet size (no growth or retirement), no demand feedback on price in the consumer chain.
- Threshold months depend strongly on assumed baseline efficiency, margin, overhead and subscribers sharing the fleet.
- A month with no computable unit cost under pass-through keeps the fee at the anchor and reports `feasible=False` and served `None`.
- "Overlapping supply disruptions" exists only to exercise additive combination and clipping.

Tests: `python -m unittest discover -s tests` (64 tests).
