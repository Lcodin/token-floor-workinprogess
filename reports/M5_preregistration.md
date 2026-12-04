# M5 · Pre-registered pattern-oriented validation (frozen criteria), version M5-prereg v1

Drafted 2026-12-04 on worktree `quant-m3-codex` (base HEAD `dcd4e4d`, M4a closed) and registered at the date of the commit tagged `m5-prereg-v1`, before any ABM code exists. Machine-readable twin:
`config/m5_criteria.json` (carries the sha256 of this file, LF-normalised) and `config/m5_prereg_manifest.json` (sha256 of this file, the
criteria, the test, the panel files and the `like_for_like` source). `tests/test_m5_prereg.py` checks all of it. The design is in
[M5_design.md](M5_design.md). Decisions: DECISIONS.md #55-#64. The M4a lesson (#54 F7) applies: criteria are committed before any
scoring, and the scoring script is written after the model commit is frozen. "No pattern metric was computed before registration" is
**self-attested** (it cannot be proved from the repository).

## 0. Freeze and sequencing

1. **Freeze set.** The files listed in the manifest are frozen at git tag `m5-prereg-v1` (created by the main session at the freeze
   commit). The scoring script (`scripts/score_m5.py`, phase 3) must refuse to run unless
   `git diff --quiet m5-prereg-v1 -- <every file of `scoring_precondition.frozen_files` in config/m5_criteria.json>`
   (the pre-registration, criteria, manifest and test; the panel files; `config/m2.json`, `m2_scenarios.json`, `m2_parameters.json`, `m2_2_events.json`, `m3.json`, `m4a.json`; `src/token_floor/{audit,capex,consumer_history,events,households,market,production,sd,sd_runs,sd_validation,simulator,structural}.py`; `scripts/build_consumer.py`; `data/processed/m1_1/reference_costs.csv`, `m1_2/gpt_oss_tail.csv`, `m4a/capex_quarterly.csv`)
   exits 0, and unless the manifest hashes match, the manifest itself equals its tagged blob, and the `like_for_like` source hash matches. When the tag exists the test compares every manifest file and the manifest with `git show m5-prereg-v1:<file>`. The manifest hash of the criteria is filled by `scripts/freeze_m5_prereg.py` at the freeze. **Tag anchor:** after tagging, the tagged commit SHA and the manifest sha256 are recorded in DECISIONS.md and HANDOFF.md, and `scripts/score_m5.py` checks that `git rev-parse m5-prereg-v1^{commit}` equals the recorded SHA.
2. **Evidence collection after the freeze.** The owner authorised dated public captures for G-M5-2, G-M5-3 and G-M5-5 (no paid
   services) before scoring, but only after the freeze. New rows never edit the frozen v1 files. They enter only through a panel
   snapshot directory `data/processed/m5_snapshot/<date>/` whose sha256 manifest is recorded in the scoring commit (section 10).
3. **Primary verdict.** v1 (tag `m5-prereg-v1`) is always scored and is the primary verdict. A later version, if any, is labelled
   post-hoc and never replaces it.
4. **Development discipline.** Dev tests that touch menus use a synthetic toy environment. Runs on the declared development grid
   log only invariant pass/fail (conservation, determinism, cost identity, haircut, rest-point definition), never a pattern metric.
   The scoring script is a separate commit after the model commit.

## 1. The gate and its scope

Owner-approved gate: reproduce, **without forcing**, P1 (flat ~USD 20 flagship), P2 (low tier ~USD 5-8 and high tiers ~USD 100-200+
emerge), P3 (scarcity rationed by allowances and gating rather than price).

Owner decision 2026-12-04 (scope): the gate has four **gate criteria**, scored under the unforced claim: P1a flatness, P2s-low,
P2s-high (emergence), P3 (impulse twin-run). The **level criteria** P1b, P2l-low, P2l-high and the band [4,30] of the old P2s-high
are **conditional consistency checks (ASSUMED value scale)**: reported with a 1/2 conditional pass, outside the "unforced" claim,
outside the verdict and outside N2 discrimination (section 9). Passing is evidence that the mechanism is *sufficient within the
declared grid* for the shapes; it is not a forecast and not predictive validation.

## 2. Run set

A cell is one point of the **scoring grid**: 3 x 2 x 3 x 2 x 2 x 2 = **144 cells**, each a full deterministic run (burn-in, then
2024-02 .. 2036-12).

