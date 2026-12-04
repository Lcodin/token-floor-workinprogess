/**
 * Frontend data contract v2.0.0 (mirrors FRONTEND_DATA_CONTRACT.md and web/scripts/export_frontend_data.py).
 * Every number on the site comes from one of these files or is explicitly labelled ILLUSTRATIVE / SYNTHETIC.
 * Missing values are `null`, never zero.
 */

export type Provenance =
  | "OBSERVED"
  | "ESTIMATED"
  | "ASSUMED"
  | "CONDITIONAL"
  | "ILLUSTRATIVE"
  | "SYNTHETIC"
  | "INCONCLUSIVE"
  | "UNVERIFIED";

export interface Meta {
  contract_version: string;
  generated_at: string;
  source_commit: string | null;
  milestones: Record<string, string>;
  files: Record<string, string | null>;
}

export interface PriceRow {
  id: string;
  provider: string;
  product: string;
  tier: string;
  region: string;
  date: string;
  amount: number | null;
  currency: "USD" | "EUR" | string;
  frequency: string;
  price_basis: string;
  tax: string | null;
  source: string | null;
  provenance: "OBSERVED";
}

export interface ErrorStats {
  targets: number;
  mae_native_currency: number | null;
  mean_signed_error_native_currency: number | null;
  mean_absolute_log_error: number | null;
}

export interface History {
  label: string;
  prices: PriceRow[];
  allowances: Record<string, Record<string, Array<Record<string, unknown>>>>;
  validation: {
    period: { from: string; through: string };
    coverage: Record<string, number>;
    by_currency: Record<string, { list_price_rows: number; persistence: ErrorStats; log_linear_trend: ErrorStats; observed_changes: number }>;
    verdict: "PASS" | "FAIL" | "INCONCLUSIVE";
    reasons: string[];
  };
}

export interface ReachSummary {
  first_reached: string;
  last_infeasible_month: string | null;
  infeasible_spells_after_first_reached: Array<[string, string]> | string[];
  feasible_every_month_from: string;
}

export interface ScenarioSeries {
  basis: "Owned" | "Rental";
  efficiency: string;
  scenario: string;
  eur_per_basket: Array<number | null>;
  capacity_baskets_per_subscriber: Array<number | null>;
  regime_fee_eur: Record<string, Array<number | null>>;
  clipped_months: Record<string, string>;
  engine_thresholds: Record<string, ReachSummary>;
}

export interface EventDef {
  name: string;
  start_month: number;
  severity: Record<string, number>;
  ramp_months?: number;
  duration_months?: number;
  recovery_months?: number;
  persistence?: number;
}

export interface Scenarios {
  label: string;
  scenario_note: string;
  basis_note: string;
  regime_fee_note: string;
  provenance: "CONDITIONAL";
  months: string[];
  thresholds_eur: number[];
  identity: {
    formula: string;
    load_baskets_per_subscriber_month: number;
    overhead_eur: number;
    margin: number;
    eur_per_usd: number;
    provenance: "ASSUMED";
  };
  efficiency_cases: Record<string, { basis: string; annual_speed_gain: number; provenance: string }>;
  capital_rate_scenarios: Record<string, number | string>;
  events: Record<string, EventDef[]>;
  regimes: string[];
  series: ScenarioSeries[];
}

export interface LifeRow {
  basis: "Owned" | "Rental";
  life_years: number;
  capital_rate_per_year: number;
  annual_speed_gain: number;
  initial_eur_per_basket: number | null;
  initial_required_eur_per_subscriber_month: number | null;
  final_required_eur_per_subscriber_month: number | null;
  min_required_eur_per_subscriber_month: number | null;
  max_required_eur_per_subscriber_month: number | null;
  initial_capacity_baskets_per_subscriber_month: number | null;
  cost_feasible_by_fee_eur: Record<string, { first_reached: number | null; feasible_every_month_from: number | null }>;
}

export interface Life {
  scope: string;
  horizon: [string, string];
  threshold_units: string;
  assumptions: Record<string, unknown>;
  provenance: "CONDITIONAL";
  rows: LifeRow[];
}

