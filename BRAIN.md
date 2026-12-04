# TOKEN-FLOOR · BRAIN (single source of context and logic)

Read this first. It replaces long prompts for any agent: Claude Code, Codex or subagents. Keep it under ~150
lines. **Update it in the same commit whenever a rule, a model choice or a milestone changes.** Details live in
the linked files; this file holds the logic and where to find things.

## 1. Mission
"What will intelligence cost in 2036?" Will consumer AI subscription prices rise or fall through 2036, and when
does AI become an affordable, Spotify-like mass-market utility (€20 → €5–10? €100 capability at €20? practically
unlimited)? Inference economics is an intermediate layer, not the goal.

## 2. Non-negotiable rules (full text: AGENTS.md)
- **Data integrity.** Never invent data, sources, dates or probabilities. Missing = null, never zero or
  unlimited. Tag every parameter OBSERVED / ESTIMATED / ASSUMED with unit, geography, date and source.
- **Time discipline.** No backfilling history from current pages. No look-ahead. No circular calibration. No
  in-sample "validation". Passing tests is not empirical validation.
- **Modelling restraint.** No Monte Carlo over arbitrary assumptions. No composite commodity index; report
  dimensions separately. No event probabilities.
- **Logs.** Material judgments go in DECISIONS.md; gaps and failed sources go in DATA_GAPS.md. Never relax a
  criterion to pass a gate.
- **Housekeeping.** Repo content in English. Small local commits; no push, deploy or paid services without
  explicit permission. No new heavy dependencies.

## 3. Core logic (why the model looks like this)
1. **Cost and price are different things.** Falling inference cost does not mean a falling subscription price.
   Observed: the ~USD 20 flagship tier stays flat. Firms adjust through better models, allowance changes and
   new tiers (USD 5–8 low; USD 100–500 high), not the sticker price.
2. **Scarcity is rationed through limits and model gating**, not price. Allowance status is "as stated on that
   page": documented unlimited / dynamic / undisclosed / numerical / relative / missing. Compare two allowance
   points only when `like_for_like()` holds: same unit, reset and known non-provisional bound.
3. **The M2 engine is a cost/capacity scenario engine**, not a consumer-price model:
   `P = max(C_sustainable, P_market_clearing)`. Keep it; don't extend it into pricing.
4. **The consumer layer keeps five objects apart:**
   - production cost
   - sustainable subscription economics: `P_sust = (C_inf + C_other)/(1 − margin)`. This is a feasibility
     condition, not a forecast.
   - nominal commercial price, set by a named regime: sticky / competitive pass-through / scarcity-rationing /
     premium differentiation
   - capability-fixed access price
   - allowances
5. **Two workload classes:** human-paced vs reasoning/agentic. A flat rate for human use is not unlimited
   agentic compute.
6. **Unidentifiable parameters are named ASSUMED scenario inputs**, never distributions: proprietary costs,
   usage, margins, elasticities, FX and fleet allocation.
