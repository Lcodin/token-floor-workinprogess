# TOKEN-FLOOR · Frontend data contract (v1.0.0)

The interface between the quantitative engine and the public website in `web/`. The frontend never imports
`src/token_floor` and never runs a simulation. It reads static JSON produced by one read-only exporter.

```
data/processed/{m2,m2_1,m2_2,m2_3} + config/m2_2_events.json
        │  python web/scripts/export_frontend_data.py   (stdlib only, read-only)
        ▼
web/public/data/{meta,history,scenarios,life,market,sensitivity}.json   (+ m3_paths.json when M3 exists)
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
```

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
| `milestones` | Status strings shown in the footer, e.g. `"M3": "not available"`. |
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

## Pending interfaces: what Codex needs to provide

### 1. `m3_paths.json` (M3 constrained Monte Carlo), highest priority
The lab's "Monte Carlo distribution" panel is wired and waiting. Until the file exists it shows an empty state.
An optional, red-watermarked **SYNTHETIC** browser preview is available, labelled "not a model, not a probability".

Schema (TypeScript `M3Paths` in `web/src/lib/contract.ts`):

```jsonc
{
  "contract_version": "1.0.0",
  "label": "…engine label…",
  "provenance": "CONDITIONAL",
  "months": ["2026-01", "…", "2036-12"],
  "sampling_note": "Defensible source of every sampling distribution (AGENTS.md M3 rules)",
  "scenarios": [{
    "scenario": "No events", "basis": "Owned" | "Rental",
    "n_paths": 10000, "seed": 7,
    "sample_paths": [[/* EUR per subscriber-month, one value per month */]],   // ≤ ~2000 paths, for rendering
    "quantiles": { "p10": [], "p50": [], "p90": [] },                         // over ALL n_paths
    "threshold_share": { "EUR 5": [], "EUR 10": [], "EUR 20": [], "EUR 100": [] } // share feasible per month
  }]
}
```

To publish it:
1. write the file to `web/public/data/m3_paths.json`;
2. set `meta.files["m3_paths.json"]` to a description string, and `meta.milestones.M3` to its status.

Bump to contract 1.1.0. Wiring the lab panel to real data is a small frontend change, and the synthetic preview
then stays available only behind its toggle.

### 2. Verified geography (`geo_reference`, currently v0, frontend-curated)
`web/src/content/geo.ts` holds about 50 **city-level** nodes. Each has `verification: "pending"` and
`source: null`, and the UI badges all of them UNVERIFIED. No node carries capacity, MW or wafer figures. Needed:
- a dated primary source per node: `{ source_url, accessed, verification: "verified" }`; and
- optionally, capacity fields as OBSERVED parameters with unit, date and source.

Routes are ILLUSTRATIVE because **the M2.2 engine is not spatial**: it applies each channel to one global supply
chain. If the engine gains regional channels, export them per region so the map can colour countries from model
output rather than from illustrative assignments.

### 3. Continuous parameter surfaces (optional)
The lab deliberately has no sliders for hardware price, energy price, GPU life or demand. Those enter the engine
non-linearly, and the browser must not approximate them. If wanted, export a pre-computed grid in the
`sensitivity.json` style, i.e. rows of `(parameter, value) → per-month eur_per_basket and capacity`. The browser
then interpolates only between engine-computed points.

### 4. Commodity tiers
The €5, €10, €20 and €100 thresholds are illustrative, not Spotify prices. The engine exports EUR 5, 10 and 20.
The €100 tier is computed in the browser with the same identity at default assumptions. Adding `EUR 100` to the
engine's `thresholds_eur` would let the integrity check cover it too.
