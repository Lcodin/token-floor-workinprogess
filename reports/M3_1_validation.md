# M3.1 · Variance decomposition, Sobol frontier sweep, exact whole-node spare, engine manifest

**Status (4 Dec 2026).** Built on the M3 v2 close (`99b7397`, QuantReviewer PASS), owner-approved in DECISIONS #44,
design in #45-#47. Model 3.2.0, data contract 2.1.0 (additive; 26 datasets in `exports/v2`). Not committed; awaiting
QuantReviewer. The M2 engine files are unchanged.

**Read this first.** Everything below is conditional on named ASSUMED scenario inputs. Two kinds of "share" appear and
neither is a probability:

- *variance shares* describe the declared, equally weighted grid (pricing x resale x overhead x analogue window): "share
  of the variance of the declared grid; describes the grid design, not uncertainty in the world";
- *swept-space shares* are fractions of 1,024 deterministic Sobol points: "share of the swept space, uniform design
  measure; not a probability".

Money is real 2026 EUR net of VAT (as in [M3_validation.md](M3_validation.md)).

## 1. Exact factorial variance decomposition (`exports/v2/variance_decomposition.json`)

**Method.** For a complete grid with equal weights the ANOVA/Hoeffding identity is exact:

```
mean_T(x_T)  = mean of y over the axes outside T
effect_S     = sum over T ⊆ S of (-1)^(|S|-|T|) mean_T            (mean_∅ = grand mean)
V_S          = mean over the axes in S of effect_S²
Var(y)       = Σ_S V_S         (all 15 non-empty subsets of the 4 factors; checked to 1e-9 relative at build time)
share_S      = V_S / Var(y)
```

Factors: pricing (8 variants), resale (d0, d10, d50, market), overhead (x0.5, x1, x2), analogue window (14 electricity
years): 1,344 grid points per case, 12 cases (scenario x basis x tier). Scopes: `pooled`, `sticky` (the five
indexation/HICP variants as the pricing factor) and `contestable` (the three markups). The pooled pricing main effect is
also split exactly into between-regime and within-regime parts. Outcomes: December 2036 sustainable fee and posted price,
and four "reached by 2036-12" indicators (EUR 5/10, `cost_feasible`/`commercial_feasible`). A first-reached month exists
only where a threshold is reached, so **never is a separate category**: the indicator is decomposed and the month is
described by per-level tables (`first_reached_by_level`: points, never count, min / lower median / max month). Nothing is
imputed. 216 rows: 130 decomposed, 86 zero-variance (outcome constant over the grid, shares null).

**Which scope to read.** The `pooled` scope weights the sticky and contestable regimes 5:3 only because five sticky and
three contestable variants were declared; DECISIONS #42 dropped pooled shares for that reason. Pooled rows are kept for
completeness and every one carries the label "regimes weighted 5:3 by declared variant count (#42 caveat)" (row `label`
and the schema description). The **sticky** and **contestable** scope rows are the headline; the exact pooled
between-regime / within-regime split is in `pricing_main_effect_split`. DECISIONS #48 reconciles this with #42.

**Reading (mainstream; shares of the variance of the declared within-scope grid; `python scripts/export_m3.py` regenerates).**

