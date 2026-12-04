# TOKEN-FLOOR · Frontend data contract (v1.1.0)

The interface between the quantitative engine and the public website in `web/`. The frontend never imports
`src/token_floor` and never runs a simulation. It reads static JSON produced by one read-only exporter.

```
data/processed/{m2,m2_1,m2_2,m2_3} + config/m2_2_events.json      exports/v1 (M3, QUANT_DATA_CONTRACT.md)
        │  python web/scripts/export_frontend_data.py [--m3 …/exports/v1]   (stdlib only, read-only)
        │                                          └─ web/scripts/m3_bridge.py
        ▼
web/public/data/{meta,history,scenarios,life,market,sensitivity,m3_paths}.json
        │  fetch() at runtime, cached per session (web/src/lib/data.ts)
        ▼
React components (types in web/src/lib/contract.ts)
```

## Rules the contract enforces

- **Missing is `null`.** Empty CSV cells become `null`, never `0`. The UI renders `—`.
- **No currency conversion in data.** USD and EUR price series stay separate. `eur_per_usd` appears only as an
  ASSUMED identity input, and only because the engine already uses it.
- **Every file declares provenance** (`OBSERVED` or `CONDITIONAL`) and carries the engine's own label text.
- **No probabilities.** Scenario envelopes are ranges across named what-ifs, never probability bands.
- **Versioning.** Bump `contract_version` (semver) whenever a field is renamed or removed; additive fields are a
  minor bump. `contract.ts` must change in the same commit.

## Regeneration

```bash
python web/scripts/export_frontend_data.py      # from the repo root, or `npm run data` inside web/
python web/scripts/export_frontend_data.py --m3 ../token-floor/.worktrees/quant-m3-codex/exports/v1   # refresh M3
```

Without `--m3` (and with no `exports/v1` in this tree) the committed `m3_paths.json` is kept unchanged.

Run it after any change to `data/processed/**` or `config/m2_2_events.json`. The output is committed so the site
builds without Python.

### Integrity check (blocking)

The browser recomputes subscription feasibility from per-month unit costs with the documented identity:

```
P_sust(t)  = (load × eur_per_basket(t) + overhead) / (1 − margin)
feasible(F) ⇔ capacity(t) ≥ load  and  P_sust(t) ≤ F
```

Before writing anything, the exporter recomputes every `first_reached` month from `paths.csv` and compares it with
`data/processed/m2_2/summary.json`. On any mismatch it exits non-zero. The current export reproduces all
144 thresholds (48 series × 3 fees) exactly, at load 2 baskets, overhead €2, margin 0.2.

## Files

### `meta.json`
| Field | Meaning |
|---|---|
| `contract_version` | Semver of this contract. |
| `generated_at` | UTC export timestamp. |
| `source_commit` | `git rev-parse --short HEAD` of the engine repo at export time, or `null`. |
| `milestones` | Status strings shown in the footer, e.g. `"M3": "built at 776d3f2, awaiting review"`. |
| `files` | Map of file name → description. **A `null` value means "not produced"**: the frontend does not fetch it and renders an empty state instead of a 404. |

### `history.json` (M2.1 panel + M2.3 validation, OBSERVED)
- `prices[]`: one row per dated list price. Fields: `id` (`plan|region|date`), `provider`, `product`, `tier`,
  `region`, `date`, `amount`, `currency`, `frequency`, `price_basis`, `tax`, `source`, `provenance`.
  Sources: `data/processed/m2_1/prices.csv` joined to `observations.csv`.
- `allowances`: `metrics.json → "Dated numerical allowances by plan"`, passed through unchanged.
- `validation`: `period`, `coverage`, `by_currency` (persistence vs log-linear error stats), `verdict`
  (currently `INCONCLUSIVE`), `reasons[]`. Source: `data/processed/m2_3/validation.json`.

### `scenarios.json` (M2.2 deterministic paths, CONDITIONAL)
- `months[]`: `2026-01` … `2036-12` (132 entries); every per-month array below aligns with it.
- `thresholds_eur`, `regimes[]` (4), `identity` (formula and ASSUMED inputs), `efficiency_cases`,
  `capital_rate_scenarios`, `events` (preset name → event definitions from `config/m2_2_events.json`), plus the
  engine's `label`, `scenario_note`, `basis_note` and `regime_fee_note` strings.
- `series[]`: 48 entries = 2 bases (`Owned`, `Rental`) × 2 efficiency cases × 12 scenarios. Each has:
  - `eur_per_basket[]`: inference cost, EUR per basket;
  - `capacity_baskets_per_subscriber[]`;
  - `regime_fee_eur{regime: []}`: the engine's commercial fee under each named pricing regime;
  - `clipped_months{month: note}`: where event severities were clipped to registry bounds;
  - `engine_thresholds{"EUR 5"|"EUR 10"|"EUR 20": ReachSummary}`: first reached, last infeasible month and spells,
    copied verbatim from the engine (feasibility is not monotone).

### `life.json` (M2.3 life × capital-rate sweep, CONDITIONAL)
`rows[]` from `data/processed/m2_3/life.json`: `basis`, `life_years`, `capital_rate_per_year`, `annual_speed_gain`,
initial/final/min/max required EUR per subscriber-month, initial capacity, and `cost_feasible_by_fee_eur`.
`scope`, `horizon`, `threshold_units` and `assumptions` are passed through.

