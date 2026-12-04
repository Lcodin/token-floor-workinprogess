/**
 * Frontend data contract v1 (mirrors FRONTEND_DATA_CONTRACT.md and web/scripts/export_frontend_data.py).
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

/** M3 (contract 1.1.0): reshaped from the quantitative exports by web/scripts/m3_bridge.py. Annual December snapshots. */
export type M3Metric = "sustainable" | "commercial" | "unit_cost" | "capacity";
export type M3Stat = "min" | "p05" | "p50" | "p95" | "max" | "mean";

export interface M3History {
  first_reached: string | null;
  last_infeasible: string | null;
  infeasible_spells: Array<[string, string]> | null;
  unknown_months: string[];
  draws: number;
}

export interface M3Case {
  scenario_id: string;
  basis: "Owned" | "Rental";
  tier_id: string;
  requested_baskets: number;
  windows: Array<number | null>; // EIA source start year of each replayed electricity analogue
  draws: number[];
  series: Record<M3Metric, Array<Array<number | null>>>; // [window][year]
  full_service: Array<Array<boolean | null>>;
  stats: Record<M3Metric, Record<M3Stat, Array<number | null>>>; // [stat][year]
  cost_proximity: Record<"10" | "20" | "30", number[]>; // windows with posted fee within x% above cost, per year
  cost_proximity_unknown: number[];
  thresholds: Array<{ measure: "cost_feasible" | "commercial_feasible"; fee_eur: number; histories: M3History[] }>;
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
  /** key "Owned|mainstream": same-window paired deltas per year (adjusted − baseline), balanced scenario */
  impacts: Record<string, Record<"sustainable" | "commercial" | "capacity", Array<number | null>>>;
}

export interface M3Paths {
  contract_version: string;
  label: string;
  provenance: "CONDITIONAL";
  model_version: string;
  source: {
    commit: string | null;
    baseline_commit: string;
    mode: "exact" | "sampled";
    seed: number;
    library_size: number;
    draws_per_case: number;
    deflator: string | null;
    historical_predictive_validation: "PASS" | "FAIL" | "INCONCLUSIVE";
    shared_inputs_verified: string[];
    statistics_recomputed: number;
  };
  years: number[];
  snapshot: string;
  price_level: string;
  sampling_note: string;
  limitations: string[];
  scenarios: Array<{ id: string; label: string; annual_speed_gain: number; pass_through: number; scarcity_surcharge: number; events: string[] }>;
  tiers: Array<{ id: string; label: string; anchor: number; human_sessions: number; agent_jobs: number; overhead: number; margin: number; wtp_ceiling: number }>;
  events: M3Event[];
  impacts_scenario: string;
  cases: M3Case[];
  convergence: Array<{ tier_id: string; n: number; estimate: number; exact_finite_mean: number; absolute_error: number }>;
  sensitivity: Array<{ basis: "Owned" | "Rental"; tier_id: string; parameter: string; assumed_value: number; baseline: Record<string, number | null>; adjusted: Record<string, number | null> }>;
}