| Scope, outcome | Cases | Largest shares |
|---|---|---|
| Contestable, Dec 2036 posted price | Owned Abundance / Balanced / Scarcity | overhead 0.81 / 0.80 / 0.69; markup 0.15 / 0.17 / 0.28; markup x overhead 0.04 / 0.04 / 0.03 |
| | Rental Abundance / Balanced / Scarcity | overhead 0.79 / 0.69 / 0.32; markup 0.18 / 0.29 / 0.67 |
| Contestable, reached EUR 5 (commercial) | Owned Abundance, Balanced; Rental Abundance | overhead 1.000 |
| | Owned Scarcity; Rental Balanced | overhead 0.700; markup x overhead 0.200; markup 0.100 |
| | Rental Scarcity | zero variance (never reached) |
| Contestable, reached EUR 10 (commercial) | Rental Balanced; Owned Scarcity | markup x overhead 0.500; overhead 0.250; markup 0.250 |
| | Rental Scarcity | markup 0.571; markup x overhead 0.286; overhead 0.143 |
| Sticky, Dec 2036 posted price | all six | anchor-path variant 1.000 (posted price does not depend on overhead or resale) |
| Sticky, reached EUR 5 / EUR 10 | all six | zero variance except Rental Abundance EUR 10 (0.2 of points; anchor-path variant 1.000): sticky never posts EUR 5 (floor identity, #35) |
| Any scope, Dec 2036 sustainable fee | mainstream, all six | overhead 0.997-1.000 (Balanced Rental 0.997); resale <= 0.003; window <= 1.4e-5. Premium: Balanced Rental 0.988 |
| Pooled (5:3 caveat), reached EUR 5 commercial | Owned Abundance/Balanced; Rental Abundance | pricing 0.556; pricing x overhead 0.278; overhead 0.167 (restates that sticky cannot post EUR 5) |
| | Owned Scarcity; Rental Balanced | pricing x overhead 0.425; pricing 0.400; overhead 0.175 |

Three things to keep in mind. (1) The sustainable fee does not depend on the posted-price regime, so its pricing share is
exactly 0, and its overhead share is near 1 because the declared overhead values (EUR 1, 2, 4) span more than the
analogue-driven cost spread: the shares restate the grid design, not a finding about the world. (2) Inside the
contestable scope, overhead and markup are the two drivers of the posted price and cost pushes weight to the markup in
Scarcity (Rental 0.67); the analogue window carries at most 1.4e-5 of the variance of any pooled outcome, consistent with
electricity being a minor cost input. (3) Pooled between-regime variance is 0.73 / 0.80 / 0.32 of the Dec 2036 posted
price (Rental Abundance / Balanced / Scarcity) simply because sticky means (EUR 11.5-17.3) sit above contestable means
(EUR 4.4-13.5); this depends on the 5:3 declaration.

## 2. Sobol space-filling frontier sweep (`exports/v2/frontier_sweep.json`)

Scenario discovery over a declared box. 1,024 unscrambled Sobol points (Joe-Kuo `new-joe-kuo-6.21201`, Gray-code order,
point 0 = origin, no seed, no random numbers), per scenario x basis, mainstream tier, flat electricity anchor.
Every output is labelled "share of the swept space, uniform design measure; not a probability".

| Input (ASSUMED) | Range | Notes |
|---|---|---|
| overhead | EUR 0.5-4 real, per subscriber-month | owner range; grid is 1/2/4 |
| resale discount d | 0-0.5 | `cost_feasible` only |
| contestable markup m | 0.1-1.0 | `commercial_feasible` only |
| real capital rate | 0.03-0.14 | Owned only |
| electricity multiplier | 0.5-1.5 x 0.082 USD/kWh | Owned only |
| workload scale | 0.5-2 x (100 sessions + 5 agent jobs) | both measures |

Two measures from each run: `cost_feasible` (operator's own account at margin 0.2, fixed d) and `commercial_feasible`
under the contestable regime (entrant posts (baskets x cost + overhead) x (1 + m)). Dimensions that cannot matter are
listed as `inert_dimensions` in each row and checked by a test (markup for cost, d for commercial, capital and
electricity for Rental). "Feasible by" 2030-12 / 2033-12 / 2036-12 means the **first witnessed crossing** is at or before
that month; it does not say the fee stays feasible. Share of the swept box that is feasible by December 2036 (mainstream):

| Scenario | Basis | cost EUR 5 | cost EUR 10 | commercial EUR 5 | commercial EUR 10 |
|---|---|---:|---:|---:|---:|
| Abundance | Owned | 0.916 | 1.000 | 0.732 | 1.000 |
| Abundance | Rental | 0.803 | 1.000 | 0.627 | 1.000 |
| Balanced | Owned | 0.849 | 1.000 | 0.658 | 1.000 |
| Balanced | Rental | 0.453 | 1.000 | 0.281 | 0.937 |
| Scarcity | Owned | 0.376 | 0.612 | 0.260 | 0.603 |
| Scarcity | Rental | 0.002 | 0.280 | 0.001 | 0.149 |

(All three deadlines are in the export; e.g. Balanced Rental commercial EUR 5 is 0.052 / 0.141 / 0.281 by 2030-12 /
2033-12 / 2036-12, Abundance Rental 0.208 / 0.478 / 0.627. In Scarcity nothing new is reached after 2030.)
These shares depend on the box: extending overhead or workload upward lowers them; extending downward raises them.
Overhead and workload are first-order drivers: for Balanced Rental the cost-EUR-5-by-2036-12 share is 0.787 in the lower
half of the overhead range and 0.119 in the upper half, and 0.617 versus 0.289 for workload (commercial EUR 5: 0.512 /
0.051 and 0.426 / 0.137). They are not the
probability that a EUR 5 plan appears.

**Boundary.** Because feasible regions here are wide, the minimal box of feasible points is close to the whole box
(for example Balanced Owned cost EUR 5 by 2036-12: overhead up to EUR 3.77 but every other input at an extreme is still
feasible for some other setting), so the informative objects are the per-pair frontier tables (`pair_frontiers`: eight
equal-width bins of the first input with the feasible count and the minimum and maximum of the second input among
feasible points) and the boundary points. A boundary point is a pair of coordinates, `feasible_side` and
`infeasible_side`, less than 1e-3 apart in unit-cube distance, found by 14-step bisection between a feasible sweep point
and its nearest infeasible one; the tests re-evaluate both sides with the engine and require them to straddle the
deadline. It is a crossing of that segment, not the whole boundary. Example (Balanced Rental, cost EUR 5 by 2036-12):
overhead EUR 1.81, d 0.19, workload x1.46 is a feasible/infeasible crossing.

Electricity range. The 0.5-1.5 multiplier (0.041-0.123 USD/kWh) is a purely ASSUMED stress band. For context, the
observed CPI-deflated analogue span relative to each window's first year is 0.87-1.10 (14 windows, `_annual_levels`);
the nominal 2001 Oregon price (0.0421) is not a real-terms floor and the M2 default 0.12 is itself ASSUMED.

## 3. Exact whole-node spare (QuantReviewer R1; DECISIONS #46)

```
node  = planned_load x capacity x node_share        (one node's planned-load baskets per subscriber)
n     = ceil(baskets / node)                        (whole nodes needed; 1e-12 relative tolerance)
spare = max(0, min(n x node, planned_load x capacity) - baskets)
```

Provisioned whole nodes minus nodes needed, times the node's capacity, capped by the right-sized fleet. It is below one
node and never above the v2.1 bound `min(max(0, planned_load x capacity - baskets), node)` (unit-tested on a grid and on
engine rows); it is 0 when baskets exhaust the planned-load capacity or no node exists. `fleet_not_right_sized` is unchanged.

**Deltas against the v2 exports (recompute: `python scripts/export_m3.py --out <dir>` at 99b7397 versus now).**

- Unchanged: every d0 and at-market-resale setting (shortfall is 0), every default-setting dataset (`paths`, `thresholds`,
  `trajectories`, `overview`, `cost_breakdown`, `break_even_overhead`, `event_impacts`, `analogue_support`), and all
  pinned December 2036 default values (Owned 2.76150 / 3.00218 / 4.29668).
- Changed: `ensemble_paths` 384 of 1,152 rows (the d10 and d50 settings), `ensemble_thresholds` 240 of 1,152 rows,
  `ensemble_summary` 87 of 132 rows and `sensitivity` 8 of 336 rows.

Mean December 2036 sustainable fee over d10 and d50 settings, before and after (EUR real, 72 settings per row):

| Basis | Tier | d | Before | After | Mean change | Max abs change |
|---|---|---|---:|---:|---:|---:|
| Owned | mainstream | 0.1 | 3.7850 | 3.7749 | -0.0100 | 0.0261 |
| Owned | mainstream | 0.5 | 3.8260 | 3.7927 | -0.0333 | 0.0792 |
| Owned | premium | 0.1 | 11.6329 | 11.5824 | -0.0505 | 0.1308 |
| Owned | premium | 0.5 | 11.8383 | 11.6711 | -0.1672 | 0.4000 |
| Rental | mainstream | 0.1 | 6.4156 | 6.3896 | -0.0260 | 0.0620 |
| Rental | mainstream | 0.5 | 6.5876 | 6.4586 | -0.1290 | 0.3100 |
| Rental | premium | 0.1 | 24.7883 | 24.6597 | -0.1287 | 0.3100 |
| Rental | premium | 0.5 | 25.6489 | 25.0052 | -0.6437 | 1.5540 |

`cost_feasible` first-reached months move earlier only (settings changed out of 288 per row; shift in months of the
analogue-mean first-reached month):

| Basis, tier, fee | Changed | Mean shift | Range |
|---|---:|---:|---|
| Rental mainstream EUR 5 | 48 | -2.17 | -6 to -1 |
| Rental mainstream EUR 10 | 56 | -1.00 | -1 |
| Rental premium EUR 10 | 24 | -4.00 | -6 to -2 (8 settings change never-count) |
| Rental premium EUR 20 | 72 | -3.11 | -10 to -1 |
| Owned premium EUR 5 | 16 | -15.50 | -28 to -3 |
| Owned premium EUR 10 | 40 | -2.83 | -5 to -0.86 |
| Owned premium EUR 20 | 24 | -1.00 | -1 |

Largest change in any grid share (December, any year): `share_cost_feasible` at EUR 5 +0.1666, at EUR 10 +0.0834,
at EUR 20 +0.1667; all commercial-feasible shares are unchanged. Mainstream December 2036 shares do not move. The
reviewer's R1 expectation is confirmed: Rental mainstream discounted-resale EUR 5 dates move up to 6 months earlier
(Balanced d50, overhead EUR 1: 2032-02 -> 2031-08; Balanced d50, EUR 2: 2035-08 -> 2035-07; Abundance d50, EUR 1:
2029-04 -> 2029-01). The mainstream date table in M3_validation.md is updated.

**Sawtooth and conditionality (reviewer finding 2).** The whole-node spare is a sawtooth in baskets/node: it jumps back to
a full node's worth whenever demand just exceeds a whole number of nodes, and it scales as 1/subscribers because the
node is a fixed block of the fixed M2 fleet. It therefore depends non-monotonically on the ASSUMED 100,000 subscribers,
and every date shift above is **conditional on subscribers = 100,000 (ASSUMED)**. Balanced Rental mainstream d50,
December 2036 (test-pinned):

| Subscribers | Shortfall (EUR) | First cost-feasible EUR 5 |
|---|---:|---|
| 30,000 | 0.0141 | 2036-11 |
| 100,000 | 0.1655 | 2035-07 |
| 300,000 | 0.0141 | 2034-12 |

The M2 fleet is fixed, so large subscriber counts also bind capacity (spare shrinks as baskets approach 0.75 x capacity);
the d0 and at-market results do not depend on this.

## 4. Engine manifest (`exports/v2/engine_manifest.json`)

Eleven modules read from the repository: IMPLEMENTED: M2 engine, M2.2 event simulator, M2.3 validation, M3 ensemble, M3.1
decomposition, M3.1 Sobol frontier; PLANNED: M4a System Dynamics, threshold regimes, M5 ABM (only what DECISIONS #44
says; unspecified fields are null); REJECTED: probabilistic DBN, estimated Markov switching (reason: no data to identify
transition or conditional probabilities; would introduce event probabilities). Each carries inputs, outputs, plain-text
equations, source files, commits, data files fed, tests and limitations. The M3.1 modules have no commit yet.
A test checks that every listed path exists and every commit resolves in git.

## 5. Validation of this milestone

| Check | Verdict | Evidence |
|---|---|---|
| Decomposition identity | PASS | terms sum to total variance to 1e-12 (unit tests on arbitrary, additive and XOR functions); every export row sums to 1 within 3e-5 (rounded shares) |
| Independent recomputation | PASS | balanced Owned mainstream mean and variance of the Dec 2036 sustainable fee from `ensemble_paths.json` within 1e-3 and 2e-3 relative (4-digit rounding); indicator means equal the exact fractions of `ensemble_thresholds.json` |
| Sobol determinism and net properties | PASS | identical reruns, prefix-nested, no random module, every 1-D projection stratified over 1,024 cells, 4 x 4 boxes filled once by the first 16 points, known leading points |
| Frontier straddling | PASS | every boundary point's two sides re-evaluated through `m3.run_path`; feasible side feasible, infeasible side not (more than 150 points) |
| Whole-node spare | PASS | arithmetic and edge cases, <= old bound on a 216-point grid, engine shortfall equals the independent formula |
| Manifest | PASS | paths exist, commits resolve, statuses and reasons |
| Historical predictive validation | **INCONCLUSIVE** | unchanged; nothing here is empirical validation |

Tests: `python -m unittest discover -s tests` -> **142 tests, OK (1 pre-existing skip)**, 4-12 min; 28 of them are new in
`tests/test_m3_1.py` (the release rebuild test also regenerates the three new datasets byte for byte). Regeneration and
open issues are in the BUILD NOTE below.

## BUILD NOTE

**What changed.** New: `src/token_floor/{anova,grid_variance,sobol,frontier,engine_manifest}.py`, `tests/test_m3_1.py`,
`exports/v2/{variance_decomposition,frontier_sweep,engine_manifest}.json` with schemas in `contracts/schemas`. Changed:
`src/token_floor/m3.py` (`whole_node_spare`), `scripts/export_m3.py`, `scripts/m3_schemas.py`,
`scripts/build_m3_registry.py`, `config/m3.json` and `config/m3_evidence.json` (model 3.2.0; 176 registry parameters),
`tests/test_m3_audit.py` (independent `_spare` helper), all other `exports/v2` and schema files (contract 2.1.0), and the
docs (this report, M3_validation.md, QUANT_DATA_CONTRACT.md, DECISIONS #45-#47, DATA_GAPS.md, BRAIN.md, HANDOFF.md).

**Equations.** As in sections 1-3.

**Assumptions (labels).** Sweep ranges: ASSUMED (DECISIONS #45). Grid values: ASSUMED (unchanged from #36). Right-sized
operator behaviour and planned load 0.75: ASSUMED. Joe-Kuo direction numbers: published constants, checked against the
source file.

**Recompute.**
`python scripts/build_m3_registry.py && python scripts/export_m3.py --schema-out contracts/schemas`
(about 3 minutes) and `python -m unittest discover -s tests`. A single case's sweep:
`python -c "import sys; sys.path.insert(0,'src'); from token_floor import m3, frontier; print(frontier.sweep_rows(m3.settings(), 'balanced', 'Rental')[0])"`.

**Known weaknesses.** Shares of a declared grid or box depend on the declared values. The pooled decomposition mixes two
pricing regimes that respond to different inputs, so interaction terms partly encode that structure; scope-specific rows
are provided. Premium-tier frontiers and an analogue-replayed sweep are not built. Boundary points are single crossings.
The Sobol sequence includes the corner point 0 (all inputs at their minimum). First-reached timing is described, not
decomposed.
