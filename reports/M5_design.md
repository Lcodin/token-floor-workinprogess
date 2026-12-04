# M5 · Oligopoly pricing agent-based model: design (phase 1)

Status: DESIGN ONLY, 2026-12-04. Where this document differs from the pin register (section 3) of the frozen pre-registration, the pre-registration governs. worktree `quant-m3-codex` at `dcd4e4d` (M4a closed). No simulation code that scores
anything exists. Authorisation: owner roadmap DECISIONS #44 (ABM is the destination; publish only if the patterns are
reproduced unforced). Phases 2 (build) and 3 (scoring) each need explicit authorisation. The pass/fail gate is frozen in
[M5_preregistration.md](M5_preregistration.md) and `config/m5_criteria.json` (DECISIONS #55-#60).

## 1. Purpose and what it can say

The owner's question is whether consumer AI subscription prices rise or fall to 2036 and when AI becomes an affordable
mass-market utility. M1-M4a gave cost and capacity scenarios. They cannot say how firms *set* prices, tiers and allowances
(BRAIN §3.1: cost is not price). M5 adds that behavioural layer as a **mechanism test**: does a small, transparent set of
firm and consumer rules, with no pattern hard-coded, reproduce the three observed regularities (P1 flat ~USD 20 flagship; P2
low tier ~USD 5-8 and high tier ~USD 100-200+ emerge; P3 scarcity is rationed by allowances and model gating, not price)?

Can say: conditional on named ASSUMED scenario inputs, whether the mechanism is *sufficient* to produce the patterns; in
which declared region it does or does not; the direction of the price-versus-rationing response under the M3 cost scenarios and
M4a capacity states.
Cannot say: a price forecast; a probability of any event; willingness to pay, usage or margins (unidentified, DATA_GAPS); that the
mechanism is *the* cause (equifinality: patterns are necessary, not sufficient); anything about 2027-2036 that the 2024-2026
patterns do not constrain (the forward run is reported as scenario output, labelled "no observed evidence"). Passing the
gate does not make the model a forecaster (BRAIN §2: passing tests is not empirical validation).

## 2. Scope and timeline

Monthly steps. Calendar:

| Segment | Months | Use |
|---|---|---|
| Burn-in | variable, before 2024-02 | Environment frozen at its 2024-02 values until no firm changes its menu for 2N consecutive months (cap 240); not scored |
| Design-visible history | 2024-02 .. 2025-12 (23) | Scored for shape; its observations were visible when the design was written (disclosed, see pre-registration §6) |
| 2026 scoring window | 2026-01 .. 2026-12 (12) | Scored; no grid choice used these rows; the pattern definition is in-sample, so it is not a hold-out (only H-B, after the freeze, is out of sample) |
| Forward | 2027-01 .. 2036-12 (120) | Reported only (scenario output), never scored |

Why t0 = 2024-02: it is the first date on which four distinct providers each have a witnessed priced flagship tier in the
panel (Claude Pro 2023-09-07, ChatGPT Plus 2024-01-10, Copilot Pro 2024-01-15, Google One AI Premium 2024-02-08; prices.csv
lines 7, 2, 19, 20). The panel is **not** a census: first-witnessed dates are not entry dates, so entry and exit are out of
scope (N firms present from t0). Currency: USD only for the gate; EUR rows (prices.csv lines 21, 22, 49) are context, never
converted (BRAIN §3.9). Inflation is 0 in v1 (ASSUMED): nominal equals real, and costs are held in constant 2026 USD. Pre-2026 unit cost and kappa both come from the engine's efficiency formula at negative month indices (ASSUMED backcast); only the regime is held at its 2026-01 value.

## 3. Agents and state

### 3.1 Providers (i = 1..N, N in {3, 5}, symmetric at t0)
State: menu M_i,t (a list of up to 5 paid tiers, each (price p, allowance a, gate g)), exogenous capacity C_i,t, cost
c_t, and a one-month-lagged view of rival menus. A free tier (price 0, allowance a_free, standard model, ASSUMED, not a
decision variable) always exists and is the consumers' outside option.

Decision variables (the owner's list):
1. Posted price p_k per tier, on a geometric grid p_j = 1.05^j USD (about 1 to 1,000 USD). The grid is deliberately free of
   round numbers so that no price is focal by construction.
2. Allowance a_k per tier, baskets per 30 days (basket = 10^6 generated tokens, the M2/M3 unit), on a geometric grid with
   ratio 1.25. It is a cap on delivered usage within the tier and the engine's only quantity unit; message or prompt
   counts observed in access.csv are not converted to baskets (api_equivalent_value status "not computed", metrics.json).
3. Model gating g_k in {standard, frontier}: whether the tier includes the frontier model class, whose cost per basket is
   m_f times the standard class (m_f = 4 ASSUMED; post-hoc sensitivity 2 and 10). Premium models are gated by
   tier in the observed panel (e.g. Pro 200 documented unlimited o1 and GPT-5 versus limited Plus; access.csv).
4. Tier menu: add a tier, remove a tier, up to 5 paid tiers (Mussa-Rosen versioning: the menu is the screening device).
   The cap 5 equals the largest observed paid ladder (OpenAI 2026: Go 8, Plus 20, Pro 100, 200, 500). It is
   structural, not a pattern target.

### 3.2 Consumers (deterministic quantile population, no random draws)
K = 240 types fixed at quantile midpoints of two lognormal laws; so the model is fully deterministic and needs no seed.
Type j has:
- class h in {human-paced, agentic} (BRAIN §3.5), the agentic share alpha of types (grid 0.05, 0.20);
- value ceiling W_j: lognormal, median m_w (USD per 30 days, the value of fully satisfying the type's desired usage with
  the standard model), log-sd sigma_w (grid 0.5, 0.9); agentic types have median 5 m_w (ASSUMED);
- desired usage x_j = x_h (W_j / m_w)^gamma baskets per 30 days; x_human = 1 basket (100 sessions x 0.01) and x_agent = 4 x_human (M3 premium basket ratio 8 : 2), both ASSUMED, gamma = 0.5 ASSUMED;
- taste for the frontier model kappa_j in [0, 1.5], rank-linked to W_j (richer types value the frontier more), ASSUMED.

Utility of tier k to type j (delivered usage u = min(x_j, a_k) times the queueing haircut theta of section 4):

    V_jk = W_j * phi(min(u, x_j)/x_j) * (1 + kappa_j * 1[g_k = frontier]),   phi(r) = (1 - exp(-lambda r)) / (1 - exp(-lambda))
    U_jk = V_jk - p_k,   lambda = 3 (ASSUMED shape: satiation)

A type picks the tier of maximum U_jk (including the free tier and no subscription at U = 0); ties split the weight equally.
The market size N_t = N_0 x D_t, D_t the M4a demand index (section 6). Switching costs and churn are absent in v1.

## 4. Capacity and rationing (where scarcity enters)

Firm i's demanded load L_i,t = sum over its subscribers of delivered baskets (standard-equivalent: frontier baskets count
m_f). Capacity C_i,t is in the same unit. If L > C, an unplanned queueing haircut theta = C/L (< 1) applies to every
delivered basket of that firm, lowering V and hence demand next month: scarcity then costs the firm subscribers unless it
changes price, allowance or gating. This is the single channel by which "scarcity" reaches pricing, so price versus
allowance versus gating are chosen by the profit comparison, not by a rule (P3 is not hard-coded).

Pressure z_i,t = L_i,t / C_i,t (the M4a z; shortage in M4a means z_p >= 1.05).

## 5. Behavioural rule: alternatives and the primary choice

| Rule | Description | For | Against |
|---|---|---|---|
| A. Full simultaneous best response | every firm re-optimises its whole menu every month against current rival menus | classic Nash logic | menu space is huge; simultaneous moves cause Edgeworth price cycles, which are an artefact of timing and would fail P1 for the wrong reason; assumes rivals' menus are known instantly |
| B. Alternating-move local best response with lagged beliefs (PRIMARY) | one firm moves per month (firm i moves when t mod N = i); it evaluates every single-attribute deviation of its menu (one tier: price +/- 1..3 grid steps, allowance +/- 1..2 steps, gate toggle; add a tier on a coarse (price, allowance, gate) candidate grid; remove a tier) assuming rivals keep the menus seen last month; it adopts the deviation of highest profit if it strictly exceeds the status quo, ties to the lowest index | Maskin-Tirole alternating moves is a standard, deterministic timing that prevents artificial cycles; local search with grid-step deviations is bounded rationality; information is explicit and lagged | adoption is myopic; no collusion or punishment; firms know the consumer population (see section 7) |
| C. Fictitious play | each firm best-responds to the empirical frequency of rivals' past menus | learns rivals' tendencies | needs a mixed-belief over a huge menu space; adds beliefs that have no data to set |
| D. Reinforcement learning (Q-learning, Roth-Erev) | trial-and-error with exploration | few behavioural assumptions | needs random exploration (seeds), many tunable learning rates, and low interpretability; the exploration schedule is a de facto forcing lever; not deterministic |
| E. Cost-plus | price = unit cost / (1 - margin) | transparent | is the strawman null N1, not an agent rule |

**Primary: B.** Reasons: deterministic, bounded-rational, information is explicit, price changes cost nothing but occur
only through profitable local moves (no menu-cost parameter, so stickiness is not an input: the gate sets the menu-cost
parameter to 0), and its stage-game rest points have a precise meaning (no profitable single-attribute deviation on the
grid). C and D are listed as later sensitivities only; they are not in the gate. A (without alternation, lag or local
search) is the null N2 of the pre-registration, so the dynamic structure must earn its place.

Profit of firm i in a month: pi = sum_k n_k (p_k - o) - c_t * L_i,t - F, with n_k subscribers of tier k, o the per-subscriber
non-inference overhead (ASSUMED USD 2, echoing M3 `tiers.mainstream.overhead`, EUR 2 there), c_t the USD cost per standard
basket from the M2/M3 engine (section 6; on-demand cost c_t(u*) x min(L, C) with u* = 0.75, pin 13), and F a menu-complexity cost per paid tier offered per month: F = f_tier * o * S_i,0 with S_i,0 the firm's subscribers at t0
(scale-free; f_tier = 0.1 ASSUMED; sensitivity 0 and 0.3). It stops the menu growing without bound; it is not a price or allowance anchor.
Firms evaluate expected one-month profit (myopic, discount rate 0); a longer horizon is a labelled extension.

## 6. Coupling to M3 (costs) and M4a (capacity and regimes), without modifying them

All coupling is one-way and read-only; no file of M2, M3 or M4a is edited and no M3 or M4a number changes (M3 rows are
sha256-pinned in tests/fixtures/m3_rows_sha256.json).

| Input to the ABM | Source | Label |
|---|---|---|
| USD cost per standard basket c_t(u) at utilisation u | `sd.CostTables(...)`.rental_cost / owned_cost (calls `production.produce`); M3 scenario efficiency g in {0 (scarcity), 0.15 (balanced), 0.30 (abundance)} per `config/m3.json` | ASSUMED scenario inputs; engine formulas OBSERVED-parameterised in M1/M2 |
| Basis | Rental (M2 default, no capital-rate input) in the gate; Owned as sensitivity; BRAIN §3.10 requires both side by side in reports | ASSUMED choice |
| Capacity index and regime | `sd.SDModel` run once per g with its efficiency set to g (config/m4a.json scenario `steady`): c_t and kappa_t from that run (and at negative months from the same CostTables), K_t and the regime from `RegimeRule.step` | ASSUMED scenario; SD is FAIL-validated (#51), used only as exogenous state |
| Pre-2026 months | K_t from the observed-capex pipeline spin-up (SEC XBRL, #50), demand index D_t extended backwards at the scenario growth rate | ESTIMATED from OBSERVED capex; demand backcast ASSUMED |
| Pre-2026 unit cost | c_2026-01 multiplied by (1+g)^((2026-01 - t)/12) on the efficiency-driven part | ASSUMED counterfactual, NOT observed history (no backfilling from current pages) |
| Firm capacity | C_i,t = C_i,0 (K_t kappa_t) / (K_0 kappa_0); C_i,0 = (seed-menu load at the g = 0 seed price) / rho_0, rho_0 in {0.7, 1.0} the seed-menu capacity scale, so it does not depend on g; equal firm shares | ASSUMED, scale-free like the SD |
| Regime channels | `RegimeRule.effects`: rental multiplier 0.9/1.0/1.1 on c_t; the allowance-tightening indicator is NOT fed to firms: the ABM produces tightening endogenously (#52 said its effect was unidentified) | ASSUMED, as in #52 |

Feedback from the ABM to SD (aggregate utilisation as the regime input x) is an optional later two-way coupling and is not part
of the gate.

## 7. Information and timing

Month t: (1) the environment advances (cost, capacity, demand index, regime); (2) consumers choose among current menus; (3)
the firm whose turn it is observes last month's rival menus and its own subscribers and load, evaluates deviations (consumer
choice for each candidate is computed by the model itself: the firm knows the consumer population structure; ASSUMED
information, the strongest simplification; sensitivity: firm beliefs of the WTP median biased by -25% and +25%), and adopts
at most one change; (4) profit, load, theta and z are recorded. Posted prices are public and observed with a one-month lag; allowances and
gating are observed with the same lag (full transparency is an overstatement of reality, flagged).

## 8. Equilibrium notion

None is claimed. The environment is non-stationary (cost, capacity and demand move every month) so no long-run equilibrium
exists. Within a month the relevant concept is a **grid-local Nash rest point**: no firm has a strictly profitable one-attribute
deviation on the grid given the others' menus. Diagnostics reported (not criteria): months with no change by any firm, share
of months at a rest point, detected 2-cycles, and the number of menu changes per firm-year. Convergence is not assumed.

## 9. Parameters by label

OBSERVED (data, dated): the price ladder and dated allowance statements used only as *targets* (data/processed/m2_1, see the
pre-registration); hyperscaler capex (SEC XBRL, #50) in the SD capacity state; EIA electricity inside the M3 engine; GPU
rental list price 7.912 USD/GPU-h (M2).
ESTIMATED: SD capacity state from observed capex; none fitted to consumer prices.
ASSUMED (named scenario inputs, never distributions): everything on the consumer side (m_w, sigma_w, alpha, A, x_h, gamma,
kappa, lambda, N_0), firm side (N, overhead, F, m_f, rho_0, equal shares, lag, myopia), scenario side (g, demand path,
backcast, basis). The declared grid (`config/m5_criteria.json` `run_set`) has 144 cells; the other values are fixed and
listed there with sensitivity values. Nothing is tuned to the patterns (the gate forbids it; pre-registration §5).

## 10. Explicit simplifications

0 pricing is evaluated in the next month's environment and a move takes effect for month t + 1 (pin 20); 1 firm set and symmetry at t0, no entry or exit; 2 deterministic quantile consumers, no churn, switching cost, learning or
bundles (storage, Office, X Premium social features); 3 one currency, USD, no tax, no FX; 4 no inflation; 5 myopic profit, no
collusion, no price-war punishment, no cross-firm model quality differences; 6 free tier exogenous; 7 full knowledge of the
consumer population; 8 monthly billing only, no annual discounts or introductory offers (excluded in the panel too); 9
capacity is a single scalar per firm, fully fungible between consumer subscriptions and anything else (API, training are not
modelled; `f_c`, the share of capacity serving consumer subscriptions, is absorbed in rho_0); 10 chips, data centres and
governments are later layers (#44), not here; 11 the SD environment is an exogenous scenario, not a forecast.

## 11. Phases and work packages (ready to send after authorisation)

**WP1 · model core (phase 2).** Goal: `src/token_floor/abm.py`, `abm_runs.py`, `config/m5.json`. Inputs: this design, `sd`,
`production`, `config/m3.json`. Acceptance: unit tests for conservation (subscribers sum to population), unit cost equal to
`produce`, determinism (two runs byte-equal), haircut = C/L, grid-local Nash definition, missing values stay null. Out of scope:
scoring, any pattern metric. Tests use the **development grid** of the pre-registration, which is disjoint from the scoring grid.

**WP2 · nulls (phase 2).** `abm_null.py`: N1 cost-plus, N2 static myopic best response, with the same environment and the
same menu space. Acceptance: tests of each rule's defining identity.

**WP3 · static no-forcing audit (phase 2).** `tests/test_m5_noforcing.py`: scans `config/m5.json` and the source for the forbidden
list in the pre-registration §5 (literals in the observed ladder bands, price floors or caps, menu costs, anchors).

**WP4 · scoring (phase 3, separate commit after the model commit is frozen).** `scripts/score_m5.py`: refuses to run unless the
`model_commit` and the sha256 of the criteria match; computes only the declared metrics; writes `reports/M5_scoring.md` and
exports. Run once. Out of scope: any change to criteria.

**WP5 · evidence collection (parallel, data, OBSERVED).** DATA_GAPS G-M5-1..5: dated like-for-like allowance captures and
price-change events.

## 12. Rationale for rejected alternatives and recorded owner decisions

P3 design. An endogenous-onset design (a firm's own pressure crossing the M4a hysteresis thresholds, then comparing 11 months later)
was considered and **rejected**: it has no counterfactual, so an allowance cut after onset may reflect cost or competition rather
than scarcity, and its scorable set depends on the cell. The deployed design is the impulse twin-run of the pre-registration (every
cell, a capacity cut s = 0.35 from 2025-01 taken on the base run's own load, twin minus base over 2025-07..2025-12).
Scope. Level criteria are conditional consistency checks because the price scale is not independent of the ladder (pre-registration
section 6a). Owner decisions of 2026-12-04 are in DECISIONS #60-#64.
Scarcity has two indicators: the ABM's firm-level z (load over capacity at its menu) and the SD's market z; do not mix them.
