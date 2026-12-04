# M4a · SEC capex panel, System Dynamics investment loop, threshold regimes

**Status (4 Dec 2026).** Built on M3.1 (`9800c4a`, QuantReviewer PASS), owner-approved in DECISIONS #44, design in #49-#53.
Contract 2.2.0 (additive; 30 datasets in `exports/v2`; SD datasets carry family `m4a_sd` and model_version 4a.1.0, the
M3 family stays 3.2.0). Not committed. QuantReviewer verdict PASS WITH FIXES; fixes F1-F11 applied (DECISIONS #54). M2 and M3 engine files are unchanged (the loop calls `production.produce` and `market.settle` / `demand`).

**Read this first.** The investment loop FAILED its official, pre-declared hold-out pattern check (rule as declared). A later
specification correction (F2) is deployed in the forward runs; its hold-out figures are post-hoc and are not a test. Everything in the forward runs is conditional on
ASSUMED behavioural parameters and ASSUMED demand paths; none of it is a forecast and no probability attaches to any
scenario or regime spell. The check is a "pattern check, not empirical validation of 2026-2036 outcomes".

## 1. OBSERVED data: hyperscaler capex panel

SEC EDGAR XBRL company facts (`https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`), generic User-Agent
"TOKEN-FLOOR research bot", retrieved 2026-12-04. Raw (filtered to periods ending on or after 2018-06-01, with the SHA-256
of each full response): `data/raw/m4a/<TICKER>_capex_facts.json`. Panel: `data/processed/m4a/capex_quarterly.csv`
(company, fiscal and calendar quarter, USD, XBRL tag and standard label, line-item caption, filing form, accession, EDGAR
folder URL, filing date, retrieval date, derivation method and every component). Rebuild: `python scripts/build_m4a_capex.py`
(offline from raw) or `--fetch`.

| Company | Tag | Quarters found 2019Q1-2026Q3 (31) | Missing |
|---|---|---|---|
| Microsoft (FY June) | PaymentsToAcquirePropertyPlantAndEquipment | 31 | none |
| Alphabet | same | 31 | none |
| Amazon | PaymentsToAcquireProductiveAssets | 31 | none |
| Meta | PaymentsToAcquirePropertyPlantAndEquipment | 31 | none |
| Oracle (FY May) | same | 31 | none |

Rules (DECISIONS #50): value = the earliest periodic filing that reports the period (restated comparatives never replace
it; the latest-filed value is stored beside it, 10 Meta quarters were revised, e.g. 2022Q4 USD 9.043bn as first reported vs
8.798bn later); quarter = reported 3-month fact, else YTD differences; a derived quarter's filing date is its latest
component's. Calendar quarter = quarter holding the period midpoint (Oracle about one month before its quarter end).
Checks (tested): calendar-2025 sums equal the 10-K annual figures for Amazon (131.819bn), Alphabet (91.447bn) and Meta
(69.691bn); the three-month facts agree with YTD differences wherever both exist (no mismatch); fiscal year ends match the
10-K periods. Captions were read in the latest 10-K of each filer only. Finance-lease additions are stored separately
(`finance_lease_additions_quarterly.csv`, 89 rows, incomplete for Alphabet, Meta, Oracle) and are not part of capex.
Five-company total capex rose from USD 14.8bn (2019Q1) to 76.3bn (2024Q4) and 230.4bn (2026Q3).

## 2. System Dynamics core (`src/token_floor/sd.py`)

Monthly, deterministic, 2026-01..2036-12, Euler with 8 substeps per month in the forward runs (F10: the mean delay is exact at any
step; 8 substeps keep the Erlang-3 spread close to the analytic one). The official pre-declared check is pinned at 4 substeps so its
path is literally unchanged (N2; SSE 0.342882, MAPE 43.415%). USD-of-capital stocks (scale-free, tested):

```
K            capital in service;  p1,p2,p3  capital under construction (THIRD-ORDER material delay, Erlang-3, mean construction_delay)
p_i' = (p_{i-1} - p_i)/(delay/3),  p_0 = orders;  completions = p3/(delay/3);  K' = completions - retirements
retirements(t) = completions(t - 12 L)          fixed economic life L in {3,4,5,6} years (M2.3 sweep), exact cohorts
orders = max(0, R + (K (z_p/z* - 1) - w (P - tau_c R_hat))/tau_a) * clip(1 + beta (m_p - m*), 0, 3);  cash capex = orders (ASSUMED)
   P = capital under construction at the START of the month; R_hat = first-order smooth of retirements with perception_time
   (initial value = month-0 retirement); tau_c = construction_delay                       [anchored supply line, DECISIONS #54]
capacity = K kappa_t (M2 per-GPU basket rate x efficiency factor);  c(u) = c(1) + A (1/u - 1) (exact, from produce)
price = max(c_plan, clearing) (market.settle), c_plan at planned load z*;  z = demand(c_plan)/capacity;  margin = 1 - c(u_{t-1})/price
z_p, m_p: first-order smooths with perception_time
```

**Supply-line rule (F2).** The rule as declared before the hold-out check ("legacy") used gap = K(z_p/z* - 1) - wP with no
desired supply line, so even at zero demand growth z settles near 1 + w tau_c/L rather than z* (tested: legacy mean z/z* above
1.15). The deployed rule subtracts the supply line that replacement alone requires (tau_c R_hat), the standard
anchoring-and-adjustment form; it is a specification error fixed, not tuning. Test: at zero growth the long-run mean of z is within 6%
of z* (adjustment time 24 months in the test; at the default 12 months replacement waves from fixed-life cohorts keep z swinging about
+/-0.2 around it. The echo comes from fixed-life delta retirement; smoothing the replacement term does not damp it. A distributed (Erlang-k) life is an untested optional future variant). With steady growth the lags leave a bias
z/z* - 1 of about gamma (tau_a + w tau_c), gamma the monthly growth of K. Measured as the mean of z_p / z* over the last 24
months (life 4): **1.06 / 1.39 / 1.71** at demand growth 15 / 30 / 45%/yr (1.0 / 1.3-1.5 / 1.6-1.8 across lives 3-6).

**Pricing (F-answer).** Planned-load pricing is a named ASSUMED regime ("normal-cost pricing"): price = max(unit cost at the
target utilization, clearing). Pricing at the realised load gave a utilization death spiral under elasticity 1.1 (first build).
Sensitivity `variable_cost_pricing` (pause and bust, life 4): price = max(variable cost, clearing), the operator filling capacity
at marginal cost; z stays defined at the normal-cost price. It deepens the glut margin (bust minimum margin -0.86 vs -0.58;
pause -0.04 vs 0.02) and leaves the regime spells nearly unchanged.

**Initial state.** The same pipeline run on observed capex 2019Q1-2025Q4 gives K, the stages and the cohorts; z0 is solved so the
rule reproduces the 2025Q4 monthly capex (1.5 at defaults, 1.002-2.028 across all runs and the ASSUMED ranges; most runs start in shortage, but e.g. `steady|life4|target_utilization=low` starts at 1.002, balanced).

**Parameters, all ASSUMED with ranges (none moved by calibration):** adjustment_time 3-36 (12), construction_delay 6-36
(18), perception_time 1-12 (3), supply_line_weight 0-1 (1), margin_sensitivity 0-5 (1), target_utilization 0.5-0.9
(0.75), target_margin 0-0.3 (0), life 3-6 years (4), capital_rate 0-0.30 (0). Scenario inputs (`config/m4a.json`, ASSUMED):
demand growth 15 / 30 / 45%/yr, `pause` (flat 2028-01..2029-12), `bust` (-30%/yr over the same window), efficiency 30%/yr.
Delay and perception time stay ASSUMED (reviewer decision).

## 3. Official pattern check with a declared cutoff (`src/token_floor/sd_validation.py`; `python scripts/run_m4a.py`)

Declared cutoff: calendar quarter <= 2024Q4 AND last filing needed <= 2025-03-31 (24 quarters); hold-out 2025Q1-2026Q3 (7
quarters). Fitted: annual demand growth g and K_init/O_init of a history run from 2019-01 (deterministic nested grid on squared log
error), legacy supply-line form (the rule as declared). Baselines on the same window: persistence and log-linear trend. Criteria:
C1 SD hold-out MAPE <= 25%; C2 SD MAPE below both baselines; C3 q/q direction agreement >= 80%.
**Self-attested:** the criteria, data and results arrived in one uncommitted change, so "declared before the hold-out was
examined" cannot be verified from git. For M5 the criteria will be committed before the hold-out is scored.

| | Calibration (24 q) | Hold-out (7 q) | C3 direction |
|---|---|---|---|
| SD loop (official, legacy rule) | MAPE 10.3%, RMSE USD 5.4bn | MAPE 43.4%, RMSE USD 79.3bn | 6 of 7 |
| Persistence (2024Q4 = 76.3bn) | | MAPE 38.0%, RMSE 79.5bn | 0 of 7 |
| Log-linear trend (25.0%/yr) | | MAPE 39.0%, RMSE 73.1bn | 6 of 7 |

C3 is uninformative here: the observed series never declines over the hold-out, so any rising path scores 100% and a flat one 0%.
Fitted g = 22.0%/yr, K_init/O_init = 33.1 months. Observed hold-out capex grows 106%/yr (77.8bn to 230.4bn), the SD run 20.8%/yr.
Four observed q/q declines (2021Q1, 2022Q1, 2023Q1, 2023Q2) are not reproduced; both series peak in 2026Q3. **C1 and C2 fail:
official verdict FAIL.** It stays the official verdict whatever is reported below.

**Alternatives (declared after, post-hoc; not tests; g from the official fit, never chosen on the hold-out; they run at 4 substeps like the official path):**

| Specification | Hold-out MAPE | RMSE | C3 |
|---|---|---|---|
| Deployed initialisation (spin-up to 2024Q4, z0 solved at 2024Q4), legacy rule | 35.6% | USD 73.3bn | 5 of 7 |
| Deployed initialisation, anchored rule (the deployed object) | 34.9% | USD 71.5bn | 5 of 7 |
| Post-hoc respecification: anchored rule, (g, K_init/O_init) re-fitted on the calibration window | 41.2% | USD 76.2bn | 6 of 7 |

The re-fit lands on the same g (22.0%/yr) as the official fit, a grid coincidence: K_init/O_init differs (43.9 vs 33.1 months).

The validated object (history run from 2019-01 with a solved first-quarter z0) is not the deployed object (spin-up on observed
capex); the first two rows measure the deployed initialisation and are below the baselines' MAPE, but all alternatives stay above
the 25% bar and none changes the official verdict.

**Identification** (declared rule: re-fit (g, K_init/O_init) at five values across each ASSUMED range; WEAKLY IDENTIFIED only if the
calibration SSE spread exceeds 20% with an interior minimum). From `capex_validation.json`:

| Parameter | Minimum at | SSE spread | Status |
|---|---|---|---|
| adjustment_time | 36 (upper edge) | 81% | NOT IDENTIFIED |
| construction_delay | 6 (lower edge) | 55% | NOT IDENTIFIED |
| perception_time | 6.5 (interior) | 31% | WEAKLY IDENTIFIED |
| supply_line_weight | 0.25 | 11% | NOT IDENTIFIED |
| margin_sensitivity | 0 (lower edge) | 57% | NOT IDENTIFIED |
| target_utilization | 0.5 (lower edge) | 3% | NOT IDENTIFIED |
| target_margin | 0.3 (upper edge) | 7% | NOT IDENTIFIED |

Edge minima say the calibration window prefers a slow adjustment (36 months), a short delay, and no margin response, i.e. a
near-pure-trend loop with little feedback. Across every value of every range the hold-out MAPE of the re-fitted loop stays between
41.2% and 51.4%, never below the 25% bar. All parameters stay ASSUMED; perception time's weak interior minimum is reported only.
Aggregate capex carries no utilization, margin or backlog information.

## 4. Deterministic threshold regimes (`sd.RegimeRule`)

Glut entered at z_p <= 0.55, left above 0.65; shortage entered at z_p >= 1.05, left below 0.95 (ASSUMED); inside a band the
previous regime is kept. Channels: rental multiplier 0.9 / 1.0 / 1.1 and allowance-tightening pressure 0 / 0 / 1 (ASSUMED; no
feedback into the loop). Forward runs use the anchored rule. Spells at defaults, life 4 (months in glut / balanced / shortage;
counts, not probabilities):

| Scenario | Months | Spells (month 0 = 2026-01) |
|---|---|---|
| slow 15%/yr | 0 / 53 / 79 | shortage to month 78, balanced after |
| steady 30%/yr | 0 / 0 / 132 | shortage throughout |
| fast 45%/yr | 0 / 0 / 132 | shortage throughout |
| pause | 0 / 29 / 103 | shortage to 38, balanced 39-67, shortage 68-131 |
| bust | 22 / 53 / 57 | shortage to 31, balanced, glut 43-64, balanced, shortage 78-102, balanced |

Persistent shortage under steady and fast growth is a property of the ASSUMED lag rule (the growth-only bias above, 1.39 and 1.71
times z* against the 1.05 / 0.75 = 1.40 shortage threshold ratio), not an empirical finding; it is the main caution for readers of
`sd_regimes`. After F2 the zero-growth artefact is gone, so slow growth reaches balanced.

## 5. Scale and the 2026 overlay (F3, F4)

2036 annual orders (12 months, life 4, default parameters): slow 0.79tn, steady 2.45tn, fast 8.22tn, pause 1.57tn, bust 0.81tn,
against the observed calendar-2025 five-company capex of 0.41tn. Orders are unconstrained by financing, energy, grid or chip
supply and are not compared with operating cash flow. SD USD is nominal and undeflated (unlike the M3 real 2026 EUR); the
efficiency factor applies to every vintage and hardware price-performance per USD of new capex is omitted (omitted progress, not
double counting).

Observed 2026Q1 / Q2 / Q3 capex (USD 148.4 / 181.5 / 230.4bn, filed after the initial-state quarter and not used in any run)
against the forward runs (steady, life 4): 129.5 / 129.5 / 132.8bn, gaps -13% / -29% / -42%. Slow: 127.8 / 119.5 / 112.7bn
(-14% / -34% / -51%); fast: 131.1 / 138.8 / 152.1bn (-12% / -24% / -34%). Every run is below the observed 2026 acceleration;
`sd_paths.summary.overlay_2026` carries the figures per run.

## 6. Data caveats (F8)

Cash PP&E purchases only: finance-lease additions are excluded (Microsoft's were about 30% of its cash capex in calendar 2025 and
34% in 2024 on this panel's supplementary series); Meta's line is net of proceeds while Amazon's is gross purchases; Oracle's
quarters end Aug/Nov/Feb/May so its calendar quarter is offset by about one month. First-reported values are kept (the cutoff
requires it; the 10 Meta revisions are small, e.g. 2022Q4 9.043bn vs 8.798bn).

## 7. Exports and tests

`sd_paths.json` (36 runs: 5 scenarios x lives 3-6, 7 parameters x low/high, 2 variable-cost-pricing runs), `sd_regimes.json`,
`sd_capex_validation.json` (summary, alternatives, quarter, identification and 155 observed rows), `frontier_points.json`
(Sobol replay data, M3 family), schemas in `contracts/schemas`, `engine_manifest` (`m4a_system_dynamics` PARTIAL: implemented and
tested, validation failed or incomplete; `threshold_regimes` IMPLEMENTED). `tests/test_m4a.py` covers SEC derivation, panel
completeness and 10-K reconciliation, conservation, Erlang-3 response and mean transit, fixed-life cohorts, engine coupling,
scale invariance, hysteresis, zero-growth convergence of the anchored rule, the cutoff (calibration unchanged when hold-out values are
tampered), determinism, identification and alternatives recomputed against the stored file, report prose against stored numbers,
export limitations and family, M3 row hashes unchanged, and frontier point counts equal to `frontier_sweep.n_feasible`.

Regenerate: `python scripts/build_m4a_capex.py && python scripts/run_m4a.py && python scripts/export_m3.py --schema-out contracts/schemas`.