export interface MarketRow {
  scenario: string;
  regime: string;
  sustainable: number | null;
  marginal: number | null;
  clearing: number | null;
  equilibrium: number | null;
  premium: number | null;
  capacity: number | null;
  served: number | null;
  spare: number | null;
  rationed: number | null;
}

export interface Market {
  label: string;
  provenance: "CONDITIONAL";
  rows: MarketRow[];
}

export interface SensitivityRow {
  basis: "Owned" | "Rental";
  parameter: string;
  value: number | null;
  provenance: string;
  fee_eur: number;
  first_reached: string | null;
  feasible_every_month_from: string | null;
}

export interface Sensitivity {
  label: string;
  provenance: "CONDITIONAL";
  rows: SensitivityRow[];
}

/* ================================================================================================ M3 (contract 2.0.0)
 * Reshaped from the quantitative exports (exports/v2) by web/scripts/m3_bridge.py, the source of truth for these
 * shapes. Money is real EUR at 2026 prices (euro-area HICP), net of VAT, unless a field says nominal. Years are
 * December snapshots; thresholds keep monthly resolution. Shares are shares of a declared grid, never probabilities.
 */
export type M3Metric = "sustainable" | "commercial" | "commercial_nominal" | "unit_cost" | "capacity" | "capacity_share" | "resale_shortfall";
export type M3Stat = "min" | "p05" | "p50" | "p95" | "max" | "mean";
export type M3Measure = "cost_feasible" | "commercial_feasible" | "commercial_feasible_nominal";
export type M3FeeKey = "5" | "10" | "20" | "100";

export interface M3History {
  first_reached: string | null;
  last_infeasible: string | null;
  infeasible_spells: Array<[string, string]> | null;
  feasible_every_month_from: string | null;
  unknown_months: string[];
  draws: number;
}

export interface M3Case {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  requested_baskets: number;
  default_setting_id: string;
  windows: Array<number | null>; // EIA source start year of each replayed electricity analogue
  draws: number[];
  series: Record<M3Metric, Array<Array<number | null>>>; // [window][year]
  full_service: Array<Array<boolean | null>>;
  stats: Record<M3Metric, Record<M3Stat, Array<number | null>>>; // [stat][year]
  cost_proximity: Record<"10" | "20" | "30", number[]>; // windows with posted fee within x% above cost, per year
  cost_proximity_unknown: number[];
  /** analogues whose capacity is below the requested basket in that December; distinct from "unknown" */
  not_full_service: number[];
  thresholds: Array<{ measure: M3Measure; fee_eur: number; histories: M3History[] }>;
  break_even_overhead: {
    first_month: string;
    min_eur: Record<M3FeeKey, Array<number | null>>; // per month
    max_eur: Record<M3FeeKey, Array<number | null>>;
    capacity_short_draws: number[];
  } | null;
}

export interface M3Event {
  id: string;
  label: string;
  start_month: number;
  ramp_months: number;
  duration_months: number | null;
  recovery_months: number;
  persistence: number;
  severity: Record<string, number>;
  mechanism: string[];
  /** key "Owned|mainstream": same-window paired deltas per year (adjusted − baseline), impacts_scenario */
  impacts: Record<string, Record<"sustainable" | "commercial" | "capacity", Array<number | null>>>;
}

export interface M3Source {
  commit: string | null;
  uncommitted_changes: boolean;
  baseline_commit: string;
  model_version: string;
  mode: "exact" | "sampled";
  seed: number;
  library_size: number;
  deflator: string | null;
  price_level: string;
  historical_predictive_validation: "PASS" | "FAIL" | "INCONCLUSIVE";
  shared_inputs_verified: string[];
  statistics_recomputed: number;
  ensemble_checks: number;
}

interface M3Common {
  contract_version: string;
  provenance: "CONDITIONAL";
  source: M3Source;
  years: number[];
  snapshot: string;
  price_level: string;
  label: string;
}

export interface M3Scenario {
  id: string;
  label: string;
  annual_speed_gain: number;
  pass_through: number;
  scarcity_surcharge: number;
  events: string[];
  capital_rate: number | null; // ASSUMED cost of capital of the scenario's structural settings
}

