# M2.2 · Deterministic monthly event simulator, 2026-01 to 2036-12

**Everything below is conditional on ASSUMED inputs. These are illustrative scenario paths, not forecasts. No event, scenario
or outcome has a probability.**

## Design
- `src/token_floor/events.py`: contract plus the pure `Event.channel_value` time profile.
- `src/token_floor/simulator.py`: `combine`, `scaled_profile`, `run` (records per month), `simulate` (one regime),
  `simulate_all_regimes`, `first_month_thresholds`, `load_config`.
- `config/m2_2_events.json`: ASSUMED dated Event examples translating `config/m2_scenarios.json` (same severities), a "No events"
  baseline, two baseline-efficiency cases and the consumer assumptions (laboratory defaults).
- `scripts/run_m2_2.py` writes `data/processed/m2_2/paths.csv` (with `basis` and `efficiency` columns), `summary.json` and
  `sensitivity.csv`, always for two cost bases (Rental and Owned). Dashboard page "Event simulator 2026–2036" shows both.
- Owned hardware cost is `production.amortization_per_hour`; scenario labels for the cost of capital are in
  `config/m2_2_events.json` (`capital_rate_scenarios`).

## Equations (month t = 0..131, s = t − start)
1. Event profile for channel c with peak p: ramp `p·s/ramp` for `0 ≤ s < ramp`; hold `p` for `duration` months after the ramp
   (`None` = forever); then `p·(1 − (1 − persistence)·min(1, r/recovery))`, `r = s − ramp − duration`, held at
   `persistence·p` (recovery 0 steps to it at r = 0). Zero for s < 0.
2. `shock_c(t) = clip(Σ_events value_c(t), registry low, high)`; clipped channels are listed per month.
3. `factor(t) = (1+g)^(t/12)`; profile `output_tps ← output_tps·factor` (and `input_tps` if set; latencies unchanged, i.e. speed at
   fixed SLO). Event `speed_gain` then acts inside `structural.evaluate` on top: gains compose multiplicatively.
