# TOKEN-FLOOR · Frontend data contract (v2.2.0)

The interface between the quantitative engine and the public website in `web/`. The frontend never imports
`src/token_floor` and never runs a simulation. It reads static JSON produced by one read-only exporter.

```
data/processed/{m2,m2_1,m2_2,m2_3} + config/m2_2_events.json      exports/v2 (M3, QUANT_DATA_CONTRACT.md 2.0.0)
        │  python web/scripts/export_frontend_data.py [--m3 …/exports/v2]   (stdlib only, read-only)
        │                                          └─ web/scripts/m3_bridge.py
        ▼
web/public/data/{meta,history,scenarios,life,market,sensitivity,m3_paths,m3_ensemble,engine}.json
        │  fetch() at runtime, cached per session (web/src/lib/data.ts); m3_ensemble only when its block nears the viewport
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
  minor bump. `contract.ts` must change in the same commit. The M3 files (`m3_paths`, `m3_ensemble`) are checked
  by major only: `web/src/lib/data.ts` accepts any `2.x` (e.g. the planned additive `2.1.0`) and refuses another
  major with an explicit "missing" state, never silent zeros.

## Regeneration

```bash
python web/scripts/export_frontend_data.py      # from the repo root, or `npm run data` inside web/
python web/scripts/export_frontend_data.py --m3 ../token-floor/.worktrees/quant-m3-codex/exports/v2   # refresh M3
```

Without `--m3` (and with no `exports/v2` in this tree) the committed `m3_paths.json` and `m3_ensemble.json` are kept unchanged.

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

Current keys: `history.json`, `scenarios.json`, `life.json`, `market.json`, `sensitivity.json`, `m3_paths.json`, `m3_ensemble.json`, `engine.json` (2.1.0), `engine_points.json` (2.2.0), `engine_sd.json` (2.2.0).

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

### M3 files (contract 2.0.0, CONDITIONAL)
Both files are produced by `web/scripts/m3_bridge.py` (the source of truth for their shape) from the quantitative
exports `exports/v2` (QUANT_DATA_CONTRACT.md 2.0.0, model 3.1.0). The bridge never imports the engine. Before
writing, it aborts if any of these fails:
1. every statistic in `trajectories.json` (n, min, p05, p50, p95, max, mean per case, year and metric) recomputes
   from `paths.json` with draw multiplicities (10,164 checks at engine `99b7397`);
2. every ensemble grid share (three threshold measures × four plans, overall and by pricing regime) and every fee
   min / median / max in `ensemble_summary` recomputes from `ensemble_paths` + `ensemble_physical` (3,432 checks);
3. the ensemble's default setting reproduces the default-setting panel paths;
4. the M2 inputs M3 was built on (SHA-256 in `metadata.json`) are byte-identical to this repo's files (9 files);
5. identifiers resolve and the grid is complete (settings × analogues = grid points).

**Price level.** Money is real EUR at 2026 prices (euro-area HICP deflator), net of VAT. Fields named `…nominal…`
apply the ASSUMED HICP path: `nominal = real × (1 + hicp_for_nominal)^((12 × (year − 2026) + 11) / 12)`.
Years are December snapshots; threshold histories keep monthly resolution.

#### `m3_paths.json`: the default setting (TypeScript `M3Paths`)

```jsonc
{
  "contract_version": "2.0.0", "provenance": "CONDITIONAL", "label", "sampling_note", "snapshot", "price_level",
  "source": { "commit", "uncommitted_changes", "baseline_commit", "model_version": "3.1.0", "mode": "exact", "seed",
              "library_size": 14, "deflator", "price_level", "historical_predictive_validation": "INCONCLUSIVE",
              "shared_inputs_verified": [], "statistics_recomputed", "ensemble_checks" },
  "years": [2026, …, 2036],
  "default_setting": { "pricing_regime": "sticky", "anchor_indexation": "nominal_sticky", "hicp": 0.02,
                       "resale": "discount", "resale_discount": 0, … },
  "limitations": [],
  "scenarios": [{ "id", "label", "annual_speed_gain", "pass_through", "scarcity_surcharge", "events", "capital_rate" }],
  "tiers": [{ "id", "label", "anchor", "human_sessions", "agent_jobs", "overhead", "margin", "wtp_ceiling", "subscribers" }],
  "events": [{ …, "impacts": { "Owned|mainstream": { "sustainable", "commercial", "capacity": [/* per year */] } } }],
  "impacts_scenario": "balanced",
  "cases": [{                                                  // 3 scenarios × 2 bases × 2 tiers = 12
    "scenario_id", "basis", "tier_id", "requested_baskets", "default_setting_id",
    "windows": [2001, …, 2014], "draws": [1, …],              // one historical electricity analogue per row
    "series": { "sustainable" | "commercial" | "commercial_nominal" | "unit_cost" | "capacity" | "capacity_share"
                | "resale_shortfall": [[/* per year */]] },  // [window][year]
    "full_service": [[true, …]],
    "stats": { "<metric>": { "min", "p05", "p50", "p95", "max", "mean": [/* per year */] } },
    "cost_proximity": { "10" | "20" | "30": [] }, "cost_proximity_unknown": [],
    "not_full_service": [],                                   // analogues short of capacity; NOT the same as unknown
    "thresholds": [{ "measure": "cost_feasible" | "commercial_feasible" | "commercial_feasible_nominal", "fee_eur",
                     "histories": [{ "first_reached", "last_infeasible", "infeasible_spells",
                                     "feasible_every_month_from", "unknown_months", "draws" }] }],
    "break_even_overhead": { "first_month", "min_eur": { "5" | "10" | "20" | "100": [/* per month */] }, "max_eur",
                             "capacity_short_draws": [] }
  }],
  "sampler_check": [{ "scenario_id", "basis", "tier_id", "year", "metric", "n", "seed", "estimate",
                      "exact_finite_mean", "library_size", "absolute_error" }],
  "sampler_check_label": "Sampler sanity check, not validation evidence",
  "sensitivity": [{ "scenario_id", "basis", "tier_id", "year", "parameter", "assumed_value", "control",
                    "baseline", "adjusted",                   // unit_cost / sustainable / commercial (+ nominal) EUR
                    "baseline_thresholds", "adjusted_thresholds" }]   // measure → fee → { first_reached, last_infeasible }
}
```

#### `m3_ensemble.json`: the exhaustive scenario ensemble (TypeScript `M3Ensemble`, ~2.5 MB, loaded lazily)

```jsonc
{
  "contract_version": "2.0.0", "provenance": "CONDITIONAL", "label", "source", "years", "snapshot", "price_level",
  "design": { "design", "enumeration": "exhaustive", "sampling": null, "settings_per_case": 96, "analogues": 14,
              "cases": 12, "grid_points_per_case": 1344, "grid_points_total": 16128,
              "dimensions": { "pricing": [8 ids], "resale": ["d0", "d10", "d50", "market"],
                              "overhead_multiplier": [0.5, 1, 2] },
              "share_semantics": "share of the declared grid; depends on grid design; not a probability" },
  "dimensions": ["pricing_id", "pricing_regime", "anchor_indexation", "hicp", "hicp_for_nominal",
                 "contestable_markup", "resale_id", "resale", "resale_discount", "overhead_multiplier", "overhead_eur"],
  "nominal_rule": "nominal = real x (1 + hicp_for_nominal)^((12*(year-2026)+11)/12)",
  "cases": [{
    "scenario_id", "basis", "tier_id", "default_setting_id",
    "physical": { "2001": { "unit_cost": [], "capacity": [], "requested" }, … },   // per analogue start year
    "settings": [{                                            // 96 per case
      "id", <the dimensions above>,
      "windows": [[2001], [2002], …],                         // groups of analogues with identical paths
                                                              // (Rental: one group of 14, since quotes include power)
      "sustainable": [[/* per year */]], "commercial": [[]],  // [group][year], real EUR
      "thresholds": { "<measure>": { "5" | "10" | "20" | "100": [[first_reached, last_infeasible, analogues]] } },
      "spell_free": { "<measure>": { "<fee>": true } }
    }],
    "summary": [{ "year", "grid_points", "share_cost_feasible", "share_commercial_feasible",
                  "share_commercial_feasible_nominal", "by_pricing_regime": { "sticky" | "contestable_low_tier":
                  { "n", "commercial_feasible": {} } }, "sustainable_fee_eur": { "min", "p50", "max" },
                  "commercial_fee_eur": { "min", "p50", "max" } }]
  }]
}
```

Pricing dimension: five sticky-anchor rules (real constant; nominal at HICP 2% / 3%; step reset at HICP 2% / 3%)
and three contestable-entrant rules (cost + 20% / 50% / 100%). The contestable entrant is a cost-plus rule for an
ASSUMED entrant, not market evidence; anchor indexation and HICP are not crossed with it.

Reading rules the site follows:
- the band is the min–max **range across the declared grid** (or across analogues in the panel), never a
  probability interval; the median is the median over grid points, each setting × analogue counted once;
- distinct trajectories: grid points whose December values agree to €0.001 are one trajectory, drawn once with
  opacity ∝ √(number of grid points); the weights sum to the case's grid points (e.g. Balanced · Owned · Mainstream:
  126 distinct sustainable / 139 posted of 1,344; Rental 9; Scarcity · Rental 3). The UI prints "N distinct
  trajectories" and a note, built from the data, naming the dimensions that never move the selected metric;
- a "grid point" is setting × analogue (16,128 in total); it is never called a "path";
- "share of the declared grid" is a count over grid points; it changes if the grid changes and is never called a
  probability or likelihood. The browser's "feasible in Dec 2036" share (first reached, and last infeasible month
  before the final month) reproduces `summary[-1].share_*` exactly for all 12 cases unfiltered;
- thresholds are non-monotone (first reached, spells, "not by Dec 2036"); months short of capacity are "not full
  service", distinct from "unknown";
- the default setting is marked wherever the ensemble is shown, because it reproduces `m3_paths.json`.

### `engine.json`: engine manifest, grid variance decomposition, frontier sweep (TypeScript `Engine`, ~340 KB, `/engine/` only)

Added in frontend contract 2.1.0 (additive). Produced by `m3_bridge.build_engine` from the quant contract 2.1 datasets
`engine_manifest`, `variance_decomposition` and `frontier_sweep` (exports/v2, engine `9800c4a`, model 3.2.0). Written
only when all three exist; otherwise an existing `engine.json` is kept and `meta.files["engine.json"]` stays set.
`data.ts` accepts `contract_version` 2.x. The bridge aborts before writing unless (299 checks at `9800c4a`):
1. every module status is in {IMPLEMENTED, PARTIAL, PLANNED, REJECTED}, ids are unique, every REJECTED module has a
   `rejection_reason`, and no data-flow edge touches a rejected module; every roadmap module exists;
2. every `decomposed` row's main + two-way + higher-order shares sum to 1 (± 1e-4) and its variances to
   `total_variance`; `zero_variance` rows have total 0 and null shares; pooled rows carry the "#42" caveat label;
   factor levels are identical within a scope;
3. every frontier share equals `n_feasible / n_points`; active ∪ inert dimensions = the six swept dimensions; each
   pair has `bins_per_pair` bins on the uniform partition of x's range whose counts sum to the sweep; feasible
   y-extents lie inside the swept range (null exactly when a bin has no feasible point); boundary gaps < 1e-3;
   minimal boxes lie inside the swept ranges;
4. each tier has a single requested-basket count (for the "Mainstream (2 baskets)" control labels); every overhead
   level id parses to a multiplier declared in `metadata.ensemble.dimensions.overhead_multiplier`.

```jsonc
{
  "contract_version": "2.2.0", "provenance": "MIXED",   // quant envelope version (2.1.0 before the 2.2 export)
  "source": { "commit", "uncommitted_changes", "model_version", "integrity_checks", "datasets": [] },
  "scenarios": [{ "id", "label" }], "tiers": [{ "id", "label", "requested_baskets", "overhead_eur" }],
  "manifest": {
    "classification", "limitations",
    "modules": [/* engine_manifest rows verbatim: id, name, status, summary, inputs, outputs, equations,
                  source_files, commits, commit_note, data_files, tests, specified_in, rejection_reason, limitations */],
    "edges": [{ "from", "to", "evidence": ["<the input strings that justify it>"], "rules": ["named module" | "file"] }],
    "unresolved_references": [],          // inputs that mention M2/M3 but resolve to no module: no edge is drawn
    "edge_rule",                          // text shown on the page
    "roadmap": [{ "stage": "M3" | "M3.1" | "M4a" | "M5 ABM", "modules": [] }], "roadmap_source"
  },
  "decomposition": {
    "classification", "limitations", "semantics",
    "labels": { "pooled" | "sticky" | "contestable": "<verbatim label>" },
    "factors": { "<scope>": [["<factor>", ["<level>", …]], …] },   // sticky: anchor_path_variant; contestable: contestable_markup
    "overhead_levels": { "oh0.5": 0.5, "oh1": 1, "oh2": 2 },       // level id → declared multiplier of the tier overhead (checked against metadata.ensemble)
    "outcomes": [],
    "rows": [{                            // 216 = 12 cases × 3 scopes × 6 outcomes
      "scenario_id", "basis", "tier_id", "scope", "outcome", "kind", "unit", "measure", "fee_eur", "n_points",
      "n_missing", "status", "mean", "total_variance",
      "main": [/* share per factor, aligned with factors[scope]; null when undefined */],
      "pairs": [[a, b, share]],           // two-way terms by factor index
      "higher_order",                     // three- and four-way share
      "level_means": [[/* per level */] | null]   // window omitted (null): 14 analogues shown by share only
    }]
  },
  "frontier": {
    "classification", "limitations", "label": "share of the swept space, uniform design measure; not a probability",
    "design": { "sequence", "n_points": 1024, "tier_id", "thresholds_eur", "deadlines", "measures", "bins_per_pair",
                "boundary_points_per_set", "bisection_steps", "dimensions": [{ "id", "low", "high", "unit",
                "classification" }], "pricing_regime", "electricity", "share_semantics" },
    "rows": [{                            // 72 = 3 scenarios × 2 bases × 2 measures × €5/€10 × 3 deadlines
      "scenario_id", "basis", "tier_id", "measure", "fee_eur", "deadline", "n_points", "n_feasible", "share",
      "unknown_months", "active": [], "inert": [], "box": { "<dim>": [lo, hi] } | null,
      "pairs": [{ "x", "y", "bins": [[n_points, n_feasible, y_min_feasible, y_max_feasible]] }],  // bin i = i-th equal slice of x
      "boundary": [{ "f": { "<dim>": v }, "i": { "<dim>": v }, "gap" }]                         // feasible / infeasible side
    }]
  }
}
```

Reading rules: an edge exists only when a module's manifest `inputs` name another module ("M2 engine", "M2.2
simulator", "M2.2 events", "M3 engine") or one of its files; the roadmap is milestone order, never data flow.
Decomposition shares are a "share of the variance of the declared grid; describes the grid design, not uncertainty
in the world", never probabilities; lead with sticky and contestable, label pooled with the #42 caveat. Frontier
shares are a "share of the swept space, uniform design measure; not a probability". The pair table holds only 1-D
bins of x with the feasible y-extent; no 2-D cell counts exist in the export and none are drawn. Values are
rounded to 6 significant digits (5 for level means and y-extents).

### `engine_points.json`: point-level replay of the Sobol sweep (TypeScript `EnginePoints`, ~120 KB, lazy)

Added in frontend contract 2.2.0 (additive). Produced by `m3_bridge.build_engine_points` from quant `frontier_points`
(contract 2.2) after `engine.json`, only when that dataset exists. Loaded by `/engine/` §03 when it nears the viewport.

```jsonc
{
  "contract_version": "2.2.0", "provenance": "CONDITIONAL",
  "source": { "commit", "uncommitted_changes", "model_version", "integrity_checks",
              "datasets": ["frontier_points.json", "frontier_sweep.json"] },
  "label": "deterministic Sobol sweep order, not random draws; share of the swept space, not a probability",
  "limitations": [], "note": "Coordinates rounded to 4 significant digits …",
  "dimensions": ["overhead_eur", "resale_discount", "contestable_markup", "capital_rate_real", "energy_multiplier", "workload_scale"],
  "points": [[…6 numbers…] × 1024],            // engine order (Gray-code Sobol, point 0 = origin), natural units
  "sets": [{                                    // 24 = 3 scenarios × 2 bases × 2 measures × €5/€10 (mainstream)
    "scenario_id", "basis", "tier_id", "measure", "fee_eur",
    "feasible": { "2030-12": "0101…", "2033-12": "…", "2036-12": "…" },   // 1 = first reached at or before the deadline
    "n_feasible": { "<deadline>": n }
  }]
}
```

Integrity checks (blocking; 541 at the current export): the design's dimensions equal
`metadata.frontier_sweep.dimensions` in order and every point lies in the swept ranges; each 0/1 string has 1,024
characters and agrees bit by bit with `first_reached_month_index ≤ deadline`; per set and deadline, the count of 1s =
the set's `n_feasible` = `frontier_sweep.n_feasible`; every `frontier_sweep` row is matched exactly once; for every
pair, slice counts, feasible counts and feasible y range recomputed from the exported coordinates equal the
`frontier_sweep` bins (unit coordinates recovered on the 1/1024 Sobol lattice, binned exactly as the engine does).
`first_reached_month_index` is checked but not shipped.

### `engine_sd.json`: M4a investment loop (TypeScript `EngineSd`, ~36 KB, lazy, `/engine/` §04 only)

Added in frontend contract 2.2.0 (additive). Produced by `m3_bridge.build_engine_sd` from `sd_capex_validation`,
`sd_paths` and `sd_regimes` (quant contract 2.2). **Family routing:** from 2.2 every quant envelope carries `family`;
`_read(folder, name, family="m3")` refuses a dataset of another family, so M3 builders never read `m4a_sd` datasets
and the SD builder reads only `m4a_sd` (all three must share one SD `model_version`, `4a.*`).

```jsonc
{
  "contract_version": "2.2.0", "family": "m4a_sd", "model_version": "4a.1.0",
  "source": { "commit", "uncommitted_changes", "integrity_checks", "datasets": [] },
  "status": { "m4a_system_dynamics": "PARTIAL", "threshold_regimes": "IMPLEMENTED" },   // from engine_manifest
  "validation": {
    "label": "pattern check, not empirical validation of 2026-2036 outcomes", "classification", "limitations": [],
    "cutoff_quarter": "2024Q4", "cutoff_filed": "2025-03-31", "n_calibration": 24, "n_holdout": 7,
    "fitted_growth", "calibration_mape", "holdout": { "sd" | "persistence" | "trend": { "mape", "mean_log_error", "rmse_usd" } },
    "direction_agreement", "baseline_direction_agreement", "c3_note", "trend_growth", "growth_path",
    "criteria": { "C1_…", "C2_…", "C3_…" }, "verdict": "FAIL", "tickers": ["AMZN", "GOOGL", "META", "MSFT", "ORCL"],
    "quarters": [[quarter, split, observed_usd, sd_usd, persistence_usd|null, trend_usd|null, filed_max, [per filer]]],  // 31
    "alternatives": [{ "id", "label", "supply_line_form", "growth_source", "mape", "rmse_usd", "direction", "sd_usd": [7] }],
    "identification": [{ "parameter", "unit", "range", "default", "sse_spread", "status", "holdout_mape": [min, max] }],
    "observed_source"
  },
  "paths": { "classification", "limitations": [], "units", "observed_calendar_2025_usd", "sensitivity_runs",
    "runs": [{                         // 20 default runs: slow / steady / fast / pause / bust × life 3-6
      "run_id", "scenario", "label", "life", "demand_growth", "z0", "target_utilization",
      "orders_q": [44],                // nominal USD per calendar quarter 2026Q1..2036Q4 (sum of monthly orders), undeflated
      "orders_2036", "overlay_2026": [[quarter, observed_usd, run_usd, gap_fraction]], "z_over_target_24m",
      "spells": [[regime, start YYYY-MM, end YYYY-MM, months]], "months_in_regime": { "glut", "balanced", "shortage" }, "switches"
    }] },
  "regimes": { "classification", "limitations": [], "rule": { "variable", "glut_enter", "glut_exit", "shortage_exit",
               "shortage_enter", "rental_multiplier", "allowance_pressure", "semantics" } }
}
```

Integrity checks (blocking; 77 at 749b312): the five filers sum to every observed quarter; calibration quarters are
≤ the cutoff quarter and filed ≤ the cutoff date, hold-out quarters after it, counts as declared; hold-out MAPE of the
SD run, persistence and trend, the calibration MAPE and each alternative's MAPE recomputed from the quarter rows;
C1–C3 and the verdict re-derived; every alternative label contains "not a test"; per run (all 36): status ok, 132
months, quarterly orders reproduce `overlay_2026` and its gap fractions, the last 12 months reproduce `orders_2036`,
the 2025 observed total reproduces the panel, stock residuals < 0.05; regimes: one rule for all runs with
glut_enter < glut_exit < shortage_exit < shortage_enter, spells contiguous over 2026-01..2036-12, month counts =
`months_in_regime` = the monthly regime series, and every switch crosses its threshold on perceived pressure. The 16
sensitivity runs are checked but not shipped.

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
