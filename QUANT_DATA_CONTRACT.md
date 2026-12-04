# TOKEN-FLOOR · Quantitative data contract (M3 / M3.1 / M4a, contract 2.2.0, exports v2)

Static, versioned JSON produced by the quantitative engine for any consumer, including the production frontend.
Schemas: `contracts/schemas/<dataset>.schema.json` (JSON Schema 2020-12). Every export validates against its schema
in `tests/test_m3_audit.py`, and a test rebuilds the whole release and compares it byte for byte.

## Version history

| Contract | Exports | Change |
|---|---|---|
| 1 | `exports/v1` (commit 776d3f2; removed from the working tree) | M3 v1. |
| **2.2.0** (minor, additive) | `exports/v2` | M4a: new datasets `sd_paths`, `sd_regimes`, `sd_capex_validation` and `frontier_points` (30 datasets); `metadata` gains `sd_model_version` and `sd`; envelope `contract_version` is `2.2.0` and every envelope gains `family` (`m3` or `m4a_sd`; SD model_version `4a.1.0`, M3 stays `3.2.0`); every pre-existing dataset's `rows` are unchanged (sha256 fixture). |
| 2.1.0 (minor, additive) | `exports/v2` | M3.1: new datasets `variance_decomposition`, `frontier_sweep`, `engine_manifest` (26 datasets); `metadata` gains `variance_decomposition` and `frontier_sweep` design records; `contract_version` is `2.1.0` and `model_version` `3.2.0` on every envelope. Numbers moved because of the exact whole-node spare (DECISIONS #46): `ensemble_paths` 384/1,152 rows, `ensemble_thresholds` 240/1,152, `ensemble_summary` 87/132 and `sensitivity` 8/336 (conditional on 100,000 subscribers, ASSUMED); `evidence` gains six `m3_1.sweep.*` rows with `sampling` = `swept_sobol`; existing fields and schemas are otherwise unchanged. |
| 2.0.0 (major) | `exports/v2` | Renamed `distributions` → `analogue_support` and `convergence` → `sampler_check`. Money is real 2026 EUR (HICP) with a nominal posted price added; defaults changed (nominal-sticky anchor, Oregon 2025 electricity anchor, real capital rates per scenario). Added `break_even_overhead` and five `ensemble_*` datasets; `not_full_service_draws`; third threshold measure; classification `CONDITIONAL`; `contract_version` on every envelope. |

## Regeneration

```bash
python scripts/build_m3_energy.py      # frozen EIA + CPI-U → data/processed/m3/energy_windows.json (checksum-verified)
python scripts/build_m3_registry.py    # parameter evidence registry → config/m3_evidence.json (176 parameters)
python scripts/export_m3.py --schema-out contracts/schemas    # exports/v2/*.json + schemas (about 3 min)
python -m unittest discover -s tests   # see HANDOFF.md for the latest count
```

`export_m3.py` options: `--count` (default: exact enumeration of the 14 electricity windows; an integer draws whole
windows with replacement), `--seed` (default 20261204; sampled mode and `sampler_check`), `--path-limit`,
`--config` (a catalogue in the `config/m3.json` format, including `defaults` and `ensemble`), `--out`.
`metadata.json` records the SHA-256 of every input. Total size of `exports/v2`: about 7.0 MB.

## Envelope (all datasets)

```jsonc
{
  "schema_version": "2",
  "contract_version": "2.2.0",
  "model_version": "3.2.0",                  // config/m3.json
  "dataset": "trajectories",
  "units": { "sustainable_fee_eur": "real EUR at 2026 prices (euro-area HICP), net of VAT/subscriber/30 days", ... },
  "provenance": ["config/m3.json", "..."],
  "classification": "OBSERVED" | "ASSUMED" | "MIXED" | "CONDITIONAL",
  "limitations": ["..."],
  "rows": [ ... ]
}
```

- `CONDITIONAL`: computed by the engine, conditional on ASSUMED scenario, tier and consumer settings (replaces v1's
  `ESTIMATED` for model outputs). `MIXED` datasets carry a `classification` on every row.
- Missing is `null`, never `0`. Unknown feasibility is `null`, not `false`. A capacity-short month is a known
  failure of full service (`false`), not unknown.

## Price level and units

- **Every EUR value is real 2026 EUR, net of VAT**, deflated by an ASSUMED euro-area HICP path (2%/yr; stress 3%);
  January 2026 = 1. The €5/€10/€20/€100 thresholds are real 2026 EUR. Exception: `commercial_fee_nominal_eur` and
  the measure `commercial_feasible_nominal` are nominal EUR of the month.
- Nominal from real: `nominal = real × (1 + hicp)^(month/12)`, month 0 = January 2026 (December of year y is month
  `12 × (y − 2026) + 11`).
- EUR/USD 0.9 is a real exchange rate at 2026 prices (relative PPP, ASSUMED). Capital rates are real.
- Gross sticker = net × (1 + VAT); Spain's statutory 21% is registered (`m3.vat_rate_es`).
- **The electricity analogue spreads carry no information about overall uncertainty and must not be drawn as an
  uncertainty band.** Ensemble shares are fractions of a declared grid, never probabilities.

## Identifiers

| Key | Values |
|---|---|
| `scenario_id` | `abundance`, `balanced`, `scarcity` (ASSUMED, unweighted) |
| `basis` | `Owned` (hypothetical self-hosted fleet), `Rental` (observed on-demand list rent, held fixed) |
| `tier_id` | `mainstream` (2 matched baskets, €20 anchor), `premium` (premium usage basket, 10 baskets, €100 anchor) |
| `event_id` | `price_war`, `export_restrictions`, `gpu_tariff`, `electricity`, `construction_restrictions`, `deployment`, `efficiency`, `compute_demand`, `financing` |
| `window_id` | EIA start year 2001–2014 of the replayed electricity window (`null` = no replay) |
| `setting_id` | `<scenario>.<basis>.<tier>.<pricing_id>.<resale_id>.oh<multiplier>`, e.g. `balanced.Owned.mainstream.contestable_m20.d0.oh1` (stable) |
| `pricing_id` | `sticky_real`, `sticky_nominal_h2`, `sticky_nominal_h3`, `sticky_reset_h2`, `sticky_reset_h3`, `contestable_m20`, `contestable_m50`, `contestable_m100` |
| `resale_id` | `d0`, `d10`, `d50` (discount on unit cost), `market` (min(cost, inverse M2 demand at the spare quantity)); resale applies to a right-sized fleet (exact whole-node spare, below 0.75 × one node's capacity per subscriber) |
| node `id`, edge `id` | as in v1: sourced places `oregon`, `taiwan`, `netherlands`; stages `<event_id>.stage.<n>`; edges `<event_id>:<origin>><destination>` |

## Default-setting datasets

Default setting (`metadata.default_setting`): `nominal_sticky` anchor, HICP 2%, `sticky` regime, resale at cost
(d = 0), tier overhead ×1, `model_rd_eur` null.

| File | Rows | Content |
|---|---|---|
| `overview` | scenario × basis × tier × {2026, 2036} | Headline subset of `trajectories`. |
| `trajectories` | scenario × basis × tier × year | `metrics.<m> = {n, mean, min, p05, p50, p95, max}` over the 14 windows for `unit_cost_eur`, `sustainable_fee_eur`, `commercial_fee_eur` (real), `commercial_fee_nominal_eur`, `resale_shortfall_eur`, `subscriber_share_of_capacity`, `capacity_baskets`, `requested_baskets`, `sessions_served`, `jobs_served`, `equilibrium_usd_per_basket`; `full_service_draws`, `not_full_service_draws`, `unknown_service_draws`; `cost_proximity_draws{10,20,30}`; `substitutability: null`. |
| `paths` | one per window | `annual[11]` with the metrics above, `full_service`, `capacity_short`, `fee_premium_fraction`, `cost_proximity`; `draws` multiplicity. Expanding by `draws` reproduces `trajectories`. |
| `analogue_support` | 2036 × price metric | Finite support `[{value, draws}]` over 14 equally weighted analogues of one minor cost input. **Not a distribution of 2036 prices.** (v1 `distributions`.) |
| `thresholds` | case × measure × €5/10/20/100 | Measures `cost_feasible`, `commercial_feasible` (real), `commercial_feasible_nominal`; `histories[]` of `{first_reached, last_infeasible, infeasible_spells, feasible_every_month_from, unknown_months, draws}`. |
| `break_even_overhead` | case | `min_eur` / `max_eur`: per fee, 132 monthly values (2026-01…2036-12) over the windows of `fee × (1 − margin) − inference − resale shortfall`; null when capacity is short; `capacity_short_draws[132]`. |
| `cost_breakdown` | case × year | Mean EUR/basket by component; subscriber account (inference, overhead, resale shortfall, margin, sustainable fee). |
| `event_impacts` | balanced × basis × tier × event × year | Same-window paired baseline vs shock. |
| `sensitivity` | case × parameter | One-at-a-time 2036 change for 26 ASSUMED perturbations (speed gain, pass-through, margin, life, overhead ×0.5/×2, `model_rd_eur` 1/3, subscribers ×0.5/×2, EUR/USD 0.8/1.0, energy 0.12, rent ±30%, anchor ×0.75/×1.25, capital rate 0/+3 pp, resale d 0.5 and market, HICP 3%, indexation real-constant/step-reset, regimes contestable/proportional), with `baseline_thresholds` and `adjusted_thresholds` (first reached, last infeasible) for cost and commercial feasibility at €5/10/20. Control: deterministic default path, no window replay. |
| `sampler_check` | balanced Owned × tier × n ∈ {1, 16, 256, 4096} | **Sampler sanity check**: seeded draws vs the exact library mean. Not validation evidence. (v1 `convergence`.) |
| `scenarios`, `tiers`, `events` | config | ASSUMED settings (scenario `structural.capital_rate` is real; `financing` severity has `capital_rate_added`). |
| `geographic_nodes`, `causal_edges` | graph | As in v1. |
| `historical_prices` | 67 dated observations | M2.1 panel; USD and EUR never converted. |
| `evidence` | 176 parameters | Registry with classification, unit, value, source, URL, geography, coverage, transformation, retrieval date, uncertainty and `sampling` (`fixed`, `enumerated` for ensemble grid values, or the electricity replay). |
| `metadata` | 1 | Mode, seed, library size, input hashes, `contract_version`, `price_level`, `default_setting`, `ensemble` design (`enumeration: exhaustive`, `sampling: null`, counts, `share_semantics`), `historical_predictive_validation: "INCONCLUSIVE"`. |

## Scenario ensemble datasets

The ensemble is the **exhaustive** enumeration of the declared ASSUMED grid (`config/m3.json` `ensemble`):
8 pricing variants × 4 resale options × 3 overhead multipliers = 96 settings per scenario × basis × tier (1,152
settings), each crossed with the 14 electricity analogues (16,128 setting-analogue paths). Nothing is sampled.

| File | Rows | Content |
|---|---|---|
| `ensemble_settings` | 1,152 | `setting_id`, dims, `pricing_id`, `pricing_regime`, `anchor_indexation` and `hicp` (null for the contestable regime), `hicp_for_nominal` (the rate that converts real to nominal for this row; 0.02 on contestable rows), `contestable_markup`, `resale_id`, `resale`, `resale_discount` (null for market), `overhead_multiplier`, `overhead_eur`. |
| `ensemble_paths` | 1,152 (one per setting) | `window_ids[k]` (list of analogue start years sharing path k), `sustainable_fee_eur[k][11]`, `commercial_fee_eur[k][11]` (real, December 2026…2036, 4 significant digits). Every analogue appears exactly once per setting. |
| `ensemble_physical` | case × distinct path | `unit_cost_eur[11]`, `capacity_baskets[11]`, `requested_baskets`, `window_ids` (setting-independent). |
| `ensemble_thresholds` | 1,152 | `thresholds[measure][fee] = [[first_reached, last_infeasible, analogue_count], ...]` for the three measures and €5/10/20/100 (monthly, computed unrounded); `spell_free[measure][fee]` = true when no analogue has an infeasible spell after `first_reached`. Spells are only in the default `thresholds`. |
| `ensemble_summary` | case × year | `grid_points` (1,344), `share_cost_feasible`, `share_commercial_feasible`, `share_commercial_feasible_nominal` per fee, `by_pricing_regime`, and min/p50/max of the sustainable fee and posted price. **Share of the declared grid, not a probability; it changes if grid values change.** |

Reproducing a December flag from the arrays (elasticity 0, no subsidy): commercially feasible at fee F ⇔ posted ≤ F,
posted ≥ sustainable (contestable rows: the entrant's own cost, always met) and capacity ≥ requested; cost-feasible ⇔ sustainable ≤ F and capacity ≥ requested. Rounded
arrays can differ from these flags at an exact boundary; the threshold datasets use unrounded values.

## M3.1 datasets (contract 2.1.0)

| File | Rows | Content |
|---|---|---|
| `variance_decomposition` | 216 = 12 cases × 3 scopes (`pooled`, `sticky`, `contestable`) × 6 outcomes | Exact ANOVA decomposition of the declared, equally weighted grid (pricing × resale × overhead × analogue window; 1,344 points pooled). `outcome` is `sustainable_fee_2036_12`, `commercial_fee_2036_12` (real 2026 EUR) or `reached_by_2036_12.<measure>.<fee>` (indicator that the first-reached month exists; **never is its own category**, nothing imputed). Per row: `status` (`decomposed`, `zero_variance`, `undefined_missing_values`), `mean`, `total_variance`, `terms[]` (main effects and two-way interactions with `variance` and `share`), `higher_order` (three- and four-way), `level_means`, `pricing_main_effect_split` (pooled only), `first_reached_by_level` (indicators, pooled only: points, never count, min / lower median / max month per factor level). **Shares describe the grid design, not uncertainty in the world; not probabilities.** The `pooled` scope weights regimes 5:3 by declared variant count (#42 caveat; labelled in `label`); prefer `sticky` and `contestable`. |
| `frontier_sweep` | 72 = 3 scenarios × 2 bases × 2 measures (`cost_feasible`, `commercial_feasible`) × EUR 5/10 × 3 deadlines (2030-12, 2033-12, 2036-12) | Unscrambled Sobol sweep, N = 1,024 (`metadata.frontier_sweep` holds the six ASSUMED ranges), mainstream tier. `share_of_swept_space` = `n_feasible` / `n_points` (**uniform design measure, not a probability**), `feasible_minimal_box`, `pair_frontiers` (8 bins per pair of active inputs), `boundary_points` (`feasible_side` / `infeasible_side` coordinates in real units, `normalized_gap` < 1e-3), `inert_dimensions`. "Feasible by" = first witnessed crossing at or before the deadline. |
| `engine_manifest` | 11 modules | `status` IMPLEMENTED / PARTIAL / PLANNED / REJECTED, `inputs`, `outputs`, `equations` (plain text), `source_files`, `commits`, `data_files`, `tests`, `specified_in`, `rejection_reason`, `limitations`. PLANNED and REJECTED entries repeat DECISIONS #44 only; unspecified fields are null. For the frontend "Engine" page. |

## M4a datasets (contract 2.2.0)

| File | Rows | Content |
|---|---|---|
| `sd_paths` | 36 | One System Dynamics run each (`sd_scenario_id` is an SD scenario, not an M3 `scenario_id`) (5 scenarios x lives 3-6 years, plus low/high of 7 behavioural parameters on `steady`, life 4, plus two `variable_cost_pricing` glut sensitivities on `pause` and `bust`): `params` (ASSUMED), `demand_growth`, `initial` (observed-capex spin-up), 16 monthly series of 132 values (`orders_usd`, `capital_in_service_usd`, `under_construction_usd`, `completions_usd`, `retirements_usd`, `capacity_baskets`, `demand_pressure`, `perceived_pressure`, `utilization`, price and unit costs in USD per basket, `margin`, `efficiency_factor`), monthly `regime` and `allowance_pressure`, `stock_check` (conservation residuals), `summary` (incl. `orders_2036_usd`, `observed_calendar_2025_usd`, `overlay_2026`: observed 2026Q1-Q3 against the run). Nominal undeflated USD at five-company-panel scale (`under_construction_usd` is start of month); ratios are scale-free. SD datasets carry envelope `family` `m4a_sd` and `model_version` 4a.1.0; every other dataset has `family` `m3`. |
| `sd_regimes` | 36 | Per run: threshold `rule` (ASSUMED), `spells` (regime, inclusive YYYY-MM endpoints, months), `months_in_regime`, `switches`, `first_month_in_regime`. No probabilities. |
| `sd_capex_validation` | 1 + 3 + 31 + 7 + 155 | `kind` = `summary` (cutoff, fit, hold-out metrics, criteria, verdict, baseline direction agreement, coverage, revisions; label "pattern check, not empirical validation of 2026-2036 outcomes"), `alternative` (declared-after / post-hoc specifications, never tests), `quarter` (observed vs SD vs baselines), `identification` (re-fit table per parameter), `observed` (company x quarter value, method, accession, filing date, retrieval date, tag, caption). |
| `frontier_points` | 1 + 24 | `kind` `design`: the 1,024 Sobol points in the engine's order, natural units, 4 significant digits, `dimensions` order. `kind` `set` per scenario x basis x measure x fee: `first_reached_month_index` (0 = 2026-01, null = not reached) and `feasible_by_deadline` (0/1 strings, point order) for 2030-12, 2033-12 and 2036-12; per-deadline counts equal `frontier_sweep.n_feasible`. Share semantics as in `frontier_sweep`: not a probability. |

Regenerate: `python scripts/build_m4a_capex.py [--fetch]` (capex panel), `python scripts/run_m4a.py` (pattern check, about 1.5 minutes), then `python scripts/export_m3.py --schema-out contracts/schemas`.

## Commercial price mechanisms (ASSUMED)

```
A(t) = anchor/(1+hicp)^(t/12) [nominal_sticky] | anchor [real_constant] | step reset at 15% real erosion [step_reset]
sticky:          price = A(t) + premium − subsidy + pass_through × baskets × (unit_cost − c_ref) [+ surcharge if short]
contestable:     price = (baskets × unit_cost + entrant_overhead) × (1 + m)   (explicit entrant, margin 0, no resale shortfall)
proportional:    price = A(t) × (unit_cost / c_ref)^rho          (sensitivity only)
price = clip(price, 0, wtp_ceiling) × (1 − fee_markdown)
spare = min(max(0, planned_load × capacity − baskets), planned_load × capacity × node_share)   [right_sized; uncapped for fleet_not_right_sized]
sustainable_fee = (baskets × unit_cost + overhead + min(d × unit_cost, unit_cost − marginal × FX) × spare) / (1 − margin)
d_market = max(0, 1 − min(unit_cost, P_inv(spare × subscribers)) / unit_cost),  P_inv(Q) = 3 × (scale/Q)^(1/1.1) × FX
```

- `c_ref` is the scenario's January 2026 no-event unit cost, fixed through every intervention.
- **Sticky floor (identity, QR2):** `price ≥ (A(t) − pass_through × baskets × c_ref) × (1 − markdown)`. Posted €5
  plans are excluded by construction under the sticky regime; see the report for floor values.
- `commercial_feasible` at F: posted (real) ≤ F and the full basket is served at that price. `cost_feasible`:
  capacity ≥ basket and sustainable fee ≤ F. Cost proximity: posted within 10/20/30% above the sustainable fee with
  full service; false when not full service; null only when the price or sustainable fee is unknown.

## Geography and causality

Unchanged from v1. Nodes with coordinates (3) are display anchors with sources. Stage nodes have null coordinates.
`model_transmission` edges link computed stages; `hypothetical_geographic_context` edges are illustrative routes
without shipment evidence. Every edge is ASSUMED with `estimated_magnitude: null`.

## Mapping to the frontend's `m3_paths.json` (`FRONTEND_DATA_CONTRACT.md`, branch `frontend-claude`)

| Frontend needs | v2 source | How |
|---|---|---|
| Many animated paths ("Monte Carlo") | `ensemble_paths` + `ensemble_settings` | Each `(setting_id, k)` is one real engine path; expand `window_ids[k]` for per-analogue paths (16,128 in total). Label: "scenario ensemble: every combination of a declared grid × 14 electricity analogues; not a probability distribution". |
| Filters by assumption | `ensemble_settings` | Filter on `scenario_id`, `basis`, `tier_id`, `pricing_regime`, `anchor_indexation`, `hicp`, `contestable_markup`, `resale_id`, `overhead_multiplier`. |
| `sample_paths: number[][]` (EUR/subscriber-month) | `ensemble_paths.sustainable_fee_eur` / `commercial_fee_eur` | Annual December points 2026–2036, real 2026 EUR; nominal via the formula above. |
| Monthly `months[]` | Default `thresholds`, `break_even_overhead` (monthly), annual elsewhere | Plot annual points; keep threshold dates monthly. |
| `quantiles.p10/p50/p90` | `trajectories` (`min/p05/p50/p95/max` over 14 analogues) or `ensemble_summary` (min/p50/max over the grid) | Show as "analogue range" or "grid range", never as a confidence band. |
| `threshold_share` per month | `ensemble_thresholds` | Share of grid points feasible at month m = Σ counts of entries with `first_reached ≤ m` and (`last_infeasible` null or < m) / grid points. Exact for entries with `spell_free` true; for the others the recipe is an upper bound in spell months (use the default `thresholds` spells). Label "share of declared grid". |
| `scenarios[].scenario` | `scenario_id` + `tier_id` + `setting_id` | M2.2 names stay for the deterministic panel. |
| Physical layer (cost, capacity) | `ensemble_physical` | One series per case and distinct analogue path. |
| `sampling_note` | `metadata.ensemble`, `evidence` rows `eia_or_industrial_price`, `historical_window_start`, `m3.ensemble_grid` | Quote them verbatim. |

**Recommended integration.** Extend `web/scripts/export_frontend_data.py` to read `exports/v2` and write
`m3_paths.json`; set `meta.files["m3_paths.json"]`. No engine change is needed.

## Interactive recalculation

Not provided. `m3.run_settings(config, scenario, basis, tier, [settings...], annual_inputs=window)` evaluates any
number of consumer settings on one physical path (about 2 ms per setting after a 10 ms engine pass), so a local
service could recompute on demand. Static exports remain the integration path until M4 is authorized.

## Integration limitations

- Only owned-fleet electricity is replayed; Rental paths have zero analogue variance by construction (a control).
- Scenario, regime, overhead and resale choices dominate every result; analogue spreads are at most €0.05 on
  the 2036 sustainable fee in any default case.
- `event_impacts` and `sampler_check` are computed for `balanced` only; `sensitivity` covers all 12 cases.
- Ensemble arrays are rounded to 4 significant digits; dates and shares are computed before rounding.