export interface M3Tier {
  id: string;
  label: string;
  anchor: number;
  human_sessions: number;
  agent_jobs: number;
  overhead: number;
  margin: number;
  wtp_ceiling: number;
  subscribers: number | null;
}

export type M3ThresholdPair = { first_reached: string | null; last_infeasible: string | null };

export interface M3SensitivityRow {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  year: number;
  parameter: string;
  assumed_value: number | string;
  control: string;
  baseline: Record<string, number | null>;
  adjusted: Record<string, number | null>;
  baseline_thresholds: Record<string, Record<string, M3ThresholdPair>>;
  adjusted_thresholds: Record<string, Record<string, M3ThresholdPair>>;
}

export interface M3SamplerRow {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  year: number;
  metric: string;
  n: number;
  seed: number;
  estimate: number;
  exact_finite_mean: number;
  library_size: number;
  absolute_error: number;
}

/** m3_paths.json: the default setting, 14 enumerated electricity analogues per case. */
export interface M3Paths extends M3Common {
  sampling_note: string;
  default_setting: Record<string, string | number | null>;
  limitations: string[];
  scenarios: M3Scenario[];
  tiers: M3Tier[];
  events: M3Event[];
  impacts_scenario: string;
  cases: M3Case[];
  sampler_check: M3SamplerRow[];
  sampler_check_label: string;
  sensitivity: M3SensitivityRow[];
}

/** [first_reached, last_infeasible, number of analogues sharing this monthly history] */
export type M3EnsembleHistory = [string | null, string | null, number];

export interface M3Setting {
  id: string;
  pricing_id: string;
  pricing_regime: string; // "sticky" | "contestable_low_tier"
  anchor_indexation: string | null; // nominal_sticky | real_constant | step_reset; null for contestable pricing
  hicp: number | null;
  hicp_for_nominal: number | null;
  contestable_markup: number | null;
  resale_id: string;
  resale: string; // "discount" | "market"
  resale_discount: number | null;
  overhead_multiplier: number;
  overhead_eur: number;
  /** groups of analogue start years with identical paths; group k aligns with sustainable[k] and commercial[k] */
  windows: number[][];
  sustainable: number[][]; // [group][year], real EUR
  commercial: number[][]; // [group][year], real EUR
  thresholds: Record<M3Measure, Record<M3FeeKey, M3EnsembleHistory[]>>;
  spell_free: Record<M3Measure, Record<M3FeeKey, boolean>> | null;
}

export interface M3EnsembleSummary {
  year: number;
  grid_points: number;
  share_cost_feasible: Record<M3FeeKey, number>;
  share_commercial_feasible: Record<M3FeeKey, number>;
  share_commercial_feasible_nominal: Record<M3FeeKey, number>;
  by_pricing_regime: Record<string, { n: number; commercial_feasible: Record<M3FeeKey, number> }>;
  sustainable_fee_eur: { min: number; p50: number; max: number };
  commercial_fee_eur: { min: number; p50: number; max: number };
}

export interface M3EnsembleCase {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  default_setting_id: string;
  physical: Record<string, { unit_cost: number[]; capacity: number[]; requested: number }>; // by analogue start year
  settings: M3Setting[];
  summary: M3EnsembleSummary[];
}

/** m3_ensemble.json: exhaustive, deterministic enumeration of every declared setting × analogue (~2.5 MB, lazy). */
export interface M3Ensemble extends M3Common {
  design: {
    design: string;
    enumeration: string;
    sampling: string | null;
    settings_per_case: number;
    analogues: number;
    cases: number;
    grid_points_per_case: number;
    grid_points_total: number;
    dimensions: Record<string, Array<string | number>>;
    share_semantics: string;
  };
  dimensions: string[];
  nominal_rule: string;
  cases: M3EnsembleCase[];
}


/* ============================================================================================ engine.json (2.1) */
export type ModuleStatus = "IMPLEMENTED" | "PARTIAL" | "PLANNED" | "REJECTED";

