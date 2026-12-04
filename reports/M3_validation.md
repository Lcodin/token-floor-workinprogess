# M3 · Constrained Monte Carlo and validation

**Status (4 Dec 2026).**
- Built and reviewed: one QuantReviewer pass, PASS WITH FIXES, all fixes applied.
- Stops here for review before M4, per AGENTS.md.
- Baseline: commit `72c7243`; branch `quant-m3-codex`.
- History: Codex began the work and ran out of quota; Claude Code completed and corrected it (DECISIONS #20–#28).

## What M3 adds

M3 runs a conditional Monte Carlo layer on the frozen M2 engine and keeps three objects apart:
1. technical inference cost (EUR per matched basket);
2. the economically sustainable fee, `(baskets × cost + overhead)/(1 − margin)`, which is a feasibility condition;
3. the conditional commercial price: anchor ± two-sided pass-through of cost changes, plus a scarcity surcharge,
   capped at a willingness-to-pay ceiling, minus any price-war markdown, with optional subscriber elasticity.

Monthly paths run from 2026-01 to 2036-12; annual figures are December snapshots.

**Scenarios** (ASSUMED and unweighted):

| Scenario | Efficiency | Pass-through | Events and extras |
|---|---|---|---|
| Infrastructure Abundance | 30%/yr | 1.0 | Accelerated deployment |
| Balanced Growth | 15%/yr | 0.5 | None |
| Infrastructure Scarcity | 0%/yr | 0 | Export and construction restrictions; €2 surcharge when capacity is short |

**Tiers** are matched baskets, so a cut in usage never reads as a price cut:
- mainstream: 2 baskets per 30 days, €20 anchor;
- premium: 10 baskets, €100 anchor.

Nine modular shocks can be added to any scenario: price war, export restrictions, GPU tariff, electricity,
construction restrictions, accelerated deployment, efficiency breakthrough, compute demand, financing.

**What is stochastic, and why so little.** Of the 141 registered parameters, only the owned fleet's electricity
price has an observed series long enough to replay.
- The sample: 14 contiguous 11-year windows (starts 2001–2014) of EIA Oregon industrial retail prices.
- The windows are deflated by CPI-U and replayed as real relative paths from the engine's ASSUMED $0.12/kWh.
- Each window is enumerated once with equal ASSUMED weight.

Everything else is a named scenario input, as AGENTS.md M3 and BRAIN #6 require: costs, efficiency, usage, margins,
elasticities, FX and event timing. Rental quotes already include power, so Rental paths have zero variance
by construction; they serve as a control. **No scenario or event carries a probability.**

## Results (2026 price level; conditional on the named assumptions)

Sustainable fee, Dec 2036, EUR per subscriber per 30 days. Cells show the min–max over 14 windows where the windows
differ:

| Scenario | Owned mainstream | Rental mainstream | Owned premium | Rental premium |
|---|---|---|---|---|
| Abundance | 2.76 | 3.12 | 7.53–7.54 | 9.35 |
| Balanced | 2.97–2.98 | 4.36 | 8.61–8.63 | 15.54 |
| Scarcity | 4.02–4.04 | 10.39 | 13.86–13.94 | 45.71 |

**First month a fee is cost-feasible** (capacity ≥ basket and sustainable fee ≤ fee). Every one of the 14 windows
agrees unless shown otherwise.

| Case | €5 | €10 | €20 |
|---|---|---|---|
| Owned mainstream, Abundance/Balanced | 2026-01 | 2026-01 | 2026-01 |
| Owned mainstream, Scarcity | 2026-01, infeasible spell until 2031-12 (capacity) | same | same |
| Rental mainstream | Abundance 2030-08 · Balanced 2034-09 · Scarcity never | 2026-04 · 2026-06 · never | 2026-01 (Scarcity: spell to 2031-12) |
| Owned premium | never | Abundance 2029-05 · Balanced 2032-03 (4 windows) / 2032-04 (10) · Scarcity never | 2026-01 (Scarcity: spell to 2031-12) |
| Rental premium | never | Abundance 2036-01 · others never | Abundance 2030-04 · Balanced 2033-12 · Scarcity never |

**Commercial price.**
- The posted mainstream price stays near the €20 anchor: €18.98–20.00 Owned and €14.18–20.00 Rental in Dec 2036.
- **No scenario reaches a commercially posted €10 or €5 plan.**
- No case is within 10%, 20% or 30% of its sustainable fee: cost-proximity counts are 0 in every year with full
  service. Capacity-short years are unknown, not counted (280 window-years, all in Scarcity). In Dec 2036 the
  posted fee is about 5–7 times the Owned sustainable fee.
- Substitutability is unidentified and reported as null.

**Event impacts** (Balanced, Owned mainstream, same-window paired differences):

| Event | Effect |
|---|---|
| Price war | −€4.95 posted fee in 2028; sustainable fee unchanged |
| Export restrictions | −1.6 to −3.3 baskets of capacity per subscriber; no cost change |
| GPU tariff | +€0.16 sustainable fee at peak (2027) |
| Electricity shock | +€0.05 (2028) |
| Efficiency breakthrough | −€0.28 sustainable fee (2029) and +2.7 to +7.8 baskets |
| Compute demand | No consumer effect, by design (BRAIN #11) |

**Reading for the research questions.** These readings are conditional on the scenarios, not forecasts.
- On cost, a €5 mainstream plan is sustainable from 2026 on an owned fleet. On a rented fleet it needs sustained
  efficiency gains and becomes feasible in 2030–2034.
- Capacity shocks, not costs, are what make plans infeasible.
- €100-level usage (the premium basket) is cost-feasible at €20 on owned hardware from January 2026 in every
  scenario. In Scarcity, a capacity spell from 2027-02 to 2031-12 interrupts it.
- The gap between cost and posted price is set by the ASSUMED commercial mechanism, not by the data. Whether posted
  prices follow costs is exactly what the evidence cannot yet identify.

## Validation

| Check | Verdict | Evidence |
|---|---|---|
| Reproduces M2.3 (Owned, January 2026, 4-year life, 0% rate) | PASS | €4.0313 vs `life.json`, to 6 decimal places (test) |
| Reproduces M2.2 (Rental, January 2026; €5 first reached at 30%/yr) | PASS | €10.39; 2030-08 |
| Independent recomputation (QuantReviewer, own code) | PASS | Unit cost, sustainable fee and commercial fee for 4 windows match to 1e-13; 5,280 trajectory statistics recomputed from `paths` |
| Reproducibility | PASS | Same inputs and seed give identical exports; input SHA-256 hashes recorded |
| Sampler convergence (seeded draws vs exact library mean) | PASS | Error 3.9e-4 (n=1) → 9.4e-5 (16) → 1.0e-5 (256) → 5e-6 (4096) |
| Sampling-frame integrity | PASS | Windows verified against frozen EIA and CPI files; fabricated windows rejected; only registered OBSERVED inputs are replayed |
| Shock propagation | PASS | Electricity moves Owned only; deployment moves capacity only; compute demand leaves consumer outputs unchanged; export restrictions reduce capacity |
| Threshold logic (non-monotone, unknown, non-achievement) | PASS | Spell 2027-02 → 2031-12 checked by hand; unknown months give nulls |
| Schemas and identifiers | PASS | 17 datasets validate; ids resolve across files; malformed rows rejected |
| Historical predictive validation | **INCONCLUSIVE** | No consumer price or provider cost target after the freeze (as in M2.3) |
| Calibrated uncertainty about 2036 prices | **Not claimed** | Spreads are a 14-analogue range for one minor cost input |

Tests: `python -m unittest discover -s tests` gives **100 tests, OK (1 pre-existing skip)**. The 81 earlier tests
are unchanged. Passing tests check arithmetic and contracts, not empirical validity.

## Status of each part

| Status | What |
|---|---|
| Scientifically validated | That the arithmetic reproduces M2.2 and M2.3; the integrity of the sampling frame; reproducibility. |
| Conditional on assumptions | Every 2026–2036 level, threshold date and commercial price. Scenario parameters, tiers, events and the commercial mechanism are ASSUMED. |
| Inconclusive | Predictive validity, and any probability of €5–10 plans or of commoditization. |
| Ready for frontend integration | `exports/v1` + `contracts/schemas` + QUANT_DATA_CONTRACT.md (includes the mapping to the frontend's `m3_paths.json`). |
| Needs research | Distributions for GPU prices, efficiency, demand, margins and elasticity; a regional procurement electricity series; dated pass-through episodes; verified geography with capacity data (DATA_GAPS.md). |

## Reproduction

```bash
python scripts/build_m3_energy.py
python scripts/build_m3_registry.py
python scripts/export_m3.py --schema-out contracts/schemas          # exact mode
python scripts/export_m3.py --count 1000 --seed 7 --out <dir>        # optional sampled mode
python -m unittest discover -s tests
```
