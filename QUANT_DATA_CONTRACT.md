# TOKEN-FLOOR · Quantitative data contract (M3, exports v1)

Static, versioned JSON produced by the quantitative engine for any consumer, including the production frontend.
The schemas are in `contracts/schemas/<dataset>.schema.json` (JSON Schema 2020-12). Every export validates
against its schema in `tests/test_m3_audit.py`.

## Regeneration

```bash
python scripts/build_m3_energy.py      # frozen EIA + CPI-U → data/processed/m3/energy_windows.json (checksum-verified)
python scripts/build_m3_registry.py    # parameter evidence registry → config/m3_evidence.json
python scripts/export_m3.py --schema-out contracts/schemas    # exports/v1/*.json + schemas (≈10 s)
python -m unittest discover -s tests   # 100 tests, 1 pre-existing skip
```

`export_m3.py` options:
- `--count`: by default, exact enumeration of all 14 electricity windows once each. An integer draws that many
  whole windows with replacement instead (sampled mode).
- `--seed` (default 20261204): used in sampled mode and by the convergence check;
- `--path-limit` (default: all);
- `--config` (a custom scenario catalogue in the `config/m3.json` format);
- `--out`.

The same inputs and seed give byte-identical exports, and a test asserts this. `metadata.json` records the
SHA-256 of every input file.

## Envelope (all datasets)

```jsonc
{
  "schema_version": "1",          // bump on breaking field changes
  "model_version": "3.0.0",       // config/m3.json model_version
  "dataset": "trajectories",
  "units": { "sustainable_fee_eur": "nominal net EUR/subscriber/30 days", ... },
  "provenance": ["config/m3.json", "..."],    // input files, repo-relative
  "classification": "OBSERVED" | "ESTIMATED" | "ASSUMED" | "MIXED",
  "limitations": ["..."],
  "rows": [ ... ]                 // one object per row; row schema per dataset
}
```

**Classification of outputs.**
- `ESTIMATED` means computed by the engine, conditional on ASSUMED scenario inputs. Read it as the frontend's
  CONDITIONAL.
- `MIXED` datasets carry a `classification` field on every row.

**Missing data.**
- A missing value is `null`, never `0`. Unknown feasibility is `null`, not `false`.
- `estimated_magnitude` is always `null` on causal edges: no causal coefficient is identified.
- `substitutability` is not exported; it is unidentified.

## Identifiers (consistent across datasets)

| Key | Values |
|---|---|
| `scenario_id` | `abundance`, `balanced`, `scarcity` (ASSUMED, **unweighted**: no probabilities), plus any id in a custom `--config` |
| `basis` | `Owned` (hypothetical self-hosted fleet), `Rental` (observed on-demand list rent, held fixed) |
| `tier_id` | `mainstream` (2 matched baskets/30 days, €20 anchor), `premium` (10 baskets, €100 anchor) |
| `event_id` | `price_war`, `export_restrictions`, `gpu_tariff`, `electricity`, `construction_restrictions`, `deployment`, `efficiency`, `compute_demand`, `financing` |
| `window_id` | EIA source start year 2001–2014 of the electricity window replayed by a path (`null` = no replay) |
| node `id` | `oregon`, `taiwan`, `netherlands` (sourced places); `<event_id>.stage.<n>` (logical stages, null coordinates) |
| edge `id` | `<event_id>:<origin>><destination>` |

## Datasets

