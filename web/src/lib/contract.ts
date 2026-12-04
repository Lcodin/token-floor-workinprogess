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

/**
 * M3 contract (NOT YET PRODUCED by the backend). The lab renders this when /data/m3_paths.json exists.
 * Until then the lab offers an explicitly watermarked SYNTHETIC preview generated in the browser.
 */
export interface M3Paths {
  contract_version: string;
  label: string;
  provenance: "CONDITIONAL";
  months: string[];
  sampling_note: string; // defensible source of every sampling distribution (AGENTS.md M3)
  scenarios: Array<{
    scenario: string;
    basis: "Owned" | "Rental";
    n_paths: number;
    seed: number;
    /** Quantized path sample for rendering, at most ~2000 paths, Float32-able. EUR / subscriber-month. */
    sample_paths: number[][];
    quantiles: Record<"p10" | "p50" | "p90", number[]>;
    threshold_share: Record<string, number[]>; // conditional share of paths feasible per month
  }>;
}