7. **Technological progress enters exactly once.** `EfficiencyPath.factor(t) = (1+g)^(t/12)` multiplies
   measured throughput. Event `speed_gain` values are declared deviations on top of it. The market `rebound` applies
   symmetrically to both (`cfg["demand_m"] *= factor**rebound`, DECISIONS #14; market fields only). The consumer effect
   is the separate ASSUMED `workload_rebound` [0,2], default 0: baskets per session/job scale by
   `(factor*(1+speed_gain))**workload_rebound` (DECISIONS #16; review item C closed in substance).
8. **Combining events.** Events on the same channel add, then are clipped to the registry bounds; clipping is
   reported. Events have a start, ramp, duration, recovery and persistence, and no probabilities.
9. **Currency.** USD and EUR series are kept separate and never converted in data; FX appears only as an
   ASSUMED model input. €5/€10/€20/€100 are illustrative thresholds, not Spotify prices.
10. **Cost of capital is an ASSUMED input, not a finding.** Owned amortization is an annuity at `capital_rate`
    (default 0) with optional `residual_fraction`; scenario labels hyperscaler 6-8%, neocloud 10-13% are ASSUMED.
    Rental (7.912 USD/GPU-h) is an on-demand list price embedding lessor financing, utilisation risk and margin.
    Always show Owned and Rental side by side (3.51 vs 0.68 USD/basket). Accounting life is not economic life
    (life sweep in M2.3). See DECISIONS #17.
11. **Feasibility is not monotone.** Report first-reached month with last infeasible month and spells; never
    "feasible from". Rental ignores `energy_shock`; Demand surge equals No events in consumer outputs; residual
    capacity is assumed sold at sustainable cost. M3 (DECISIONS #33, #39-#40): fleets are right-sized, so resold
    spare per subscriber is the exact whole-node spare, below 0.75 × one node's capacity per subscriber (Owned and Rental; #46); a resale discount
    or at-market resale (inverse demand at the spare quantity) charges the shortfall to subscribers. The oversized
    fleet is the sensitivity variant `fleet_not_right_sized` only.
12. **M3 money is real 2026 EUR net of VAT** (euro-area HICP, ASSUMED 2%/yr). The default anchor is
    `nominal_sticky`: the nominal €20 sticker stays fixed and erodes in real terms. €5/10/20/100 are real 2026 EUR.
    Capital rates are real (Fisher). EUR/USD 0.9 is a real rate under relative PPP (DECISIONS #30-#31).

## 4. Status
- **Done:** M0 → M1.2 → M2 engine → M2.1 consumer panel and feasibility (two QuantReviewer passes, PASS WITH FIXES applied).
- **M2.2 closed at `e39f76a`:** deterministic monthly event simulator 2026-01 → 2036-12
  (`src/token_floor/simulator.py`, contract in `events.py`, ASSUMED presets in `config/m2_2_events.json`,
  `python scripts/run_m2_2.py` writes paths, summary and `sensitivity.csv` for both bases; dashboard page "Event simulator
  2026–2036"; report `reports/M2_2_event_simulator.md`). QuantReviewer M2.2 findings and Economist items applied
  2026-12-03 (DECISIONS #16-#17). The project owner confirmed the second independent review.
  The January 2026 rental break-even diagnostic is recorded in HANDOFF.md. The authorized M2.2
  extension adds temporary 10% and 75% rental discounts under decision #18. Feasible intervals
  with fixed and growing workloads are in the M2.2 report.
- **M2.3 completed:** [life sensitivity and historical validation](reports/M2_3_validation.md).
  Owned monthly fees required at the initial date span EUR 3.70–4.73. The frozen panel has 19 repeated
  USD prices, zero repeat EUR targets and zero eligible M2.2 cost or fee targets. Predictive verdict INCONCLUSIVE.
- **M3 v2 closed 2026-12-04 (QuantReviewer second pass: PASS, minor text fixes R1-R4 applied):** [report](reports/M3_validation.md).
  v1 review fixes plus the owner-approved v2 extension (DECISIONS #29-#38): real 2026 EUR with nominal-sticky
  anchors, resale of spare capacity, overhead grid, `sticky` / `contestable_low_tier` / `proportional` regimes, real
  capital rates, Oregon 2025 electricity anchor. Monte Carlo layer = exact replay of 14 electricity analogues; the
  scenario ensemble exhaustively enumerates 96 ASSUMED settings × 14 analogues per case (shares of a declared grid,
  never probabilities). Review fixes F1-F14 applied (DECISIONS #39-#43). Sticky pricing excludes posted €5 by
  construction; an explicit contestable entrant, posted = (baskets × cost + overhead) × (1+m), posts €5 on owned
  hardware from 2026-01 with overhead ≤ €2 and m ≤ 0.5 (a cost-plus rule: b·c + overhead ≤ €5/(1+m), not market evidence), on rented hardware from 2028-10 (Abundance) / 2031-03
  (Balanced) at m 0.2 and €1 (rent held flat). Exports `exports/v2`.
- **M3.1 built 2026-12-04 (DECISIONS #45-#47; awaiting QuantReviewer; model 3.2.0, contract 2.1.0, 26 datasets):**
  [report](reports/M3_1_validation.md). Exact factorial variance decomposition of the declared M3 v2 grid
  (`variance_decomposition.json`; shares describe the grid design, never probabilities), deterministic Sobol sweep of six
  ASSUMED continuous inputs with feasibility frontiers (`frontier_sweep.json`; "share of the swept space, not a
  probability"), exact whole-node spare (moves only d10/d50 settings, up to 6 months earlier for Rental mainstream
  EUR 5), and `engine_manifest.json` for the frontend Engine page.
- **M4a built 2026-12-04 (DECISIONS #49-#53; awaiting QuantReviewer; contract 2.2.0, 30 datasets):** [report](reports/M4a_validation.md).
  OBSERVED SEC capex panel (5 firms x 31 quarters), System Dynamics investment loop (third-order delay, fixed-life
  retirement, M2 cost engine) and deterministic threshold regimes with hysteresis. Official pattern check calibrated to filings
  <= 2025-03-31: hold-out FAIL (reviewer PASS WITH FIXES applied, #54); behavioural parameters stay ASSUMED. Also `frontier_points.json` (Sobol replay).
- **M5 phase 1 (design and pre-registration, DECISIONS #55-#64):** [design](reports/M5_design.md),
  [frozen criteria](reports/M5_preregistration.md), `config/m5_criteria.json` (sha256 of the markdown; `tests/test_m5_prereg.py`).
  Oligopoly pricing ABM: providers on M3/M4a cost and capacity state, quantile consumers (human-paced vs agentic), alternating-move
  local best response, no equilibrium claimed. Gate: reproduce unforced P1 (flat ~USD 20), P2 (low tier and a tier at 2x+ the flagship emerge), P3
  (impulse twin-run: scarcity rationed by allowances and gating); level criteria are conditional checks; beat cost-plus (all gate criteria) and static best response (P1a) by 0.25; FAIL is reported, criteria never change; H-B (post-freeze) reported, not in the gate. Allowance tightening over time is NOT established in the panel (G-M5-2), so P3 can reach only PASS-SIM-ONLY today.
  No simulation code yet.
- **Next:** M5 phase 2 (build, dev grid only, no pattern metric) then phase 3 (single scoring run) after the freeze commit and tag m5-prereg-v1 (evidence collection authorised after the freeze);
  M4 public platform. Each milestone needs explicit authorization. Probabilistic DBN rejected.
- **Live status, latest tests and commits:** HANDOFF.md.

## 5. Map
| What | Where |
|---|---|
| Rules, roadmap | AGENTS.md |
| Decisions / gaps | DECISIONS.md / DATA_GAPS.md |
| Latest state | HANDOFF.md |
| Consumer data | data/raw/m2_1 → `python scripts/build_consumer.py` → data/processed/m2_1 (DATA_DICTIONARY.md) |
| Evidence check | `python scripts/verify_consumer_evidence.py` (private captures in data/raw/private, gitignored) |
| Cost/capacity engine | src/token_floor/{production,market,structural}.py; config/m2*.json |
| Consumer layer | src/token_floor/{consumer_history,households}.py |
| M2.2 contract / simulator | src/token_floor/{events,simulator}.py; config/m2_2_events.json; scripts/run_m2_2.py |
| Dashboard | `python -m streamlit run dashboard/app.py` (dark, English, backend results only) |
| Tests | `python -m unittest discover -s tests` (unittest, not pytest) |
| M3 engine / exports | src/token_floor/m3.py; M3.1 anova, grid_variance, sobol, frontier, engine_manifest; config/m3*.json; `python scripts/export_m3.py --schema-out contracts/schemas` → exports/v2 (QUANT_DATA_CONTRACT.md) |
| M4a SD / capex | src/token_floor/{sd,sd_validation,sd_runs,sd_export,capex}.py; config/m4a.json; `python scripts/build_m4a_capex.py`, `python scripts/run_m4a.py` |
| Reports | reports/M*_*.md |

## 6. Agent workflow
- **QuantBuilder** (`.claude/agents/quant-builder.md`) builds. Each deliverable ends with a BUILD NOTE.
- **QuantReviewer** (`.claude/agents/quant-reviewer.md`) recomputes independently, files BLOCKER / MAJOR /
  MINOR findings and gives a verdict. It also runs market scans.
- **Economist** (`.claude/agents/economist.md`) covers interest rates and macro channels. It writes opinionated
  memos to QuantReviewer, who turns them into findings.
- **Cycle:** build → review → fix → second review → commit. The main session dispatches parallel workers;
  subagents cannot spawn subagents.
- **Codex** reads AGENTS.md, which points here. **Claude Code** reads CLAUDE.md, which imports this file. Do not
  duplicate this content elsewhere: link to it.