| File | Rows | Content |
|---|---|---|
| `overview` | scenario × basis × tier × {2026, 2036} | Headline subset of `trajectories`. |
| `trajectories` | scenario × basis × tier × year 2026–2036 | `metrics.<metric> = {n, mean, min, p05, p50, p95, max}` across windows; `snapshot_month` (`YYYY-12`); `full_service_draws`, `unknown_service_draws`; `cost_proximity_draws{10,20,30}` (posted fee within 10/20/30% above the sustainable fee, with full service); `substitutability: null`. |
| `paths` | one per window | `draws` multiplicity (1 in exact mode) and `annual[11]`, including per-year `cost_proximity`, `fee_premium_fraction` and `substitutability`. Expanding by `draws` reproduces every statistic in `trajectories`. |
| `distributions` | 2036 × price metric | Exact finite support `[{value, draws}]` over the 14-window library. |
| `thresholds` | scenario × basis × tier × measure × €5/10/20/100 | `histories[]`: distinct `{first_reached, last_infeasible, infeasible_spells, feasible_every_month_from, unknown_months, draws}`. Monthly resolution; non-monotone. |
| `cost_breakdown` | scenario × basis × tier × year | Mean EUR per basket by component; subscriber account (inference, overhead, margin, sustainable fee). |
| `event_impacts` | balanced × basis × tier × event × year | Same-draw paired baseline vs shock: mean `baseline`, `adjusted`, `absolute_delta`, `percent_delta` per metric. |
| `sensitivity` | balanced × basis × tier × parameter | One-at-a-time 2036 change for `annual_speed_gain=0`, `pass_through=0`, `margin=0.3`, `life_years=3`. The `control` is the flat-electricity deterministic path, not a window replay. |
| `convergence` | balanced Owned × tier × n ∈ {1, 16, 256, 4096} | Seeded with-replacement sampler mean vs the exact library mean. Measures sampling error only. |
| `scenarios`, `tiers`, `events` | config | ASSUMED settings. Events carry timing, severity, mechanism stages, node and edge ids. |
| `geographic_nodes`, `causal_edges` | graph | See below. |
| `historical_prices` | 67 dated observations | M2.1 panel: amount and currency (USD and EUR never converted), source URL and retrieval date, allowances as stated (`amount_as_stated` keeps the wording; numeric `amount` only when unambiguous). |
| `evidence` | 141 parameters | Registry: classification, unit, value, source, geography, coverage, transformation, uncertainty, `sampling` (`fixed` for all but the EIA series and window start). |
| `metadata` | 1 | `mode` (`exact` / `sampled`), seed, count, library size, deflator, input hashes, `historical_predictive_validation: "INCONCLUSIVE"`, `unweighted_scenarios: true`. |

**Price level.** Every input is held at its 2026 value: capex, rent, overhead, anchors, FX. The electricity
path is replayed in real terms (EIA nominal ÷ CPI-U). All money values are therefore at the **2026 price
level**, not nominal future prices.

**Metrics** (units in each envelope):

| Metric | Meaning |
|---|---|
| `unit_cost_eur` | Technical inference cost, nominal EUR per matched basket. |
| `sustainable_fee_eur` | `(baskets × unit_cost + overhead)/(1 − margin)`. A feasibility condition, not a price. |
| `commercial_fee_eur` | Conditional posted price (see mechanism below). |
| `capacity_baskets`, `requested_baskets` | Capacity per subscriber versus the basket the tier asks for. |
| `sessions_served`, `jobs_served` | Delivered usage. A shortfall is rationing, not a price cut. |
| `equilibrium_usd_per_basket` | M2 theoretical shadow price, in USD. |

**Annual sampling.** A "year" is the **December monthly snapshot** of that year; month 0 is January 2026.
Threshold dates keep monthly resolution.

## Commercial price mechanism (ASSUMED, transparent)

```
price = anchor + premium − subsidy
      + pass_through × baskets × (unit_cost − Jan-2026 reference unit_cost)
      + scarcity_surcharge   [only when capacity < requested basket or service ineligible]
price = clip(price, 0, wtp_ceiling) × (1 − fee_markdown[price-war event])
active subscribers = subscribers × (price/anchor)^(−elasticity)      [one-way; default elasticity 0]
```

- `commercial_feasible` at fee F means the posted price is ≤ F and the full basket is served at that price
  (`feasibility()` with subsidy added back).
- `cost_feasible` means capacity ≥ basket and the sustainable fee is ≤ F.
- Pass-through is two-sided: cost increases relative to January 2026 raise the posted price too. This differs
  from M2.2 `commercial()`, which only passes on savings.