4. Rebound (DECISIONS #13): `evaluate` scales demand by `(1+speed_gain)^rebound` for events only. The simulator sets
   `cfg["demand_m"] ← demand_m·factor^rebound`, so baseline and event gains are treated alike. `structural.evaluate` is unchanged;
   the alternative of altering `demand_shock` would be clipped at [-0.95, 5] and mix with events. If the scaled `demand_m` leaves the
   registry bound (1e8) or the representable price range, the simulator does not raise: the record carries
   `market_out_of_bounds=True` and all market fields `None` (supply side still computed). A supply-side bound (`output_tps` > 1e9)
   still raises. `rebound` only changes market-equilibrium fields.
4b. Consumer rebound (ASSUMED `workload_rebound` in [0, 2], default 0; DECISIONS #16): with gain(t) = factor(t)·(1 + event speed_gain),
   baskets per session and per job are multiplied by `gain^workload_rebound` before `commercial`. This is what gives rebound a
   consumer effect (the `rebound` above does not). At 0 results are unchanged.
4c. Owned amortization (ASSUMED `capital_rate` r in [0, 0.30] fraction/yr nominal pre-tax, ASSUMED `residual_fraction` ρ in [0, 0.5], default 0):
   K = purchase·(1 + gpu_tariff) + host; per GPU-hour `(K − ρ·K·(1+r)^−n)·CRF(r, n)/8760`, `CRF = r/(1 − (1+r)^−n)`, exactly `1/n` at r = 0
   (so defaults reproduce the earlier results). n = `life_years` is an accounting life, not an economic life (DECISIONS #17).
   USD/GPU-h at r = 0/0.06/0.08/0.12, n = 4: 1.0274/1.1860/1.2408/1.3530.
5. `Supply.from_m2(result, days, subscribers, EUR/USD)` → `commercial(regime)` → `ConsumerOutcome`. Affordability is not run (optional).

## Cost basis (disclosure)
The earlier headline used Rental. Rental is the **on-demand list price 7.912 USD/GPU-h**, which embeds lessor financing,
utilisation risk and margin: 3.51 USD/basket at planned load 75% versus 0.68 USD/basket Owned (capital_rate 0). The two bases are
therefore reported side by side everywhere; neither is "the" cost. Under Rental `energy_shock` has no effect and `rental_pass` is the only
tariff channel; under Owned `gpu_tariff` acts through the purchase price. Owned EUR/basket at 2026-01 by ASSUMED capital rate
0 / 0.06 / 0.08 / 0.10 / 0.13: 0.6125 / 0.6744 / 0.6957 / 0.7174 / 0.7506 (Rental 3.1569). Scenario labels, all ASSUMED (only
9.00–9.25% coupons are verified; other cited rates are company-reported and used only as ASSUMED scenario labels): hyperscaler 6–8%, neocloud 10–13%. No secondary GPU price series exists (DATA_GAPS), so
`residual_fraction` stays 0 by default.

## Assumptions (all ASSUMED, 2026-12-03)
Event start/ramp/duration/recovery/persistence in the JSON; baseline efficiency 0%/yr and 30%/yr (30% is an illustrative round
number, not estimated); the laboratory consumer defaults (100,000 subscribers share the fleet, EUR 0.90/USD, EUR 20 anchor, 100 sessions ×
0.01 basket + 5 jobs × 0.2 basket, EUR 2 overhead, 20% margin, reference cost EUR 5, 50% pass-through, no scarcity surcharge,
frontier not supplied). Profile 95297 (M2 base). An `efficiency` column is added to `paths.csv`.

## Results (rebuild: `python scripts/run_m2_2.py`)
Workload = 2 baskets per subscriber-month. "First reached in" is the first month at which the month's cost and capacity meet the margin
at a fixed illustrative fee (regime independent). **Feasibility is not monotone**: events can undo it, so the report also gives the
last infeasible month and infeasible spells. "First reached" must never be read as "feasible from then on".

Headline, no events, both bases (first reached in; all values also in `summary.json`):

| Case | Rental EUR 5 | Rental EUR 10 | Rental EUR 20 | Owned EUR 5 | Owned EUR 10 | Owned EUR 20 |
|---|---|---|---|---|---|---|
| Baseline 0%/yr | not reached | not reached | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| Baseline 30%/yr | 2030-08 | 2026-04 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |

Among the original presets, under Rental at 0%/yr, EUR 10 is reached only with the efficiency breakthrough (2029-03) and EUR 5 in no scenario. The rental-discount extension below adds further crossings. Under 30%/yr, Rental EUR 5
moves to 2029-08 with the breakthrough, 2030-09 with the tariff shock and 2031-01 with the combined adverse scenario. Under Owned every
threshold holds from 2026-01 in the no-event paths, so the Rental/Owned gap, not the events, dominates the threshold dates.

Non-monotone cases (EUR 20, 0%/yr; infeasible spells after first reached, both bases alike):

| Scenario | Spell | Feasible every month from |
|---|---|---|
| Semiconductor export restrictions | 2027-05..2031-12 | 2032-01 |
| Combined adverse scenario | 2028-04..2030-10 | 2030-11 |
| Overlapping supply disruptions (clipping demo) | 2027-02..2028-12 | 2029-01 |

At 30%/yr, Overlapping disruptions lose EUR 10 and EUR 20 in 2027-03..2028-09 (feasible every month from 2028-10).

Regime fees: Sticky stays at EUR 20. Pass-through cannot fall below `20 − 0.5·5·2 = EUR 15` under the default reference_cost, so its EUR 5
and EUR 10 columns are **unreachable by construction** and describe the assumed regime, not cost feasibility. At 2026-01 under Rental
pass-through gives EUR 18.16 against the assumed EUR 20 anchor (the observed flagship series is in USD).

Reading notes. Under Rental `energy_shock` has no effect. "Demand surge" equals "No events" in consumer outputs (it moves only market
fields). The "Credit tightening (ASSUMED mapping to grid_delay)" preset is a labelled mapping, not an estimate; with the current fleet it
moves no threshold. Residual capacity is assumed sold at sustainable cost: planned load is 75% while subscriber fill falls from 70.5%
(2026-01) to 4.0% (2036-12, 30%/yr), so late-horizon costs assume the unused fleet is monetised elsewhere.

### Sensitivity (no events, g = 30%/yr unless varied; `data/processed/m2_2/sensitivity.csv`, generated by script)
First month reached ("lost again" = a later infeasible spell exists). Every varied value is ASSUMED; subscribers is an
ASSUMED fleet-per-subscriber ratio; capital_rate applies to Owned only (Rental n/a).

| Parameter | Value | Rental EUR 5 | Rental EUR 10 | Rental EUR 20 | Owned EUR 5 | Owned EUR 10 | Owned EUR 20 |
|---|---|---|---|---|---|---|---|
| reference | 30%/yr, margin 20%, overhead EUR 2, 0.90, 100k, rebound 0 | 2030-08 | 2026-04 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| baseline efficiency g | 0.2 | 2032-09 | 2026-05 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| baseline efficiency g | 0.4 | 2029-08 | 2026-03 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| baseline efficiency g | 0.5 | 2029-01 | 2026-03 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| margin | 0.1 | 2029-10 | 2026-01 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| margin | 0.3 | 2031-11 | 2026-12 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| margin | 0.4 | 2033-08 | 2027-11 | 2026-01 | 2026-12 | 2026-01 | 2026-01 |
| overhead EUR | 1.0 | 2029-01 | 2026-01 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| overhead EUR | 3.0 | 2033-08 | 2026-12 | 2026-01 | 2026-12 | 2026-01 | 2026-01 |
| EUR per USD | 0.85 | 2030-06 | 2026-01 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| EUR per USD | 0.95 | 2030-11 | 2026-06 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| subscribers (ASSUMED fleet-per-subscriber ratio) | 200000 | 2030-08 | 2027-05 | 2027-05 | 2027-05 | 2027-05 | 2027-05 |
| subscribers (ASSUMED fleet-per-subscriber ratio) | 500000 | 2030-11 | 2030-11 | 2030-11 | 2030-11 | 2030-11 | 2030-11 |
| subscribers (ASSUMED fleet-per-subscriber ratio) | 1000000 | 2033-07 | 2033-07 | 2033-07 | 2033-07 | 2033-07 | 2033-07 |
| workload_rebound | 0.25 | 2032-05 | 2026-05 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| workload_rebound | 0.5 | not reached | 2026-06 | 2026-01 | 2026-01 | 2026-01 | 2026-01 |
| capital_rate (Owned only) | 0.06 | n/a | n/a | n/a | 2026-01 | 2026-01 | 2026-01 |
| capital_rate (Owned only) | 0.08 | n/a | n/a | n/a | 2026-01 | 2026-01 | 2026-01 |
| capital_rate (Owned only) | 0.1 | n/a | n/a | n/a | 2026-01 | 2026-01 | 2026-01 |
| capital_rate (Owned only) | 0.13 | n/a | n/a | n/a | 2026-01 | 2026-01 | 2026-01 |

Largest levers on the Rental EUR 5 date: workload_rebound 0.5 (not reached), subscribers 1M (2033-07), margin 40% (2033-08), overhead EUR 3
(2033-08), g 20% (2032-09). Under Owned only margin 40% and overhead EUR 3 (EUR 5 in 2026-12) and subscribers (2027-05 to 2033-07) move any date;
capital rates up to 13% leave the Owned thresholds at 2026-01 because the Owned unit cost (EUR 0.75 at 13%) stays far below the EUR 5 budget.

## Limitations
- Cost of capital enters only as an ASSUMED Owned-basis annuity (default 0). Rental embeds financing at an unknown rate. Accounting life is not
  economic life; a life sweep 3/4/5/6 is scheduled for M2.3. No capital_rate_shift/rental_rate_pass channel (no vintage structure); no
  empirical calibration for a rental decline. The authorized rental stress is described below.
- Event timing and severities are illustrative; no historical or out-of-sample validation (M2.3). Passing tests is not validation.
- One benchmark profile, flat 30-day months, constant fleet size (no growth or retirement), no demand feedback on price in the consumer chain.
- Threshold months depend strongly on assumed baseline efficiency, margin, overhead and subscribers sharing the fleet.
- A month with no computable unit cost under pass-through keeps the fee at the anchor and reports `feasible=False` and served `0.0`.
- `workload_rebound` and `rebound` are ASSUMED elasticities without calibration; with `rebound` > 0 the market fields can leave bounds
  late in the horizon (`market_out_of_bounds`).
- "Overlapping supply disruptions" exists only to exercise additive combination and clipping.

Tests: `python -m unittest discover -s tests` (75 tests).

## Extension · GPU rental decline and recovery

The January diagnostic in HANDOFF.md puts a EUR 10 net subscription within a 5.09% rental discount at
fixed throughput and workload. EUR 5 requires a 69.92% discount. Two ASSUMED stress cases bracket these
thresholds with peak cuts of 10% and 75% to the reference 7.912 USD/GPU-hour, giving peak discounted
rates of 7.1208 and 1.978 USD/GPU-hour. The discount starts at zero in January 2027, reaches its peak
in January 2028 and begins its linear recovery from that peak in January 2029. Both rates return to
list in January 2030. The dates and depths are illustrative. Excess capacity is one possible economic
motivation. Physical fleet size, service speed and owned acquisition cost follow their existing paths.

**Months when the fixed net fee meets both cost and capacity requirements, Rental.** Each cell includes
every feasible interval through December 2036. “End” denotes the final simulated month.

| Annual serving-speed gain | Workload rebound | Fee | No discount | 10% peak discount | 75% peak discount |
|---|---:|---:|---|---|---|
| 0% | 0 or 0.5 | EUR 5 | Never | Never | Jan 2028–Jan 2029 |
| 0% | 0 or 0.5 | EUR 10 | Never | Aug 2027–Jun 2029 | Feb 2027–Dec 2029 |
| 30% | 0 | EUR 5 | Aug 2030–end | Aug 2030–end | Oct 2027–Sep 2029 and Aug 2030–end |
| 30% | 0 | EUR 10 | Apr 2026–end | Apr 2026–end | Apr 2026–end |
| 30% | 0.5 | EUR 5 | Never | Never | Dec 2027–Apr 2029 |
| 30% | 0.5 | EUR 10 | Jun 2026–end | Jun 2026–end | Jun 2026–end |

With the deep discount and 30% annual speed gains, the EUR 5 plan loses viability as rent recovers.
At fixed usage it becomes viable again in August 2030. When baskets per subscriber grow with the
square root of the speed gain (rebound 0.5), the second window disappears through 2036.
Consumer workload in this check responds to serving speed. A rent cut alone leaves workload unchanged.
Across the same cases Owned meets the EUR 5 and EUR 10 requirements in every month. EUR 20 is
feasible throughout on both bases. The fixed-fee test uses the assumed 20% margin, EUR 2 overhead,
100,000 subscribers and sale of residual capacity at sustainable cost.

Rebuild with `python scripts/run_m2_2.py`. In `summary.json`, `results` holds the default workload
and `rental_discount_workload_check` holds the paired rebound case, each with first crossing, last
infeasible month and subsequent infeasible spells. The event simulator dashboard exposes the presets.

**Build note.** Decision #18 records the rental equation and channel bounds. Rebuild the static peak
presets with `python scripts/run_m2.py` and the monthly paths with the command above. All 77 tests
passed via `python -m unittest discover -s tests`. QuantReviewer independently checked all 72
threshold summaries and the monthly costs and capacities in 6,336 rows. The 21,120 pre-extension
path rows matched the previous version. The second review cleared the currency-label correction.