/** One row of the quant engine_manifest, copied verbatim. Unspecified fields are null (PLANNED / REJECTED). */
export interface EngineModule {
  id: string;
  name: string;
  status: ModuleStatus;
  summary: string;
  inputs: string[] | null;
  outputs: string[] | null;
  equations: string[] | null;
  source_files: string[];
  commits: string[];
  commit_note: string | null;
  data_files: string[];
  tests: string[];
  specified_in: string | null;
  rejection_reason: string | null;
  limitations: string[];
}

/** A data-flow edge derived by the bridge from the manifest only; `evidence` holds the input strings that justify it. */
export interface EngineEdge {
  from: string;
  to: string;
  evidence: string[];
  rules: Array<"named module" | "file">;
}

export type DecompScope = "sticky" | "contestable" | "pooled";

export interface DecompRow {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  scope: DecompScope;
  outcome: string;
  kind: string; // "numeric" | "indicator_reached_by_2036_12"
  unit: string;
  measure: string | null;
  fee_eur: number | null;
  n_points: number;
  n_missing: number;
  status: "decomposed" | "zero_variance" | "undefined_missing_values";
  mean: number | null;
  total_variance: number | null;
  /** main-effect share per factor, aligned with decomposition.factors[scope]; null when undefined (zero variance) */
  main: Array<number | null>;
  /** two-way interactions: [factor index a, factor index b, share] */
  pairs: Array<[number, number, number | null]>;
  higher_order: number | null;
  /** mean of the outcome at each level of each factor (window omitted: null) */
  level_means: Array<number[] | null> | null;
}

export interface FrontierDimension {
  id: string;
  low: number;
  high: number;
  unit: string;
  classification: string;
}

export interface FrontierPair {
  x: string;
  y: string;
  /** one entry per equal slice of x's swept range: [n_points, n_feasible, y_min_feasible, y_max_feasible] */
  bins: Array<[number, number, number | null, number | null]>;
}

export interface FrontierRow {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  measure: "cost_feasible" | "commercial_feasible";
  fee_eur: number;
  deadline: string;
  n_points: number;
  n_feasible: number;
  share: number;
  unknown_months: number;
  active: string[];
  inert: string[];
  box: Record<string, [number, number]> | null;
  pairs: FrontierPair[];
  boundary: Array<{ f: Record<string, number>; i: Record<string, number>; gap: number }>;
}

export interface Engine {
  contract_version: string;
  provenance: "MIXED";
  source: { commit: string | null; uncommitted_changes: boolean; model_version: string; integrity_checks: number; datasets: string[] };
  scenarios: Array<{ id: string; label: string }>;
  tiers: Array<{ id: string; label: string; requested_baskets: number; overhead_eur: number | null }>;
  manifest: {
    classification: string;
    limitations: string[];
    modules: EngineModule[];
    edges: EngineEdge[];
    unresolved_references: string[];
    edge_rule: string;
    roadmap: Array<{ stage: string; modules: string[] }>;
    roadmap_source: string;
  };
  decomposition: {
    classification: string;
    limitations: string[];
    semantics: string | null;
    labels: Record<DecompScope, string>;
    factors: Record<DecompScope, Array<[string, string[]]>>;
    /** overhead level id ("oh0.5") → declared multiplier of the tier's overhead */
    overhead_levels: Record<string, number>;
    outcomes: string[] | null;
    rows: DecompRow[];
  };
  frontier: {
    classification: string;
    limitations: string[];
    label: string;
    design: {
      sequence: string;
      n_points: number;
      tier_id: string;
      thresholds_eur: number[];
      deadlines: string[];
      measures: string[];
      bins_per_pair: number;
      boundary_points_per_set: number;
      bisection_steps: number;
      dimensions: FrontierDimension[];
      pricing_regime: string;
      electricity: string;
      share_semantics: string;
    };
    rows: FrontierRow[];
  };
}