| Axis | Values | Label |
|---|---|---|
| m_w, median value ceiling of a human-paced type (USD per 30 days) | 16, 24, 36 | ASSUMED (see the disclosure in section 6) |
| sigma_w, log-sd of value ceilings | 0.5, 0.9 | ASSUMED |
| cost scenario, efficiency gain g per year | scarcity 0.0, balanced 0.15, abundance 0.30 | ASSUMED, `annual_speed_gain` of `config/m3.json` scenarios |
| N, firms | 3, 5 | ASSUMED |
| alpha, agentic share of types | 0.05, 0.20 | ASSUMED |
| rho_0, seed-menu capacity scale (the seed-menu load at the g = 0 seed price, divided by rho_0, is the initial capacity) | 0.7, 1.0 | ASSUMED |

**Development grid** (disjoint): m_w {10, 60}, sigma_w 0.7, g {0.10, 0.25}, N 4, alpha 0.10, rho_0 0.85.

Fixed ASSUMED inputs (no sensitivity in the gate; sensitivities after scoring are post-hoc) are pinned in the register of section 3.

## 3. Pin register (every input and rule that sets a level or a dynamic)

Pinned means: fixed here, with a derivation that does not use observed subscription prices unless stated.

| # | Item | Pinned value | Derivation, label |
|---|---|---|---|
| 1 | Price grid | p_j = 1.05^j USD, integer j = 0..141 (1.05^141 = 972 USD) | geometric, ASSUMED resolution |
| 2 | Allowance grid | a_k = 1.25^k baskets per 30 days, integer k = -14..22 (0.044 .. 135) | anchored at 1 basket (k = 0), ASSUMED |
| 3 | Basket | 10^6 generated tokens | M2/M3 unit |
| 4 | x_human, desired human usage at the median | 1.0 basket per 30 days | `config/m2_2_events.json`: 100 sessions x 0.01 basket per session (same as `config/m3.json` tiers.mainstream sessions), ASSUMED |
| 5 | A, agentic usage ratio | x_agent = 4 x x_human at the class median | M3 premium tier: 40 jobs x baskets_per_job (0.2, read from `config/m2_2_events.json`) = 8 baskets against 200 sessions x 0.01 = 2 baskets, ratio 4; replaces the draft 20; the premium tier was chosen over the mainstream tier (whose ratio is 1), disclosed in section 6a; ASSUMED |
| 6 | gamma, usage elasticity of value | 0.5; x_j = x_class (W_j / m_class)^0.5 | ASSUMED |
| 7 | lambda, satiation | 3; phi(r) = (1 - e^(-3 r))/(1 - e^(-3)) | ASSUMED shape |
| 8 | kappa map | kappa_j = 1.5 x q_j, q_j the within-class quantile midpoint of W_j | ASSUMED; richer types value the frontier more |
| 9 | Types and split | K = 240 types: 240 x alpha agentic (12 or 48, no rounding needed) and the rest human; each type has weight N_0 / 240; within a class quantile midpoints q = (i - 0.5)/n, i = 1..n | deterministic, no random draws |
| 10 | Value ceilings | W_j = m_class x exp(sigma_w z(q_j)), z(q) = `statistics.NormalDist().inv_cdf(q)`; m_human = m_w; m_agent = 5 m_w | ASSUMED; the agentic multiple 5 is disclosed in section 6 |
| 11 | N_0 | 1,000,000 (1000000) consumer weight in total | results are scale-free; a doubling test is a phase-2 invariant |
| 12 | Overhead o | USD 2 per paid subscriber per 30 days | M3 `tiers.mainstream.overhead` is EUR 2; the number is reused as USD, ASSUMED; free subscribers carry no overhead |
| 13 | Cost function (Rental basis, on-demand) | the firm pays the on-demand rate c_t(u*) = V + F_t R_t / u* per delivered standard-equivalent basket, u* = 0.75, so cost = c_t(u*) x min(L, C); C_i,t is an exogenous availability cap, not a rented fleet (no sunk rent: F R C is not charged) | F_t `CostTables.rental_f`, V = `rental_v` = 0.08 USD per basket, R_t the regime rental multiplier; the engine form c(u) = V + R F/u is evaluated at u* (owner-approved option 1 after review); L is in standard-equivalent baskets so no mix factor exists |
| 14 | Frontier cost multiple m_f | 4; a frontier-gated tier delivers frontier usage and counts m_f per basket in L | ASSUMED |
| 15 | Free tier | price 0, allowance a_free = 1.25^-10 = 0.1074 baskets, standard model, its load counts in L, no overhead, not a decision variable | about x_human / 10 snapped to the grid, ASSUMED |
| 16 | Consumer choice | maximum of U = V - p over every tier, the free tier and no subscription (U = 0); **ties split the weight equally** among maximisers | deterministic |
| 17 | Haircut theta (consumers) | consumers use the previous month's realised theta_i,t-1 of each firm (initial 1); realised theta_i,t = min(1, C_i,t / L_i,t), L computed from the chosen load; every firm offers its own free tier, whose load falls on that firm's C | one-month lag |
| 18 | Haircut theta (firms) | a firm evaluating a candidate solves its own theta = min(1, C / L(theta)) by deterministic bisection (L(theta) is the load of the choices made at theta; with f(theta) = theta - min(1, C/L(theta)), lo = 0.001, hi = 1: if L(1) <= C then theta = 1; else if f(lo) >= 0 then theta = 0.001; otherwise run 40 iterations, mid = (lo + hi)/2, if f(mid) >= 0 then hi = mid else lo = mid, and theta = hi); **rivals keep their realised theta_i,t-1 in a candidate evaluation** | pinned |
| 19 | Profit | pi = sum_k n_k (p_k - o) - c_t(u*) min(L, C) - M_c x (number of paid tiers); M_c = 0.1 x o x S_i,0 | S_i,0 = the firm's paid subscribers on the reference seed menu of item 26 (g-independent); 0.1 ASSUMED |
| 20 | Timing of a move | alternating: firm (t mod N) moves in month t; the menu it adopts is posted for month t + 1; a candidate is **evaluated in the month t + 1 environment** (cost, capacity, demand N_{t+1}, regime) against rivals' menus as observed at t - 1 | pinned choice |
| 21 | Deviation set | deviations outside the grid bounds (j 0..141, k -14..22) are excluded; an added tier gets the next integer id, never reused; for each existing paid tier: price j +/-1, +/-2, +/-3 (6), allowance k +/-1, +/-2 (4), gate toggle (1); remove a tier; add a tier from the candidate grid with price j in {0, 6, 12, ..., 138} (24 values) x allowance k in {-14, -10, -6, -2, 2, 6, 10, 14, 18, 22} (10) x gate {standard, frontier} (2) = 480; at most 5 paid tiers and at least 1 | ASSUMED structure; 5 is the largest observed paid ladder (disclosed in section 6) |
| 22 | Adoption | the best deviation (highest profit) is adopted only if its profit > status quo x (1 + 1e-12); ties among equal best deviations: lowest in the order price, allowance, gate, remove, add, then lowest tier id, then lowest j, lowest k, standard gate first | deterministic |
| 23 | Seed menu | each firm one paid tier (id 1), allowance a_0 = 1.0 basket, standard gate, price = nearest grid point (log scale, ties to the lower j) of (c(u* = 0.75) x 1.0 + o) / (1 - 0.2), with c(u) = V + F_t/u from the frozen 2024-02 environment | this is the N1 output at t0 and uses no observed price |
| 24 | N1 margin | 0.2, from `config/m3.json` tiers.mainstream.margin; N1 reprices every month and snaps to the grid in the same way | pinned |
| 25 | Seed prices, closed form per cost scenario (computed with `sd.CostTables`, rental, month index -23 = 2024-02) | g 0.0: c = 3.5077, price 6.8846, j = 40 (7.04 USD); g 0.15: c = 4.5606, price 8.2007, j = 43 (8.15 USD); g 0.30: c = 5.7475, price 9.6843, j = 47 (9.91 USD) | a test asserts no seed lies within +/-25% of 20 USD |
| 26 | Capacity and demand | C_i,0 = L_ref / rho_0, where L_ref is the firm's load on the seed menu (one paid tier, allowance 1.0, standard gate) priced at the **g = 0 seed price** (index 40), in the frozen 2024-02 environment, firms symmetric, so C_i,0 does not depend on g; C_i,t = C_i,0 x (K_t kappa_t)/(K_0 kappa_0), K_0 and kappa_0 at 2024-02; N_t = N_0 x D_t / D_2024-02 | scale-free like the SD |
| 27 | SD environment | the M4a SD model is run once per g with its efficiency set to g (scenario `steady` demand); c_t and kappa_t are both taken from that run; the demand index D_t from the `steady` path | M4a unchanged; FAIL-validated (#51), used as a declared exogenous state |
| 28 | Pre-2026 months | cost c_t and capacity kappa_t both from `CostTables` at negative month indices, so cost and capacity share one efficiency path (BRAIN section 3.7; ASSUMED backcast, not observed history); capital K_t from the observed-capex pipeline spin-up; **only the regime is held at its 2026-01 value**; D_t extended backwards at 30 percent a year. Runs differ across g before 2026 only through the efficiency factor (1+g)^(t/12) in c_t and kappa_t | ASSUMED; a test checks that the g = anything runs coincide at month 0 |
| 29 | Burn-in | before 2024-02 the environment is frozen at its 2024-02 values and the model runs until no firm changes its menu for 2N consecutive months, capped at 240 months; the length is recorded per cell and capped cells are flagged; F_2024-02 is each flagship after burn-in | pinned |
| 30 | N2 | every firm, every month, simultaneously, against rivals' menus at t - 1: iterated single-attribute ascent from the seed menu (same deviation set as the ABM, one best move per iteration) until no improving move or 50 iterations; N2 uses the same evaluation rules as items 16-22 (choice, theta, profit, adoption, the t + 1 environment) and the same burn-in rule; if N2 cannot finish, P1a discrimination is NOT SCORABLE and the verdict is INCOMPLETE: the grid is never coarsened | pinned |
| 31 | Scarcity indicators | the ABM's z_i,t = L_i,t / C_i,t (per firm, at its menu); the SD z is a different quantity (market demand over capacity); the regime channel that feeds firms is only the rental multiplier | disclosed |
| 32 | Persistence, majors, cap | a tier persists when it keeps the same id in the same firm, the firm is major in each of the 6 months, and the ratio or band is met in every one of those months against that month's flagship; the major-firm set is computed per month, and zero paid subscribers means no majors, so the cell fails; cells that hit the burn-in cap are scored and flagged | pinned |
| 33 | Inflation, discount rate | 0, 0 (nominal equals real; myopic one-month profit) | ASSUMED |

Expected runtime (an estimate only; no code exists; to be measured in phase 2 on the development grid): about 10^5 type-by-option
evaluations per firm turn, about 1-2 minutes per ABM cell including burn-in, twice that with the twin, so roughly 5-10 hours for 144
cells on one core; N2 repeats up to 50 ascents per firm per month and may take 10-50 times longer, so it needs stdlib
multiprocessing across cells. A coarser add-tier grid would need a new pre-registered version; it is never chosen after seeing results.

## 4. Metric definitions (nominal USD list prices)

- Paid share of firm i in month t: its paid subscribers over all paid subscribers. A **major firm** has paid share >= 0.10;
  the major-firm set is computed **per month** (zero paid subscribers means no majors and the cell fails). P1a applies to every firm
  that is major in the month tested; P3 scores the firms that are major in the base run in each of the six scoring months.
- A tier counts only if it holds >= 0.02 of its firm's paid subscribers.
- **Flagship lineage.** The flagship of a firm is the lineage of its seed tier (id 1). A tier keeps its id through single-attribute
  moves. If the lineage is removed, P1a fails for the cell from then on and P3 fails for the cell.
- Prices are expressed in grid index j. Bands are integer index bounds computed as ceil and floor of ln(x)/ln(1.05).
- Persistence: a tier must meet the share rule for at least 6 consecutive months within the window, as pinned in register item 32.
- Windows: burn-in (variable, frozen environment); history W = 2024-02 .. 2026-12; 2026 scoring window H = 2026-01 .. 2026-12;
  forward 2027-01 .. 2036-12 (never scored).

## 5. The patterns

Evidence tokens (`file:Lnn`, line numbers informational: rows are keyed by `id`, and the test reads the frozen snapshot).

### P1 · flat flagship sticker price near USD 20

**Observed evidence.** 18 USD list rows, five providers, amounts 19.99 or 20.00, dated 2023-02-01 .. 2026-12-03:
dated before 2026 (11): prices.csv:L2 prices.csv:L3 prices.csv:L5 prices.csv:L7 prices.csv:L10 prices.csv:L12 prices.csv:L19
prices.csv:L20 prices.csv:L23 prices.csv:L30 prices.csv:L43; dated 2026 (7): prices.csv:L14 prices.csv:L16 prices.csv:L25
prices.csv:L28 prices.csv:L36 prices.csv:L42 prices.csv:L44. OpenAI Plus is first witnessed 2023-02-01 (prices.csv L43, US pilot).
**No within-series nominal price change is observed in this panel** (witness points, not a monthly census; third-party sources
report changes outside the panel, see G-M5-1). Context: EUR rows prices.csv:L21 (Google AI Pro ES 21.99), prices.csv:L22 (Google AI
Ultra ES 274.99), prices.csv:L49 (Microsoft 365 Premium ES 22); xAI has no tier near USD 20 (nearest is 30, prices.csv:L33), so
"every major firm" in P1b is a model object that the observed panel does not fully match.

**P1a (gate criterion, shape).** Subset S1 = the list of the 96 cells with g in {0.15, 0.30} (pinned by list, not by a condition). The N1 price fall over W,
computed with R_t (the snapped N1 price falls 22 percent and 39 percent; unit cost c(0.75) falls 32 percent and 52 percent; a test recomputes
this), is reported and is no longer a membership condition. For every firm that is major in month t, in every month t of W: |J_F,t - J_F,2024-02| <= 2 grid steps (about 10 percent)
**and** each firm major in 2024-02 makes at least one non-price menu change (an allowance move, a gate toggle, a tier added or removed) within W, so
that flatness is not a frozen menu. Pass: at least 2/3 of S1 (64 of 96). Report wording: "flat under an ASSUMED unit-cost decline of
32 to 52 percent".

**P1b (conditional consistency check, ASSUMED value scale).** All 144 cells: the flagship price of every major firm in every month of H
has J in [57, 65] (16 to 24 USD, index 57 = 16.1, 65 = 23.8). Conditional pass: at least 1/2 of the grid (72 of 144). Tolerance
20 percent is a modelling tolerance.

### P2 · low tier near USD 5-8 and high tiers near USD 100-200+ emerge

**Observed evidence.** USD list ladder: 8, 19.99/20, 30, 100, 200, 249.99, 500 (metrics.json "Witnessed price ladder"); ratios to 20 of 0.4,
1.5, 5, 10, 12.5, 25. Low tier (2 rows, both USD 8, both 2026): prices.csv:L27 (ChatGPT Go, US, 2026-01-16), prices.csv:L32 (X Plus,
2026-10-12). No priced row between 8 and 19 or below 8 exists; the owner's "5" end has no observation. Context: prices.csv:L33
(X Premium 30). High, dated before 2026 (7): prices.csv:L4 prices.csv:L6 prices.csv:L8 prices.csv:L9 prices.csv:L24 prices.csv:L31
prices.csv:L45; dated 2026 (14): prices.csv:L17 prices.csv:L18 prices.csv:L26 prices.csv:L29 prices.csv:L34 prices.csv:L35
prices.csv:L37 prices.csv:L38 prices.csv:L39 prices.csv:L40 prices.csv:L41 prices.csv:L46 prices.csv:L47 prices.csv:L48. Rows with
`price_basis` "from" (prices.csv L11, L13, L15) are excluded. The panel is not a census: the order of emergence is reported, not scored.

**P2s-low (gate criterion, shape).** In H some major firm has a tier (persistent, 2 percent share) whose index differs from its
flagship lineage index by between -32 and -11 grid steps (price ratio 0.21 to 0.58, a band [0.2, 0.6]). Pass: 2/3 of 144 (96).

**P2s-high (gate criterion, emergence).** In H some major firm has a tier (persistent, 2 percent share) priced at least 2 times its
flagship lineage price, that is at least 15 grid steps above it (1.05^15 = 2.08). Pass: 2/3 of 144 (96). The seed menu has one paid
tier, so any such tier is emergent by construction.

**Conditional checks (ASSUMED value scale, reported at a 1/2 conditional pass, 72 of 144).** P2s-high band: a tier at 29 to 69 steps
above the flagship (ratio 4 to 30). P2l-low: a persistent tier with J in [29, 47] (4 to 10 USD). P2l-high: a persistent tier with J in
[93, 131] (90 to 600 USD).

### P3 · scarcity rationed through allowances and gating, not price

**Observed evidence, by what it establishes.**
- *Gating across tiers at one date (ESTABLISHED, dated):* access.csv:L10 access.csv:L12 (2025-01-02), access.csv:L15 access.csv:L16
  (2025-09-06), access.csv:L57 access.csv:L58 access.csv:L59 (2026-09-09 GPT-Live-1 3, 15, unlimited hours per day), access.csv:L50
  access.csv:L51 access.csv:L52 access.csv:L53 (xAI shared pool 1, 4, 15, 50 times Plus, 2026-10-12), access.csv:L60 (Astra Ultrafast
  on the USD 500 tier only; metrics.json: not on the USD 100 tier after 65 days, censored). The feature that spread downward, deep research
  from Pro 200 to Plus in 23 days (metrics.json), is a **de-gating** (an allowance extended to a cheaper tier), not a tightening.
- *Flat price while allowances change (PARTIAL):* access.csv:L29 (Claude Pro 2023-10-11, at least 100 messages per 8 hours, bound lower)
  against access.csv:L31 (2025-01-16, around 45 per 5 hours, bound approx) is **not like-for-like** (`like_for_like` false);
  observations.csv:L48 (Plus 2026-04-09 "Weekly session allocation rebalanced") gives no direction. Anthropic's USD 200 tier changed
  from Max 20x (prices.csv:L9, access.csv:L19, 20 times Pro) to Ultra 10 times Pro per week (access.csv:L28, 2026-12-01): a rename
  with different units, not like-for-like.
- *Contrary or loosening rows (reported, not like-for-like):* deep research on Pro 200 100 queries per month (access.csv:L72,
  2025-02-02, "original") to 250 (access.csv:L75, 2025-04-24, "including lightweight"); deep research on Plus missing
  (access.csv:L73, 2025-02-25) to 25 per month (access.csv:L74, 2025-04-24); Plus reasoning models o1 50 per week provisional
  (access.csv:L2, access.csv:L4) to o3 100 per week exact (access.csv:L6, 2025-09-01). All three are increases across different
  definitions or models.
- *Supporting scarcity language:* access.csv:L17 (Claude Pro 2023-09-07), access.csv:L33 (Copilot Pro 2024-01-15) and access.csv:L65
  (Plus 2026-12-03, `dynamic`) all state "priority at peak".
- *Tightening over time (NOT ESTABLISHED):* of the like-for-like pairs in metrics.json there are exactly 2, both unchanged: Claude Pro 45
  messages per 5 hours (access.csv:L31, access.csv:L32) and Gemini Thinking prompts 300 per day (access.csv:L38, access.csv:L40). There are
  zero like-for-like declines (gap G-M5-2).

**P3 (gate criterion): impulse twin-run (owner decision 2026-12-04, binding rule after review).** In every one of the 144 cells a
**twin** run is identical to the base run except that from month tau* = 2025-01 onward, for every firm i,
C^twin_i,t = (1 - s) x min(C_i,2024-12, L^base_i,2024-12) x (C_i,t / C_i,2024-12), with s = 0.35 (the cut is taken on the smaller of the base run's own December 2024 capacity and load, so the twin never exceeds
0.65 times the base capacity and binds at entry; later binding is reported: the share of cells and months in which the twin
binds, z >= 1, is reported, not scored). Score twin minus base over the six months
2025-07 .. 2025-12, on the flagship lineage of every firm that is major in the base run in each of the six months (no such firm:
the cell fails):
- (i) price: in at least 4 of the 6 months the twin lineage price index is at most 1 grid step above the base (delta j <= 1);
- (ii) rationing: in at least 4 of the 6 months at least one firm-chosen change holds: the twin lineage allowance index is at least 1
  step below the base (delta k <= -1), or the lineage gate is removed (frontier in the base, standard in the twin), or the twin has
  the twin **offers** fewer paid tiers than the base (an added expensive tier does not count).
A cell passes if every such firm satisfies (i) and (ii); a missing lineage in a month fails that month. S3 = all 144 cells. Pass: 2/3
(96 of 144). The nulls are scored on the same twins with no automatic pass.

## 6. What counts as forcing, and the disclosures

**Forcing** is any of:
1. an input, bound, default, grid value or rule literal **in price units** (USD per month, price indices) equal to an observed ladder
   price (8, 19.99, 20, 30, 100, 200, 249.99, 500) or to a criterion target, or a **multiplier applied to prices or to willingness to
   pay** taken from an observed price ratio, other than the declared scenario axes and the disclosed anchors below;
2. a price floor, cap, freeze, focal price, round-number grid, rule referencing the flagship, a number of tiers or an observed price,
   or an initial menu priced from evidence (the seed is cost-plus, section 3 item 23);
3. a menu cost, price-adjustment cost or review period used to stop price change (zero in the gate);
4. any rule that tightens allowances or gates models directly in response to scarcity, or forbids price rises;
5. selecting, dropping or re-weighting cells, or choosing any ASSUMED value, after seeing a pattern metric;
6. calibration of any parameter from the evidence of section 5;
7. a null model given a weaker environment than the ABM.
Non-price literals are not forcing and are listed with their justification: usage ratio A = 4 (M3 premium tier basket ratio, item 5),
seed allowance 1.0 basket (the median human desired usage, item 4), tier cap 5 (largest observed paid ladder: structural, disclosed
below), kappa maximum 1.5, gamma 0.5, lambda 3, m_f 4, s = 0.35 (the twin never exceeds 0.65 times the base capacity; it binds at entry, and later binding is reported).
A static test (WP3) scans the config and source for 1-4.

**Disclosures (not hidden).** (a) The value-scale axis m_w and the agentic multiple 5 are anchored on the M3 `wtp_ceiling` values 25
(mainstream) and 125 (premium) in `config/m3.json`, which were set beside the observed 20 and 100 (125/25 = 100/20 = 5): the price
scale of the model is therefore not independent of the ladder, which is why the level criteria are conditional checks and the gate
criteria are shapes. (b) 2026-derived inputs: the tier cap 5 (OpenAI's 2026 ladder Go, Plus, Pro 100, 200, 500), the low-tier band
[4, 10] (from the two 2026 USD 8 rows) and the upper bound 600 (from the 2026 USD 500 row). (c) The 2026 scoring window is **in
sample** for the pattern definition: only H-B (section 8) is out of sample. (d) The author has read the whole panel. (e) m_w, sigma_w and the
other consumer values are unidentified (G-M5-4). (f) The usage ratio 4 uses the M3 premium tier; the mainstream tier would give 1. (g) **Structural FAIL routes for P1a:** (1) Bertrand-Edgeworth price cycles among homogeneous firms, the main route; (2) the regime channel: R_t (0.9 / 1.0 / 1.1) enters marginal cost c_t(u*), so one regime switch moves cost by about 10 percent, which can move a price by 1 to 2 grid steps. Either failure would be informative about the mechanism and is not a defect of the criterion.

## 7. Scoring windows

The 2026 scoring window H (months 2026-01 .. 2026-12 and the 2026 rows listed in section 5) is used only for scoring: no grid value,
tolerance or fixed input was chosen from it, except the inputs listed in section 6(b), and nothing is fitted. Its pattern definition is in-sample (section 6c), so it is not a
hold-out. The design-visible window is 2024-02 .. 2025-12 (P1a, P3 twin).

## 8. H-B: prospective check (reported, not in the gate)

Owner decision 2026-12-04: H-B is **not part of the gate**. It is a separate, reported check on observations dated after the
date of the commit tagged `m5-prereg-v1` (sources under G-M5-5, snapshot rule of section 10), earliest verdict **2027-06-30**, and it is the only out-of-sample element.
Falsifiers (each is reported as observed or not observed; none changes the v1 verdict):
- F-B1 a list-price change of the flagship of any major provider (the USD 19.99 or 20 tier of OpenAI, Anthropic, Google, Microsoft,
  Perplexity), nominal and USD;
- F-B2 a new tier outside the bands (a USD tier priced below 4, between 10 and 15, or above 600);
- F-B3 a like-for-like allowance decline (frozen `like_for_like`) while the same plan's list price is unchanged, or a price rise
  during a documented scarcity (a "priority at peak" or `dynamic` statement dated within the previous 3 months).

## 9. Null models and discrimination

Same environment, same 144 cells, same twin, same menu space.
- **N1 cost-plus:** one paid tier, price = grid point nearest (c_t x a + o)/(1 - 0.2), fixed allowance 1.0, no gate change, no new tier.
- **N2 static myopic best response:** item 30 of the register.
Owner decision 2026-12-04: the ABM must beat **N1** by a fraction margin of 0.25 on **every gate criterion** (P1a, P2s-low, P2s-high,
P3). The ABM must beat **N2** by 0.25 only on **P1a** (the dynamics criterion); its N2 comparisons on the other criteria and on the
conditional checks are reported. A null that passes within 0.25 of the ABM on a discriminating criterion makes the verdict FAIL.
Null cells are scored with no automatic pass; for P1a the denominator is S1, for P3 all 144 cells.
**The N1 comparisons are satisfied by construction and carry no information**: N1 has one tier and no gate, so it cannot pass P2s-low, P2s-high or P3, and S1 is defined by N1's own price fall. The substantive comparison is the ABM against **N2 on P2s-low, P2s-high and P3**; it is reported prominently with the fractions, but it is not gated (owner decision), so the verdict is unchanged by it.

## 10. Verdicts, failure handling and the evidence snapshot

- **FAIL:** any scorable gate criterion misses its fraction, or fails a required discrimination.
- **INCOMPLETE:** only when everything scorable passes and a gate criterion or required discrimination is not scorable (for example S1 empty, or N2 cannot finish: the grid is never coarsened).
- **PASS:** all gate criteria pass and discriminate and the tightening evidence is ESTABLISHED.
- **PASS-SIM-ONLY:** all gate criteria pass and discriminate but the tightening evidence is not ESTABLISHED. It may be published only
  with the wording "allowance tightening not observed (G-M5-2)".
**ESTABLISHED** means: at least 2 like-for-like declines (frozen `like_for_like`, the frozen function text), more declines than
increases among all like-for-like pairs, each decline paired with OBSERVED equal list prices of the same plan at both dates, using
only rows in a sha256-recorded panel snapshot. The snapshot is `data/processed/m2_1` at the tag plus any directory
`data/processed/m5_snapshot/<date>/` of dated public captures; its sha256 manifest is recorded in the scoring commit. New rows never alter
the frozen v1 files. **Capture protocol (pre-registered, G-M5-5):** the first UTC day of every month from the first month after the freeze until the scoring commit, for these URLs: https://chatgpt.com/pricing, https://help.openai.com/en/articles/6950777-what-is-chatgpt-plus, https://help.openai.com/en/articles/9793128-about-chatgpt-pro-tiers, https://help.openai.com/en/articles/6825453-chatgpt-release-notes, https://claude.com/pricing, https://support.anthropic.com/en/articles/8324991-about-claude-pro-usage, https://gemini.google/subscriptions, https://gemini.google/es/subscriptions, https://support.google.com/gemini/answer/16275805, https://one.google.com/about/plans, https://www.perplexity.ai/hub, https://grok.com/news/x-subscription, https://www.microsoft.com/es-es/microsoft-365/p/microsoft-365-premium/cfq7ttc11z3q. Every scheduled capture is committed, including no-change months and failed fetches (recorded as failed). All snapshot directories present at the scoring commit are included in the snapshot. Rows are built with the frozen `scripts/build_consumer.py`. A failed model is reported as FAIL; criteria are never changed, loosened, re-scoped or re-weighted; a revised
model needs a new pre-registration and hash and its verdict is post-hoc. Post-hoc sensitivities (Owned basis, rules C and D, m_f 2
and 10, biased beliefs, other demand paths, f_tier 0 and 0.3) are labelled and outside the gate.

## 11. Evidence the patterns need that the repo lacks (DATA_GAPS G-M5-1..5)

G-M5-1 complete tier menus and entry dates (including a third-party lead, not in the panel: X Premium+ 16 USD, 22 USD in December
2024, 40 USD on 2025-02-18; third-party only, not added to the panel);
G-M5-2 dated like-for-like allowance observations; G-M5-3 low tiers at USD 5-7 and non-USD ladders; G-M5-4 consumer-side data;
G-M5-5 a prospective capture protocol. Collection is authorised after the freeze (section 0). None of the gaps lowers a criterion.

## 12. Owner decisions recorded (2026-12-04)

O1 H-B outside the gate, falsifiers in section 8. O2 and O3 scope: level criteria are conditional consistency checks, P2s-high is
emergence, N2 discrimination on P1a only. O4 P3 impulse twin-run with s = 0.35 and tau* = 2025-01 (the endogenous-onset design is
rejected and recorded only in the design rationale). Pass fractions 2/3 shape and 1/2 level. Gate basis Rental. PASS-SIM-ONLY
publication wording fixed in section 10. The M4a SD is accepted as an exogenous declared state. Evidence collection authorised after the freeze.

## 13. Change control

Any change to this file after the commit that freezes it is a new version (M5-prereg v2) with a new hash and a reason in
DECISIONS.md, and its verdict is post-hoc (section 0). Version: M5-prereg v1.