- Cost proximity (10/20/30% above the sustainable fee, with full service) and `fee_premium_fraction` are exported
  per path-year and as counts in `trajectories`. Substitutability is unidentified and stays `null`.

## Geography and causality

- **Nodes with coordinates** (3) are display anchors with a cited coordinate source, coordinate basis,
  observation date and evidence source.
- **Stage nodes** (36) are logical steps of a configured mechanism and have null coordinates.
- **Edges:**
  - `role: model_transmission` edges link stages that the engine actually computes through its configured channels.
  - `role: hypothetical_geographic_context` edges are illustrative routes. Example: Netherlands → Taiwan → Oregon for
    export restrictions. They carry no shipment evidence and no magnitude.
  - Every edge is `classification: ASSUMED`, with `estimated_magnitude: null`.
- **Animating an event.** Play `events[i].geographic_node_ids`, then `stage_node_ids` in order along `edge_ids`.
  Show numbers only from `event_impacts` for that `event_id`.

## Interactive recalculation

Not provided in v1. Live recomputation would need a local Python service wrapping `m3.run_path(config, scenario,
basis, tier, overrides=..., extra_events=...)`. A single 132-month path takes about 10 ms; 14 windows
cover any draw count. Proposed interface, not implemented: `POST /m3/run {scenario_id, basis, tier_id, overrides,
extra_events, count, seed}` returning `trajectories`, `thresholds` and `paths` rows in the same schemas. Static
exports remain the integration path until M4 is authorized.

## Compatibility with `FRONTEND_DATA_CONTRACT.md` (branch `frontend-claude`)

The frontend contract was written before M3 existed. It reserves `web/public/data/m3_paths.json`. Differences:

| Frontend expects | M3 provides | Resolution |
|---|---|---|
| Monthly `months[]` 2026-01…2036-12 | Annual December snapshots, plus monthly threshold dates | Plot annual points; thresholds keep months. |
| `quantiles.p10/p50/p90` | `min/p05/p50/p95/max` over 14 windows in `trajectories` | Show min–max as the analogue range; any quantile can be recomputed from `paths`. |
| `scenarios[].scenario` uses M2.2 names (e.g. "No events") | `scenario_id` abundance / balanced / scarcity, plus `tier_id` | Key by `(scenario_id, basis, tier_id)`; M2.2 names stay for the deterministic panel. |
| `sample_paths: number[][]` (EUR per subscriber-month) | `paths[].annual[].sustainable_fee_eur` / `commercial_fee_eur`, with `draws` | Expand or weight by `draws`. |
| `threshold_share` per month | `thresholds.histories` with `draws` | Share of windows feasible at month m = Σ draws of histories feasible at m, where a month is feasible if it is ≥ `first_reached`, outside every spell and not unknown. This is a share of 14 analogues, not a probability. |
| `sampling_note` | `metadata` + `evidence` rows `eia_or_industrial_price`, `historical_window_start` | Quote them. |

**Recommended integration.** Extend `web/scripts/export_frontend_data.py` to read `exports/v1` and write
`m3_paths.json`, then set `meta.files["m3_paths.json"]`. No engine change is needed. The frontend's SYNTHETIC
preview should then be replaced by these conditional quantiles, labelled "conditional on scenario; electricity
analogue only".

## Integration limitations

- The only replayed input is owned-fleet electricity. Rental paths therefore have zero variance by construction (a
  control, not a finding). Owned dispersion is small: the 2036 sustainable-fee min–max range is €0.08 or less in
  every case. Scenario choice dominates every result. For example, the efficiency assumption alone (15%/yr vs
  0%/yr) moves the balanced Owned 2036 fee from €2.97 to €4.03.
- The quantiles are frequencies over a finite historical analogue under fixed assumptions. They are **not**
  probabilities of future prices and **not** probabilities of commoditization.
- `event_impacts`, `sensitivity` and `convergence` are computed for the `balanced` scenario only.