/** engine_points.json (lazy, /engine/ §03 only): point-level replay of the Sobol frontier sweep (quant contract 2.2). */
export interface EnginePointSet {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  measure: "cost_feasible" | "commercial_feasible";
  fee_eur: number;
  /** deadline ("2030-12") → 0/1 string in point order: "1" = first reached at or before the deadline */
  feasible: Record<string, string>;
  n_feasible: Record<string, number>;
}
export interface EnginePoints {
  contract_version: string;
  provenance: string;
  source: { commit: string | null; uncommitted_changes: boolean; model_version: string; integrity_checks: number; datasets: string[] };
  /** "deterministic Sobol sweep order, not random draws; share of the swept space, not a probability" */
  label: string;
  limitations: string[];
  note: string;
  /** dimension ids, the column order of `points` */
  dimensions: string[];
  /** the 1,024 sweep points in the engine's own (Gray-code Sobol) order, natural units, 4 significant digits */
  points: number[][];
  sets: EnginePointSet[];
}

/** engine_sd.json (lazy, /engine/ §04 only): M4a investment loop (quant contract 2.2, family m4a_sd, model 4a.x). */
export type SdRegime = "glut" | "balanced" | "shortage";
export interface SdMetric {
  mape: number;
  mean_log_error: number;
  rmse_usd: number;
}
export interface SdRun {
  run_id: string;
  scenario: string;
  label: string;
  life: number;
  demand_growth: { base: number; overrides: unknown[] };
  z0: number;
  /** z*, the ASSUMED target utilization of the run (params.target_utilization); regime thresholds are on z_p, ratios are z_p / z* */
  target_utilization: number;
  /** nominal USD per calendar quarter, 2026Q1..2036Q4 (44 values; sum of monthly orders) */
  orders_q: number[];
  orders_2036: number;
  /** [quarter, observed USD, run USD, gap fraction] for 2026Q1..Q3 */
  overlay_2026: Array<[string, number, number, number]>;
  z_over_target_24m: number | null;
  /** [regime, start YYYY-MM, end YYYY-MM (inclusive), months] */
  spells: Array<[SdRegime, string, string, number]>;
  months_in_regime: Record<SdRegime, number>;
  switches: number;
}
export interface EngineSd {
  contract_version: string;
  family: "m4a_sd";
  model_version: string;
  source: { commit: string | null; uncommitted_changes: boolean; integrity_checks: number; datasets: string[] };
  status: { m4a_system_dynamics: ModuleStatus | null; threshold_regimes: ModuleStatus | null };
  validation: {
    classification: string;
    limitations: string[];
    label: string;
    cutoff_quarter: string;
    cutoff_filed: string;
    n_calibration: number;
    n_holdout: number;
    fitted_growth: number;
    calibration_mape: number;
    holdout: { sd: SdMetric; persistence: SdMetric; trend: SdMetric };
    direction_agreement: number;
    baseline_direction_agreement: { persistence: number; trend: number };
    c3_note: string;
    trend_growth: number;
    growth_path: { observed_annualised_growth_holdout: number; sd_annualised_growth_holdout: number; observed_peak_quarter: string; sd_peak_quarter: string; observed_qoq_declines: string[]; sd_qoq_declines: string[] };
    criteria: Record<string, boolean>;
    verdict: "PASS" | "FAIL";
    tickers: string[];
    /** [quarter, split, observed USD, SD history run USD, persistence USD | null, trend USD | null, last filing date, per-filer USD in `tickers` order] */
    quarters: Array<[string, "calibration" | "holdout", number, number, number | null, number | null, string, number[]]>;
    alternatives: Array<{ id: string; label: string; supply_line_form: string; growth_source: string; mape: number; rmse_usd: number; direction: number; sd_usd: number[] }>;
    identification: Array<{ parameter: string; unit: string; range: [number, number]; default: number; sse_spread: number; status: string; holdout_mape: [number, number] }>;
    observed_source: string;
  };
  paths: { classification: string; limitations: string[]; units: string; observed_calendar_2025_usd: number; runs: SdRun[]; sensitivity_runs: number };
  regimes: {
    classification: string;
    limitations: string[];
    rule: { variable: string; glut_enter: number; glut_exit: number; shortage_exit: number; shortage_enter: number; semantics: string; rental_multiplier: Record<SdRegime, number>; allowance_pressure: Record<SdRegime, number> };
  };
}
