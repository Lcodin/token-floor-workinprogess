# M3 · Constrained Monte Carlo, scenario ensemble and validation (model v2)

**Status (4 Dec 2026).**
- v1 built and reviewed (QuantReviewer pass 1, PASS WITH FIXES, applied; DECISIONS #20–#28).
- v2 (this report): QuantReviewer second-review fixes QR1–QR11 and the owner-approved Economist extension, both
  authorized 2026-12-04 (DECISIONS #29–#38). Awaiting QuantReviewer re-review; stops before M4, per AGENTS.md.
- v2.1 (same report): QuantReviewer re-review PASS WITH FIXES, F1–F14 applied 2026-12-04 (DECISIONS #39–#43):
  right-sized fleet, market resale at the spare quantity, explicit contestable entrant, avoidable-cost cap.
- v2.2 = M3.1 (DECISIONS #45-#47, [M3_1_validation.md](M3_1_validation.md)): the exact whole-node spare replaced the conservative
  one-node bound, so the discounted-resale rows below are the **M3.1 values** (model 3.2.0). Before/after deltas are in
  M3_1_validation.md. Everything with resale d = 0 or at-market resale is unchanged.
- Baseline commit `776d3f2`; branch `quant-m3-codex`. Model 3.2.0 (3.1.0 at the v2 review); data contract 2.1.0 (2.0.0 at the v2 review) (`exports/v2`).

## Conventions (read first)

- **Money is real 2026 EUR, net of VAT**, deflated by an ASSUMED euro-area HICP path (2%/yr, the ECB target;
  3%/yr stress). January 2026 = 1. The €5/€10/€20/€100 thresholds are **real 2026 EUR**. Nominal posted prices are
  reported separately (`commercial_fee_nominal_eur`, measure `commercial_feasible_nominal`).
- EUR/USD 0.9 is a real exchange rate at 2026 prices (relative PPP, ASSUMED). Capital rates are real (Fisher).
- EUR anchors are net of VAT. To compare with gross stickers use the statutory rate: Google AI Pro ES €21.99 gross
  (2025-10-07, panel) = €18.17 net at Spain's 21% VAT.
- Annual figures are December snapshots; threshold dates are monthly and non-monotone (first reached, last
  infeasible month, spells).
- Every reading below is conditional on: **€2 overhead per subscriber-month (mainstream; €5 premium), a right-sized
  fleet whose spare capacity is resold at cost, and a mid-size open model (gpt-oss-120b fp4 on 8×H100, InferenceX run 95297)**, unless a row
  says otherwise. Proprietary frontier models are not modelled.

## What M3 computes

Four objects stay separate:
1. technical unit cost (EUR per matched basket = 1M generated tokens with the profile's input burden);
2. the sustainable fee `S = (baskets × cost + overhead + resale shortfall)/(1 − margin)`, a feasibility condition;
3. the posted price under a named ASSUMED pricing regime;
4. capacity and delivered usage (rationing is reported as served sessions and jobs, never as a price cut).

**Scenarios** (ASSUMED, unweighted):

| Scenario | Efficiency | Pass-through | Real capital rate | Events and extras |
|---|---|---|---|---|
| Infrastructure Abundance | 30%/yr | 1.0 | 4% | Accelerated deployment (+4 nodes) |
| Balanced Growth | 15%/yr | 0.5 | 6% | None |
| Infrastructure Scarcity | 0%/yr | 0 | 11% | Export and construction restrictions; €2 surcharge when capacity is short |

Electricity anchor: 0.082 USD/kWh (EIA Oregon industrial, 2025 nominal, OBSERVED), used as the 2026 real anchor
(ASSUMED use); 0.12 is the ASSUMED high case.
**Tiers:** mainstream 2 baskets/30 days, €20 anchor; premium usage basket (10 baskets), €100 anchor.
**Shocks** (any can be added): price war, export restrictions, GPU tariff, electricity, construction restrictions,
accelerated deployment, efficiency breakthrough, compute demand, financing (+30 days delay and +3 pp real capital
rate on the whole owned fleet: an upper bound).

### v2 consumer mechanisms (all ASSUMED, registered in `config/m3_evidence.json`)

| Mechanism | Options | Default |
|---|---|---|
| `anchor_indexation` | `nominal_sticky` (nominal sticker fixed; real anchor 20/1.02^(t/12), €16.11 in Dec 2036), `real_constant`, `step_reset` (sticker restores the real anchor once erosion exceeds 15%; first reset 2034-04 at 2%) | `nominal_sticky` |
| `hicp` | 0.02, stress 0.03 | 0.02 |
| `pricing_regime` | `sticky` (v1 additive two-sided pass-through on the indexed anchor), `contestable_low_tier` (explicit entrant: posted = (baskets × cost + entrant overhead) × (1+m), m ∈ {0.2, 0.5, 1.0}), `proportional` (anchor × (c_t/c_0)^ρ; no theoretical basis when inference is under 10% of price; sensitivity only) | `sticky` |
| `resale` | `discount` with d ∈ {0, 0.1, 0.5}: spare capacity sold at (1−d) × cost; `market`: spare quantity sold at min(cost, inverse demand at that quantity) | d = 0 |
| `fleet_sizing` | `right_sized` (exact whole-node spare, below 0.75 × one node's capacity per subscriber), `fleet_not_right_sized` (sensitivity only) | `right_sized` |
| overhead | ×{0.5, 1, 2} of tier overhead: mainstream €1/2/4, premium €2.5/5/10 | ×1 |
| `model_rd_eur` | null (unidentified); sensitivity €1, €3 | null |

Spare per subscriber = min(n × node, 0.75 × capacity) − basket, clipped at 0, with node = 0.75 × capacity × node_share and
n = ceil(basket / node) for a right-sized fleet (exact whole-node spare, M3.1; the v2.1 bound was
min(max(0, 0.75 × capacity − basket), node));
shortfall = min(d × cost, cost − marginal × FX) × spare, charged to subscribers (formulas and tables below,
DECISIONS #39–#42). The market option prices the spare quantity on the inverse M2 demand curve; with a right-sized
fleet this gives d = 0, so compute-demand shocks reach consumer fees only in the `fleet_not_right_sized` variant
(an extension of BRAIN #11; tested).

### What is enumerated, and why

- **Enumerated analogue layer (OBSERVED levels, ASSUMED equal weights):** only the owned fleet's electricity price,
  replayed from 14 contiguous
  11-year windows (starts 2001–2014) of EIA Oregon industrial prices, deflated by CPI-U, as real relative paths
  from the 0.082 anchor. Default: exact enumeration (each window once, equal ASSUMED weight); a seeded
  with-replacement sampler is optional. The window set must equal the frozen library unless an ASSUMED subset is
  recorded (QR7).
- **Scenario ensemble (enumerated, ASSUMED):** the full factorial of a declared grid, pricing (5 sticky
  indexation/HICP variants + 3 contestable markups) × resale (d0, d10, d50, market) × overhead (0.5, 1, 2) = 96
  settings, × 14 analogues, per scenario × basis × tier: 1,344 paths per case, 16,128 in total. Nothing is sampled.
  Indexation does not cross the cost-plus contestable regime. **A "share" is the fraction of declared grid points
  meeting a condition; it depends on which values were declared and is not a probability** (DECISIONS #36).
- **The electricity spreads carry no information about overall uncertainty and must not be shown as an uncertainty
  band** (QR10). Scenario, regime and overhead choices dominate every result.

## Results · default setting (real 2026 EUR; conditional as stated above)

Sustainable fee and posted price, December 2036 (Owned cells show the min–max over 14 windows where they differ):

| Scenario | Owned mainstream S | Rental mainstream S | Owned premium S | Rental premium S | Posted mainstream real / nominal |
|---|---|---|---|---|---|
| Abundance | 2.76 | 3.12 | 7.56 | 9.35 | Owned 15.03 / 18.66 · Rental 10.29 / 12.78 |
| Balanced | 3.00 | 4.36 | 8.75–8.77 | 15.54 | Owned 15.65 / 19.42 · Rental 13.70 / 17.00 |
| Scarcity | 4.29–4.30 | 10.39 | 15.20–15.25 | 45.71 | 16.11 / 20.00 (both bases) |

January 2026 sustainable fee: Owned mainstream €4.11 (Abundance), €4.16 (Balanced), €4.30 (Scarcity); Rental
€10.39. The v1 M2.3 reference (€4.0313, 0.12 USD/kWh, rate 0) is reproduced by override (test).

**First month a fee is cost-feasible** (capacity ≥ basket and S ≤ fee), all 14 windows unless shown:

| Case | €5 | €10 | €20 |
|---|---|---|---|
| Owned mainstream, Abundance / Balanced | 2026-01 | 2026-01 | 2026-01 |
| Owned mainstream, Scarcity | 2026-01; infeasible spell 2027-02 → 2031-12 (capacity) | same | same |
| Rental mainstream | Abundance 2030-08 · Balanced 2034-09 · Scarcity never | 2026-04 · 2026-06 · never | 2026-01 (Scarcity: spell to 2031-12) |
| Owned premium | never | Abundance 2029-07 (4) / 2029-08 (10) · Balanced 2032-11 (5) / 2032-12 (9) · Scarcity never | 2026-01 (Scarcity: spell to 2031-12) |
| Rental premium | never | Abundance 2036-01 · others never | Abundance 2030-04 · Balanced 2033-12 · Scarcity never |

Rental dates hold the 7.912 USD/GPU-h H100 rent and the GPU purchase price flat in real terms for 11 years (caveat
in the contestable section).

v1 → v2 differences come from the real capital rates (raise Owned cost) and the lower electricity anchor (lowers it):
Owned premium €10 moves from 2029-05 to 2029-07/08 (Abundance) and from 2032-03/04 to 2032-11/12 (Balanced).
Rental dates are unchanged (rent already embeds power and financing).

### Commercial price under the sticky regime: what is excluded by construction (QR2)

Because unit cost is non-negative, the sticky regime has a floor:

```
posted_real(t) ≥ (A(t) − pass_through × baskets × c_ref) × (1 − markdown),   A(t) = anchor / (1 + hicp)^(t/12)
```

| Floor (mainstream; premium in brackets) | Jan 2026 | Jan 2026, 25% price war | Dec 2036, HICP 2% | Dec 2036, HICP 3% |
|---|---|---|---|---|
| Abundance Owned (pt 1, c_ref €0.6436) | 18.71 (93.56) | 14.03 (70.17) | 14.82 (74.12) | 13.20 (65.98) |
| Abundance Rental (pt 1, c_ref €3.1569) | 13.69 (68.43) | 10.26 (51.32) | 9.80 (48.99) | 8.17 (40.85) |
| Balanced Owned (pt 0.5) | 19.34 (96.68) | 14.50 (72.51) | 15.45 (77.24) | 13.82 (69.10) |
| Balanced Rental (pt 0.5) | 16.84 (84.22) | 12.63 (63.16) | 12.95 (64.77) | 11.33 (56.64) |
| Scarcity (pt 0) | 20.00 (100.00) | 15.00 (75.00) | 16.11 (80.56) | 14.48 (72.42) |

So "no posted €5 plan" and "zero cost proximity" under the sticky regime are **excluded by construction**, not
findings. v1 floors (real-constant anchor, M2 reference): Owned/Rental mainstream 18.77/13.69, premium 93.87/68.43,
with a 25% price war 14.08/10.26. In v2 the eroding nominal sticker lowers the floor below €10 only for Abundance
Rental: the sticky regime posts ≤ €10 real from **2034-08** in 12 of 96 Abundance Rental mainstream settings (all
`sticky_nominal_h3`, HICP 3%, every resale and overhead value); the nominal sticker never falls below €10. Posted/sustainable in Dec 2036 is
5.2–5.4× for Owned mainstream, 8.9–10.0× for Owned premium, 3.1–3.3× Rental mainstream (Abundance/Balanced).

## Results · contestable low tier (posted €5 / €10 mainstream, real 2026 EUR)

**Formula (explicit entrant, DECISIONS #41):**

```
posted_real(t) = (baskets × unit_cost(t) + entrant_overhead) × (1 + m),   m ∈ {0.2, 0.5, 1.0}
```

The entrant is an efficient open-weights host on the **same unit-cost path** (same basis, scenario and electricity
analogue), with margin 0, a right-sized fleet and no resale shortfall. Its overhead is the setting's overhead grid
value (mainstream €1 / €2 / €4; knob `entrant_overhead`, null = that value). The dates therefore do not depend on the
incumbent's resale option (verified across all 4 resale values). Commercially feasible = posted ≤ fee and the full
basket served. Contestable rows never count toward cost proximity (the posted price is the entrant's, not the
operator's). First month; all 14 windows agree unless counts are shown; "spell" = reached in 2026-01, infeasible
again 2027-02 → 2031-12 (capacity), then feasible to the end.

| Owned mainstream, €5 (€10) | m = 0.2 | m = 0.5 | m = 1.0 |
|---|---|---|---|
| Abundance, overhead €1 | 2026-01 (2026-01) | 2026-01 (2026-01) | 2026-01 (2026-01) |
| Abundance, overhead €2 | 2026-01 (2026-01) | 2026-01 (2026-01) | 2030-07 (2026-01) |
| Abundance, overhead €4 | never (2026-01) | never (2026-01) | never (2027-03) |
| Balanced, overhead €1 | 2026-01 (2026-01) | 2026-01 (2026-01) | 2026-01 (2026-01) |
| Balanced, overhead €2 | 2026-01 (2026-01) | 2026-01 (2026-01) | 2034-08 (2) / 2034-09 (12) (2026-01) |
| Balanced, overhead €4 | never (2026-01) | never (2026-01) | never (2028-05 (9) / 2028-06 (5)) |
| Scarcity | €5 2026-01 with spell at €1 (every m) and €2 (m 0.2); otherwise never | €10 2026-01 with spell, except m 1.0 with €4 (never) | |

| Rental mainstream, €5 (€10) | m = 0.2 | m = 0.5 | m = 1.0 |
|---|---|---|---|
| Abundance, overhead €1 | 2028-10 (2026-01) | 2030-01 (2026-07) | 2031-11 (2027-11) |
| Abundance, overhead €2 | 2030-05 (2026-01) | 2032-05 (2027-04) | 2036-12 (2029-01) |
| Abundance, overhead €4 | never (2027-07) | never (2029-06) | never (2033-08) |
| Balanced, overhead €1 | 2031-03 (2026-01) | 2033-06 (2026-11) | 2036-12 (2029-06) |
| Balanced, overhead €2 | 2034-01 (2026-01) | never (2028-04) | never (2031-08) |
| Balanced, overhead €4 | never (2028-11) | never (2032-06) | never (never) |
| Scarcity | €5 never | €10 2026-01 with spell only at m 0.2 and overhead €1/€2; otherwise never | |

**Rental caveat.** Rental dates hold the H100 on-demand rent (7.912 USD/GPU-h, AWS list price, March 2026) and the
GPU purchase price **flat in real terms for 11 years**; every Rental decline comes from the ASSUMED efficiency path.
A falling rental market would bring the dates forward (rent −30% moves the Balanced Rental €5 cost date from 2034-09
to 2032-02; `sensitivity.json`).

**Answer to the headline question** (posted = (baskets × cost + entrant overhead) × (1 + m)): a posted €5 mainstream
plan appears only under the contestable regime. Equivalently, baskets × cost + entrant overhead ≤ €5/(1 + m): this is a
cost-plus rule for an ASSUMED entrant, not evidence that a market will post such a plan. On owned hardware it exists from January 2026 when the entrant's
overhead is at most €2 and the markup at most 50% (at a 100% markup it needs €1, or waits until 2030-07 in
Abundance and 2034-08/09 in Balanced at €2). On rented hardware it is not reached before 2028-10 (Abundance, m 0.2,
€1) or 2031-03 (Balanced), with the rent held flat. It never appears with €4 entrant overhead or on rented hardware in
Scarcity. Before the review fixes the entrant's price embedded the operator's 20% margin and resale shortfall
(`S × (1+m)`); the explicit entrant posts lower prices and its dates are earlier and independent of resale.

## Results · how resale and overhead move the €5 cost-feasibility date (mainstream)

Spare capacity is resold only for a **right-sized fleet** (DECISIONS #39, ASSUMED): an operator scales its fleet to
its subscribers at whole-node granularity at the planned load 0.75, so the spare it must resell per subscriber is the
exact whole-node spare (DECISIONS #46, M3.1; `node_share` = 8 GPUs / provisioned GPUs, 0.05 for Abundance Rental in
December 2036), on both bases:

```
node  = 0.75 × capacity × node_share                    (one node's planned-load baskets per subscriber)
spare = max(0, min(ceil(baskets / node) × node, 0.75 × capacity) − baskets)      (< one node)
shortfall = min(d × unit_cost, unit_cost − marginal × FX) × spare          (loss capped at the avoidable cost)
d_market = max(0, 1 − min(unit_cost, P_inv(Q_spare)) / unit_cost),   P_inv(Q) = 3 × (demand_scale / Q)^(1/1.1) × FX
```

The v2.1 build used the conservative bound min(max(0, 0.75 × capacity − baskets), node); the exact spare is never larger
and moves discounted-resale Rental €5 dates up to 6 months earlier ([M3_1_validation.md](M3_1_validation.md)).
Q_spare = spare × subscribers. Subscribers and the third-party API market **share one fleet**: the spare is sold
into the same ASSUMED M2 demand curve (`demand_scale` per row: 220,000 baskets scaled by the scenario's demand
rebound and events; 242,000 for Abundance in December 2036). When subscribers use more
than 0.75 × capacity the shortfall is zero and there is **no credit** for over-utilisation (asymmetric by design).
The whole-idle-fleet assumption of the first v2 build survives only as the sensitivity variant
`fleet_not_right_sized` (ASSUMED), excluded from every headline.

| Basis, scenario (overhead €1 · €2 · €4) | d0 (default) | d10 | d50 | market |
|---|---|---|---|---|
| Owned, Abundance / Balanced | 2026-01 · 2026-01 · never | same | same | same |
| Owned, Scarcity | 2026-01 · 2026-01 (spell to 2031-12) · never | same | same | same |
| Rental, Abundance | 2029-01 · 2030-08 · never | 2029-01 · 2030-09 · never | 2029-01 · 2031-02 · never | as d0 |
| Rental, Balanced | 2031-08 · 2034-09 · never | 2031-08 · 2034-10 · never | 2031-08 · 2035-07 · never | as d0 |
| Rental, Scarcity | never | never | never | never |

At-market resale of a right-sized spare gives d = 0 in every month and case: one node's spare is small against the
API market, so the inverse-demand price exceeds the unit cost. Overhead is the binding lever on owned hardware: the
January 2026 break-even overhead at €5 is €2.67–2.71 (Owned mainstream, Abundance/Balanced; €2.56 Scarcity), and
payment processing alone costs 1.5% + €0.25 = €0.33 at €5 (Stripe EEA, OBSERVED). On rented hardware the
break-even overhead at €5 is negative (−€2.31) in January 2026 and reaches €2.51 (Balanced) / €3.50 (Abundance) by
December 2036. Subscribers use 15% (Balanced) and 3% (Abundance) of fleet capacity in 2036; only under
`fleet_not_right_sized` must the rest be resold.

## Results · ensemble shares by regime (fraction of the declared grid; not probabilities)

December 2036, mainstream, share of grid points that are commercially feasible at €5 / €10 (real), within each
regime (sticky: 5 indexation variants × 4 resale × 3 overhead × 14 analogues = 840 points per case; contestable:
3 markups × 4 resale × 3 overhead × 14 = 504). Pooling the regimes would weight them by how many variants were
declared, so no pooled share is reported.

| Case | Sticky | Contestable |
|---|---|---|
| Owned Abundance | 0 / 0 | 0.67 / 1.00 |
| Owned Balanced | 0 / 0 | 0.67 / 1.00 |
| Owned Scarcity | 0 / 0 | 0.44 / 0.89 |
| Rental Abundance | 0 / 0.20 | 0.67 / 1.00 |
| Rental Balanced | 0 / 0 | 0.44 / 0.89 |
| Rental Scarcity | 0 / 0 | 0 / 0.22 |

Adding or removing a markup or overhead value changes these shares; they summarise the declared design only.
`ensemble_thresholds.spell_free` marks the setting × measure × fee entries for which no analogue has an infeasible
spell after `first_reached`; only for those is the per-month share recipe exact.

## Event impacts (Balanced, Owned mainstream, same-window paired differences, default setting)

| Event | Largest effect |
|---|---|
| Price war | −€4.67 posted (2028); sustainable fee unchanged |
| Export restrictions | −3.26 baskets of capacity per subscriber (2036); no cost change |
| GPU tariff | +€0.18 sustainable fee (2027) (whole-fleet tariff; see DATA_GAPS QR11) |
| Electricity shock | +€0.04 (2028) |
| Efficiency breakthrough | −€0.30 sustainable fee (2029); +7.8 baskets (2036) |
| Financing | +€0.05 (2028) from +3 pp real rate (upper bound); −1.07 baskets (2028) from the delay |
| Compute demand | none at the default resale at cost (BRAIN #11); lowers fees only under market resale with `fleet_not_right_sized` |

## Sensitivity (one at a time, all 12 cases, `sensitivity.json`, with threshold dates)

Balanced, December 2036 sustainable fee (Owned / Rental mainstream; default 3.00 / 4.36):
- overhead €1 → 1.75 / 3.11; €4 → 5.50 / 6.86 (Rental €5 date 2034-09 → 2031-08 / never);
- `model_rd_eur` €1 → 4.25 / 5.61 (Owned €5 first reached 2028-05; Rental never); €3 → never for both;
- resale d = 0.5 → 3.06 / 4.56 (Rental €5 date 2035-07; M3.1 exact spare); market resale → 3.00 / 4.36 (d = 0, right-sized);
- `fleet_not_right_sized` (sensitivity only): d = 0.5 → 3.98 / 7.97 (Rental €5 never); market → 3.00 / 4.36
  (Abundance Rental 6.30: €5 reached 2030-08, lost again as d rises from 0 in 2031-07 to 0.23 in December 2036);
- subscribers ×2 → capacity-short until 2028-07 (Owned €5 date moves from 2026-01 to 2028-07);
- EUR/USD 0.8 / 1.0 → Rental 4.15 / 4.56 (€5 date 2033-10 / 2035-06); rent −30% / +30% → 3.85 / 4.86
  (2032-02 / 2036-07); energy 0.12, capital rate 0 or +3 pp, life 3 years → Owned within €0.08;
- posted price: real-constant anchor 19.54 / 17.59; step reset 18.51 / 16.56; HICP 3% 14.02 / 12.07; contestable
  (m 0.2, entrant overhead €2) 2.88 / 4.18; proportional 4.87 / 3.79 (no theoretical basis).
- The sensitivity control is the deterministic default path; the sticky reference `c_ref` ignores structural
  overrides (energy, rent, capital rate, life; FX does move it), so the month-0 sticky price moves by pass-through × baskets × the
  cost change.

## Reading for the research questions (conditional)

Conditional on €2 overhead, a right-sized fleet reselling spare capacity at cost, and a mid-size open model (gpt-oss-120b fp4 on H100):
- **Cost.** A €5 mainstream plan is sustainable from 2026 on an owned fleet in every scenario (Scarcity has a
  capacity spell 2027-02 → 2031-12). On rented hardware it needs sustained efficiency gains: 2030-08 (30%/yr) or
  2034-09 (15%/yr). Overhead above about €2.7, unidentified model R&D, or resale below cost push these dates back or
  remove them.
- **Capacity**, not cost, makes plans infeasible in the Scarcity scenario.
- **Premium usage basket (10 baskets)** is cost-feasible at €20 on owned hardware from January 2026 in every
  scenario (Scarcity spell 2027-02 → 2031-12).
- **Posted prices.** Under the sticky regime the posted price cannot fall below the floor above, so a posted €5/€10
  plan is excluded by construction (except a real €10 in Abundance Rental at 3% HICP from 2034-08). Only a
  contestable low tier posts €5, and only with low overhead and markup: posted = (baskets × cost + entrant
  overhead) × (1 + m), from 2026-01 on owned hardware (overhead ≤ €2, m ≤ 0.5), from 2028-10 / 2031-03 on rented
  hardware (Abundance / Balanced, m 0.2, €1; rent held flat). Which regime holds is exactly what the
  evidence cannot yet identify (no observed EUR low tier, no repricing history).

## Validation

| Check | Verdict | Evidence |
|---|---|---|
| Reproduces M2.3 (Owned, Jan 2026, 4-year life, 0% and 6% rate, 0.12 USD/kWh) | PASS | €4.0313 and €4.1859 vs `life.json` (tests, 6 and 9 places) |
| Reproduces M2.2 (Rental, Jan 2026; €5 first reached at 30%/yr) | PASS | €10.39; 2030-08 compared with `data/processed/m2_2/summary.json` (test) |
| Independent recomputation (QuantReviewer, v1) | PASS (v1) | v2 re-review pending |
| Economic identities | PASS | sustainable fee, sticky floor, explicit-entrant and proportional formulas, right-sized resale shortfall with avoidable-cost cap, market discount at the spare quantity, closed-form flags = `households.feasibility` (tests) |
| Pinned values (F13) | PASS | Owned Dec 2036 S 2.76150 / 3.00218 / 4.29668 (deterministic path); ten contestable Rental €5/€10 dates from the unit-cost path; Rental regime shares (tests) |
| Reproducibility | PASS | full release rebuilt into a temporary folder equals `exports/v2` and `contracts/schemas` byte for byte (test) |
| Sampler sanity check (not validation) | PASS | seeded draws approach the exact library mean; sampling error of the code path only (`sampler_check.json`) |
| Sampling-frame integrity | PASS | windows equal the frozen library; a fabricated window and a single tampered price are rejected by the frozen-data check; a partial library needs an ASSUMED subset |
| Ensemble enumeration | PASS | 96 settings × 14 analogues per case, every analogue once per setting, deterministic (test) |
| Shock propagation | PASS | electricity Owned only; deployment capacity only; compute demand none at cost and under right-sized market resale, positive under `fleet_not_right_sized` market resale; financing raises Owned cost only |
| Threshold logic | PASS | non-monotone spells; capacity-short months are known not-full-service (QR4) |
| Schemas and identifiers | PASS | 26 datasets validate (23 at the v2 review); ids resolve; malformed rows rejected |
| Historical predictive validation | **INCONCLUSIVE** | No consumer price or provider cost target after the freeze (as in M2.3) |
| Calibrated uncertainty about 2036 prices | **Not claimed** | Analogue spreads cover one minor cost input; ensemble shares describe a declared grid |

Tests: `python -m unittest discover -s tests` → **142 tests, OK (1 pre-existing skip)** after M3.1 (114 at the v2.1 close), 4-12 min (the release
rebuild test runs the full export). Passing tests check arithmetic and contracts, not empirical validity.

## Status of each part

| Status | What |
|---|---|
| Scientifically validated | Reproduction of M2.2 and M2.3; identities; sampling-frame integrity; reproducibility. |
| Conditional on assumptions | Every 2026–2036 level, date, posted price and grid share. |
| Excluded by construction | Posted €5 under the sticky regime (floor identity). |
| Inconclusive | Predictive validity; any probability of €5–10 plans or of commoditization. |
| Ready for frontend integration | `exports/v2` + `contracts/schemas` + QUANT_DATA_CONTRACT.md 2.1.0 (mapping to `m3_paths.json`). |
| Needs research | Resale market for spare inference capacity; per-subscriber overhead and model R&D; EUR low-tier prices; repricing history; GPU price, efficiency and demand distributions (DATA_GAPS.md). |

## Reproduction

```bash
python scripts/build_m3_energy.py
python scripts/build_m3_registry.py
python scripts/export_m3.py --schema-out contracts/schemas          # exact mode, about 3 min, writes exports/v2
python scripts/export_m3.py --count 1000 --seed 7 --out <dir>        # optional sampled mode
python -m unittest discover -s tests
```