### `market.json` (M2 comparative statics, CONDITIONAL)
`rows[]` from `data/processed/m2/scenarios.csv`: `sustainable`, `marginal`, `clearing`, `equilibrium`,
`premium`, `capacity`, `served`, `spare`, `rationed` per `scenario` × `regime`. **USD per basket, Rental basis.**

### `sensitivity.json` (M2.2 one-at-a-time sensitivity, CONDITIONAL)
`rows[]` from `data/processed/m2_2/sensitivity.csv`: `basis`, `parameter`, `value`, `provenance`, `fee_eur`,
`first_reached`, `feasible_every_month_from`. Drives the lab tornado.

### `m3_paths.json` (M3 constrained Monte Carlo, CONDITIONAL), contract 1.1.0
Produced by `web/scripts/m3_bridge.py` from the quantitative exports `exports/v1` (QUANT_DATA_CONTRACT.md). The
bridge never imports the engine. Before writing, it aborts if any of these fails:
1. every statistic in `trajectories.json` (n, min, p05, p50, p95, max, mean per case, year and metric) is
   recomputed from `paths.json` with draw multiplicities (7,392 checks at engine `776d3f2`);
2. the M2 inputs M3 was built on (SHA-256 in `metadata.json`) are byte-identical to this repo's files, so the
   M2.2 and M3 panels describe the same engine (9 files);
3. scenario, tier and event identifiers resolve across datasets.

Schema (TypeScript `M3Paths` in `web/src/lib/contract.ts`):

```jsonc
{
  "contract_version": "1.1.0", "label": "…", "provenance": "CONDITIONAL", "model_version": "…",
  "source": { "commit", "baseline_commit", "mode": "exact", "seed", "library_size", "draws_per_case",
              "deflator", "historical_predictive_validation": "INCONCLUSIVE",
              "shared_inputs_verified": [], "statistics_recomputed": 7392 },
  "years": [2026, …, 2036],            // December snapshots; thresholds keep monthly resolution
  "snapshot", "price_level", "sampling_note", "limitations": [],
  "scenarios": [{ "id", "label", "annual_speed_gain", "pass_through", "scarcity_surcharge", "events" }],
  "tiers": [{ "id", "label", "anchor", "human_sessions", "agent_jobs", "overhead", "margin", "wtp_ceiling" }],
  "events": [{ "id", "label", "start_month", "ramp_months", "duration_months", "recovery_months", "persistence",
               "severity": {}, "mechanism": [],
               "impacts": { "Owned|mainstream": { "sustainable": [], "commercial": [], "capacity": [] } } }],
  "impacts_scenario": "balanced",      // impacts = mean over analogues of (with event − without), per year
  "cases": [{
    "scenario_id", "basis": "Owned" | "Rental", "tier_id", "requested_baskets",
    "windows": [2001, …], "draws": [1, …],                  // one historical electricity analogue per row
    "series": { "sustainable" | "commercial" | "unit_cost" | "capacity": [[/* per year */]] },  // [window][year]
    "full_service": [[true, …]],
    "stats": { "<metric>": { "min", "p05", "p50", "p95", "max", "mean": [/* per year */] } },
    "cost_proximity": { "10" | "20" | "30": [/* windows with posted fee within x% of cost, per year */] },
    "cost_proximity_unknown": [],                             // capacity-short years, not counted
    "thresholds": [{ "measure": "cost_feasible" | "commercial_feasible", "fee_eur",
                     "histories": [{ "first_reached", "last_infeasible", "infeasible_spells", "unknown_months", "draws" }] }]
  }],
  "convergence": [], "sensitivity": []
}
```

Reading rules the lab follows: the band is the min–max **range across analogues**, never a probability interval;
thresholds are non-monotone (first reached, spells, "not by Dec 2036"); scenarios are unweighted.

## Pending interfaces: what Codex needs to provide

### 1. Verified geography (`geo_reference`, currently v0, frontend-curated)
`web/src/content/geo.ts` holds about 50 **city-level** nodes. Each has `verification: "pending"` and
`source: null`, and the UI badges all of them UNVERIFIED. No node carries capacity, MW or wafer figures. Needed:
- a dated primary source per node: `{ source_url, accessed, verification: "verified" }`; and
- optionally, capacity fields as OBSERVED parameters with unit, date and source.

Routes are ILLUSTRATIVE because **the M2.2 engine is not spatial**: it applies each channel to one global supply
chain. If the engine gains regional channels, export them per region so the map can colour countries from model
output rather than from illustrative assignments.

### 2. Continuous parameter surfaces (optional)
The lab deliberately has no sliders for hardware price, energy price, GPU life or demand. Those enter the engine
non-linearly, and the browser must not approximate them. If wanted, export a pre-computed grid in the
`sensitivity.json` style, i.e. rows of `(parameter, value) → per-month eur_per_basket and capacity`. The browser
then interpolates only between engine-computed points.

### 3. Commodity tiers
The €5, €10, €20 and €100 thresholds are illustrative, not Spotify prices. The engine exports EUR 5, 10 and 20.
The €100 tier is computed in the browser with the same identity at default assumptions. Adding `EUR 100` to the
engine's `thresholds_eur` would let the integrity check cover it too.
