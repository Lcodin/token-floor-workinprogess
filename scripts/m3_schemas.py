"""JSON Schemas (draft 2020-12) for the M3 static exports in exports/v2 (contract 2.2.0). Standard library only.

Every dataset shares one envelope; each declares the required keys and types of its rows. Missing values are
`null`, never zero, so most numeric fields admit null explicitly.
"""

NUM = {"type": ["number", "null"]}
INT = {"type": "integer"}
STR = {"type": "string"}
STR_N = {"type": ["string", "null"]}
BOOL_N = {"type": ["boolean", "null"]}
YEAR = {"type": "integer", "minimum": 2026, "maximum": 2036}
MONTH_N = {"type": ["string", "null"], "pattern": r"^\d{4}-\d{2}$"}
CLASS = {"enum": ["OBSERVED", "ESTIMATED", "ASSUMED", "MIXED", "CONDITIONAL"]}
FEES = ["5", "10", "20", "100"]
ARR11 = {"type": "array", "items": NUM, "minItems": 11, "maxItems": 11}
ARR132 = {"type": "array", "items": NUM, "minItems": 132, "maxItems": 132}
MIN_MAX = {"type": "object", "required": ["min", "max"], "properties": {"min": NUM, "max": NUM}, "additionalProperties": False}


def FEE_MAP(value):
    return {"type": "object", "required": FEES, "properties": {f: value for f in FEES}, "additionalProperties": False}

BASIS = {"enum": ["Owned", "Rental"]}
DIM = {"scenario_id": STR, "basis": BASIS, "tier_id": STR}
STATS = {"type": "object", "required": ["n", "mean", "min", "p05", "p50", "p95", "max"],
         "properties": {"n": {"type": "integer", "minimum": 0}, "mean": NUM, "min": NUM, "p05": NUM, "p50": NUM,
                        "p95": NUM, "max": NUM},
         "additionalProperties": False}
FEE_FLAGS = {"type": "object", "additionalProperties": BOOL_N}
DATES = {"type": "object", "additionalProperties": {"type": "object", "additionalProperties": {
    "type": "object", "required": ["first_reached", "last_infeasible"],
    "properties": {"first_reached": MONTH_N, "last_infeasible": MONTH_N}, "additionalProperties": False}}}


def obj(props, required=None, extra=True):
    return {"type": "object", "properties": props, "required": sorted(required or props),
            "additionalProperties": extra}


def envelope(name, row):
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"token-floor/exports/v2/{name}.schema.json",
        "title": f"TOKEN-FLOOR M3 export: {name}",
        "type": "object",
        "required": ["schema_version", "contract_version", "model_version", "family", "dataset", "units", "provenance",
                     "classification", "limitations", "rows"],
        "properties": {
            "schema_version": {"const": "2"},
            "contract_version": {"const": "2.2.0"},
            "model_version": STR,
            "family": {"enum": ["m3", "m4a_sd"]},
            "dataset": {"const": name},
            "units": {"type": "object"},
            "provenance": {"type": "array", "items": STR, "minItems": 1},
            "classification": CLASS,
            "limitations": {"type": "array", "items": STR, "minItems": 1},
            "rows": {"type": "array", "items": row},
        },
        "additionalProperties": False,
    }


ANNUAL = obj({"year": YEAR, "unit_cost_eur": NUM, "sustainable_fee_eur": NUM, "commercial_fee_eur": NUM,
              "commercial_fee_nominal_eur": NUM, "resale_shortfall_eur": NUM,
              "subscriber_share_of_capacity": NUM,
              "capacity_baskets": NUM, "requested_baskets": NUM, "sessions_served": NUM, "jobs_served": NUM,
              "equilibrium_usd_per_basket": NUM, "full_service": BOOL_N, "capacity_short": {"type": "boolean"},
              "fee_premium_fraction": NUM,
              "cost_proximity": {"type": "object", "required": ["10", "20", "30"], "additionalProperties": BOOL_N},
              "substitutability": {"type": "null"}}, extra=False)
SUMMARY_ROW = obj({**DIM, "year": YEAR, "snapshot_month": {"type": "string", "pattern": r"^\d{4}-12$"},
                   "count": {"type": "integer", "minimum": 1},
                   "cost_proximity_draws": {"type": "object", "required": ["10", "20", "30"],
                                            "additionalProperties": {"type": "integer", "minimum": 0}},
                   "cost_proximity_unknown_draws": {"type": "integer", "minimum": 0},
                   "substitutability": {"type": "null"},
                   "metrics": {"type": "object", "additionalProperties": STATS},
                   "full_service_draws": {"type": "integer", "minimum": 0},
                   "not_full_service_draws": {"type": "integer", "minimum": 0},
                   "unknown_service_draws": {"type": "integer", "minimum": 0}})
IMPACT = obj({"baseline": NUM, "adjusted": NUM, "absolute_delta": NUM, "percent_delta": NUM,
              "n_pairs": {"type": "integer", "minimum": 0}, "n_percent": {"type": "integer", "minimum": 0}})
EVENT_TIMING = {"start_month": {"type": "integer", "minimum": 0}, "ramp_months": {"type": "integer", "minimum": 0},
                "duration_months": {"type": ["integer", "null"], "minimum": 0},
                "recovery_months": {"type": "integer", "minimum": 0},
                "persistence": {"type": "number", "minimum": 0, "maximum": 1}}

ROWS = {
    "overview": SUMMARY_ROW,
    "trajectories": SUMMARY_ROW,
    "historical_prices": obj({"id": STR, "plan_id": STR, "date": STR, "effective_date": STR_N, "region": STR,
                              "amount": NUM, "currency": STR_N, "frequency": STR_N, "price_basis": STR_N,
                              "tax": STR_N, "source_id": STR, "source": STR_N, "retrieved": STR_N,
                              "confidence": STR_N, "classification": STR, "notes": STR_N,
                              "access": {"type": "array", "items": {"type": "object"}}}),
    "scenarios": obj({"id": STR, "scenario_id": STR, "label": STR, "annual_speed_gain": {"type": "number"},
                      "pass_through": {"type": "number", "minimum": 0, "maximum": 1},
                      "scarcity_surcharge": {"type": "number", "minimum": 0},
                      "events": {"type": "array", "items": STR}, "classification": {"const": "ASSUMED"}}),
    "tiers": obj({"id": STR, "tier_id": STR, "label": STR, "anchor": {"type": "number", "exclusiveMinimum": 0},
                  "human_sessions": {"type": "number", "minimum": 0}, "agent_jobs": {"type": "number", "minimum": 0},
                  "subscribers": {"type": "number", "exclusiveMinimum": 0}, "overhead": {"type": "number"},
                  "margin": {"type": "number", "minimum": 0, "exclusiveMaximum": 1}, "wtp_ceiling": {"type": "number"},
                  "subsidy_eur": {"type": "number"}, "subscriber_elasticity": {"type": "number", "minimum": 0},
                  "premium_eur": {"type": "number"}, "classification": {"const": "ASSUMED"}}),
    "paths": obj({**DIM, "path_index": {"type": "integer", "minimum": 0}, "window_id": {"type": ["integer", "null"]},
                  "draws": {"type": "integer", "minimum": 1},
                  "annual": {"type": "array", "items": ANNUAL, "minItems": 11, "maxItems": 11}}),
    "analogue_support": obj({**DIM, "year": YEAR, "metric": {"enum": ["unit_cost_eur", "sustainable_fee_eur",
                                                                       "commercial_fee_eur", "commercial_fee_nominal_eur"]},
                          "count": {"type": "integer", "minimum": 1},
                          "support": {"type": "array", "items": obj({"value": {"type": "number"},
                                                                     "draws": {"type": "integer", "minimum": 1}},
                                                                    extra=False)}}),
    "thresholds": obj({**DIM, "measure": {"enum": ["cost_feasible", "commercial_feasible", "commercial_feasible_nominal"]},
                       "threshold_eur": {"type": "number"}, "count": {"type": "integer", "minimum": 1},
                       "histories": {"type": "array", "minItems": 1, "items": obj({
                           "first_reached": MONTH_N, "last_infeasible": MONTH_N,
                           "feasible_every_month_from": MONTH_N,
                           "unknown_months": {"type": "array", "items": STR},
                           "infeasible_spells": {"type": ["array", "null"],
                                                 "items": {"type": "array", "items": MONTH_N,
                                                           "minItems": 2, "maxItems": 2}},
                           "draws": {"type": "integer", "minimum": 1}}, extra=False)}}),
    "cost_breakdown": obj({**DIM, "year": YEAR, "components_eur_per_basket": {"type": "object",
                                                                              "additionalProperties": NUM},
                           "subscriber_account": {"type": "object", "additionalProperties": NUM}}),
    "event_impacts": obj({**DIM, "event_id": STR, "year": YEAR,
                          "metrics": {"type": "object", "additionalProperties": IMPACT}}),
    "sensitivity": obj({**DIM, "year": YEAR, "parameter": STR, "assumed_value": {"type": ["number", "string"]},
                        "control": STR,
                        "baseline": {"type": "object", "additionalProperties": NUM},
                        "adjusted": {"type": "object", "additionalProperties": NUM},
                        "baseline_thresholds": DATES, "adjusted_thresholds": DATES}),
    "break_even_overhead": obj({**DIM, "first_month": {"const": "2026-01"}, "months": {"const": 132},
                                "count": {"type": "integer", "minimum": 1},
                                "min_eur": FEE_MAP(ARR132), "max_eur": FEE_MAP(ARR132),
                                "capacity_short_draws": {"type": "array", "items": {"type": "integer", "minimum": 0},
                                                         "minItems": 132, "maxItems": 132}}, extra=False),
    "ensemble_settings": obj({"setting_id": STR, **DIM, "pricing_id": STR,
                              "pricing_regime": {"enum": ["sticky", "contestable_low_tier", "proportional"]},
                              "anchor_indexation": {"enum": ["nominal_sticky", "real_constant", "step_reset", None]},
                              "hicp": NUM, "hicp_for_nominal": {"type": "number"}, "contestable_markup": NUM,
                              "resale_id": STR,
                              "resale": {"enum": ["discount", "market"]}, "resale_discount": NUM,
                              "overhead_multiplier": {"type": "number", "exclusiveMinimum": 0},
                              "overhead_eur": {"type": "number", "minimum": 0}}, extra=False),
    "ensemble_physical": obj({**DIM, "window_ids": {"type": "array", "items": {"type": ["integer", "null"]},
                                                     "minItems": 1},
                              "requested_baskets": {"type": "number"}, "unit_cost_eur": ARR11,
                              "capacity_baskets": ARR11}, extra=False),
    "ensemble_paths": obj({"setting_id": STR,
                           "window_ids": {"type": "array", "minItems": 1, "items": {
                               "type": "array", "items": {"type": ["integer", "null"]}, "minItems": 1}},
                           "sustainable_fee_eur": {"type": "array", "items": ARR11, "minItems": 1},
                           "commercial_fee_eur": {"type": "array", "items": ARR11, "minItems": 1}}, extra=False),
    "ensemble_thresholds": obj({"setting_id": STR, "thresholds": {
        "type": "object", "required": ["cost_feasible", "commercial_feasible", "commercial_feasible_nominal"],
        "additionalProperties": FEE_MAP({"type": "array", "minItems": 1, "items": {
            "type": "array", "minItems": 3, "maxItems": 3,
            "prefixItems": [MONTH_N, MONTH_N, {"type": "integer", "minimum": 1}]}})},
        "spell_free": {"type": "object", "required": ["cost_feasible", "commercial_feasible", "commercial_feasible_nominal"],
                       "additionalProperties": FEE_MAP({"type": "boolean"})}}, extra=False),
    "ensemble_summary": obj({**DIM, "year": YEAR, "snapshot_month": {"type": "string", "pattern": r"^\d{4}-12$"},
                             "grid_points": {"type": "integer", "minimum": 1},
                             "share_cost_feasible": FEE_MAP(NUM), "share_commercial_feasible": FEE_MAP(NUM),
                             "share_commercial_feasible_nominal": FEE_MAP(NUM),
                             "by_pricing_regime": {"type": "object"},
                             "sustainable_fee_eur": {"type": "object", "additionalProperties": NUM},
                             "commercial_fee_eur": {"type": "object", "additionalProperties": NUM}}, extra=False),
    "variance_decomposition": obj({
        **DIM, "scope": {"enum": ["pooled", "sticky", "contestable"],
                  "description": "pooled: regimes weighted 5:3 by declared variant count (#42 caveat); sticky and contestable are the within-regime grids"},
        "outcome": STR,
        "outcome_kind": {"enum": ["numeric", "indicator_reached_by_2036_12"]}, "unit": STR, "measure": STR_N,
        "threshold_eur": NUM, "n_points": {"type": "integer", "minimum": 1}, "n_missing": {"type": "integer", "minimum": 0},
        "factors": {"type": "array", "items": obj({"factor": STR, "levels": {"type": "array", "items": STR, "minItems": 1}}, extra=False),
                    "minItems": 4, "maxItems": 4},
        "label": STR, "status": {"enum": ["decomposed", "zero_variance", "undefined_missing_values"]},
        "mean": NUM, "total_variance": NUM,
        "terms": {"type": "array", "items": obj({"terms": {"type": "array", "items": STR, "minItems": 1, "maxItems": 2},
                                                  "order": {"enum": [1, 2]}, "variance": NUM, "share": NUM}, extra=False)},
        "higher_order": {"type": ["object", "null"]},
        "level_means": {"type": "array", "items": obj({"factor": STR, "levels": {"type": "array", "items": obj({"level": STR, "mean": NUM}, extra=False)}}, extra=False)},
        "pricing_main_effect_split": {"type": "object"},
        "first_reached_by_level": {"type": ["array", "null"]}},
        required=["scenario_id", "basis", "tier_id", "scope", "outcome", "outcome_kind", "unit", "measure", "threshold_eur",
                  "n_points", "n_missing", "factors", "label", "status", "mean", "total_variance", "terms",
                  "higher_order", "level_means", "first_reached_by_level"], extra=False),
    "frontier_sweep": obj({
        **DIM, "measure": {"enum": ["cost_feasible", "commercial_feasible"]}, "threshold_eur": {"type": "number"},
        "deadline": {"type": "string", "pattern": r"^\d{4}-12$"}, "n_points": {"type": "integer", "minimum": 1},
        "n_feasible": {"type": "integer", "minimum": 0}, "share_of_swept_space": {"type": "number", "minimum": 0, "maximum": 1},
        "label": STR, "n_points_with_unknown_months": {"type": "integer", "minimum": 0},
        "active_dimensions": {"type": "array", "items": STR, "minItems": 1},
        "inert_dimensions": {"type": "array", "items": STR},
        "feasible_minimal_box": {"type": ["object", "null"], "additionalProperties": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}},
        "pair_frontiers": {"type": "array", "items": obj({"x": STR, "y": STR, "bins": {"type": "array", "items": obj({
            "x_low": {"type": "number"}, "x_high": {"type": "number"}, "n_points": {"type": "integer", "minimum": 0},
            "n_feasible": {"type": "integer", "minimum": 0}, "y_min_feasible": NUM, "y_max_feasible": NUM}, extra=False)}},
            extra=False)},
        "boundary_points": {"type": "array", "items": obj({
            "feasible_side": {"type": "object", "additionalProperties": {"type": "number"}},
            "infeasible_side": {"type": "object", "additionalProperties": {"type": "number"}},
            "normalized_gap": {"type": "number", "minimum": 0}}, extra=False)}}, extra=False),
    "engine_manifest": obj({
        "id": STR, "name": STR, "status": {"enum": ["IMPLEMENTED", "PARTIAL", "PLANNED", "REJECTED"]}, "summary": STR,
        "inputs": {"type": ["array", "null"], "items": STR}, "outputs": {"type": ["array", "null"], "items": STR},
        "equations": {"type": ["array", "null"], "items": STR}, "source_files": {"type": "array", "items": STR},
        "commits": {"type": "array", "items": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}}, "commit_note": STR_N,
        "data_files": {"type": "array", "items": STR}, "tests": {"type": "array", "items": STR}, "specified_in": STR,
        "rejection_reason": STR_N, "limitations": {"type": "array", "items": STR}}, extra=False),
    "sampler_check": obj({**DIM, "year": YEAR, "metric": STR, "n": {"type": "integer", "minimum": 1}, "seed": INT,
                        "estimate": NUM, "exact_finite_mean": NUM, "library_size": {"type": "integer", "minimum": 1},
                        "absolute_error": NUM}),
    "geographic_nodes": obj({"id": STR, "label": STR, "country": STR_N, "region": STR_N,
                             "latitude": {"type": ["number", "null"], "minimum": -90, "maximum": 90},
                             "longitude": {"type": ["number", "null"], "minimum": -180, "maximum": 180},
                             "coordinate_basis": STR_N, "category": STR,
                             "variables": {"type": "array", "items": STR}, "source": STR,
                             "observation_date": STR_N, "classification": CLASS, "limitations": STR},
                            required=["id", "label", "country", "region", "latitude", "longitude", "coordinate_basis",
                                      "category", "variables", "source", "observation_date", "classification",
                                      "limitations"]),
    "causal_edges": obj({"id": STR, "origin": STR, "destination": STR, "event_id": STR,
                         "direction": {"const": "origin_to_destination"}, "mechanism": STR,
                         "role": {"enum": ["model_transmission", "hypothetical_geographic_context"]},
                         "estimated_magnitude": {"type": "null"}, "lag_months": {"type": ["integer", "null"]},
                         "duration_months": {"type": ["integer", "null"]}, "uncertainty": STR,
                         "evidence": {"type": "array", "items": STR, "minItems": 1},
                         "classification": {"const": "ASSUMED"},
                         "scenario_ids": {"type": "array", "items": STR}}),
    "events": obj({"id": STR, "label": STR, **EVENT_TIMING, "severity": {"type": "object",
                                                                         "additionalProperties": {"type": "number"}},
                   "mechanism": {"type": "array", "items": STR, "minItems": 2},
                   "classification": {"const": "ASSUMED"},
                   "geographic_node_ids": {"type": "array", "items": STR},
                   "stage_node_ids": {"type": "array", "items": STR},
                   "edge_ids": {"type": "array", "items": STR}}),
    "evidence": obj({"id": STR, "classification": {"enum": ["OBSERVED", "ESTIMATED", "ASSUMED"]}, "unit": STR,
                     "value": {}, "source": STR, "source_url": STR_N, "geography": STR, "coverage": STR,
                     "transformation": STR, "retrieved": STR_N, "uncertainty": STR, "sampling": STR},
                    required=["id", "classification", "unit", "value", "source", "source_url", "geography",
                              "coverage", "transformation", "retrieved", "uncertainty", "sampling"]),
    "metadata": obj({"seed": INT, "mode": {"enum": ["exact", "sampled"]}, "deflator": STR,
                     "simulation_count": {"type": "integer", "minimum": 1},
                     "path_limit": {"type": "integer", "minimum": 0}, "sampling_frame": STR,
                     "library_size": {"type": "integer", "minimum": 1}, "baseline_commit": STR,
                     "scenario_ids": {"type": "array", "items": STR}, "tier_ids": {"type": "array", "items": STR},
                     "input_sha256": {"type": "object", "additionalProperties": {"type": "string",
                                                                                 "pattern": "^[0-9a-f]{64}$"}},
                     "configuration_name": STR, "annual_sampling": STR,
                     "horizon": {"type": "array", "items": INT, "minItems": 2, "maxItems": 2},
                     "datasets": {"type": "array", "items": STR},
                     "historical_predictive_validation": {"enum": ["PASS", "FAIL", "INCONCLUSIVE"]},
                     "sources_of_uncertainty": {"type": "array", "items": STR},
                     "unweighted_scenarios": {"const": True}, "contract_version": {"const": "2.2.0"},
                     "price_level": STR, "default_setting": {"type": "object"},
                     "ensemble": {"type": "object", "required": ["enumeration", "sampling", "settings_per_case",
                                                                 "analogues", "grid_points_total", "share_semantics"],
                                  "properties": {"enumeration": {"const": "exhaustive"}, "sampling": {"type": "null"}}}}),
}

SD_ARR = {"type": "array", "items": NUM, "minItems": 132, "maxItems": 132}
SD_SERIES = ["orders_usd", "capital_in_service_usd", "under_construction_usd", "completions_usd", "retirements_usd",
             "capacity_baskets", "demand_pressure", "perceived_pressure", "utilization", "price_usd_per_basket",
             "unit_cost_owned_usd", "planned_cost_owned_usd", "unit_cost_rental_list_usd", "unit_cost_rental_regime_usd",
             "margin", "efficiency_factor"]
SD_REGIME = {"enum": ["glut", "balanced", "shortage"]}
SD_RUN = {"run_id": STR, "sd_scenario_id": STR, "variant": {"enum": ["default", "low", "high", "variable_cost_pricing"]}, "parameter": STR_N,
          "life_years": {"type": "integer", "minimum": 1, "maximum": 10}}
SD_STATUS = {"enum": ["ok", "initial_condition_unreachable"]}
SD_PARAM_KEYS = ["adjustment_time", "construction_delay", "perception_time", "supply_line_weight", "margin_sensitivity",
                 "target_utilization", "target_margin", "life_years", "capital_rate"]
SD_ROWS = {
    "sd_paths": obj({
        **SD_RUN, "scenario_label": STR,
        "demand_growth": obj({"base": {"type": "number"}, "overrides": {"type": "array", "items": {
            "type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}}}, extra=False),
        "params": obj({**{k: {"type": "number"} for k in SD_PARAM_KEYS}, "supply_line_form": {"enum": ["legacy", "anchored"]},
                       "pricing": {"enum": ["normal_cost", "variable_cost"]}}, extra=False),
        "status": SD_STATUS, "error": STR_N,
        "initial": obj({"capital_in_service_usd": NUM, "under_construction_usd": NUM, "target_orders_usd": NUM, "z0": NUM},
                       required=["capital_in_service_usd", "target_orders_usd"], extra=False),
        "series": {"anyOf": [{"type": "null"}, obj({k: SD_ARR for k in SD_SERIES}, extra=False)]},
        "regime": {"anyOf": [{"type": "null"}, {"type": "array", "items": SD_REGIME, "minItems": 132, "maxItems": 132}]},
        "allowance_pressure": {"anyOf": [{"type": "null"}, SD_ARR]},
        "stock_check": {"anyOf": [{"type": "null"}, obj({"capital_identity_residual": NUM,
                                                         "pipeline_identity_residual": NUM}, extra=False)]},
        "summary": {"anyOf": [{"type": "null"}, obj({"peak_orders_month": NUM, "peak_orders_usd": NUM,
                                                     "final_orders_usd": NUM, "min_utilization": NUM,
                                                     "max_pressure": NUM, "orders_2036_usd": NUM,
                                                     "observed_calendar_2025_usd": NUM,
                                                     "z_over_target_last_24_months": NUM,
                                                     "overlay_2026": {"type": "array", "items": obj({
                                                         "quarter": STR, "observed_usd": NUM, "sd_usd": NUM, "gap_usd": NUM,
                                                         "gap_fraction": NUM}, extra=False)}}, extra=False)]}}, extra=False),
    "sd_regimes": obj({
        **SD_RUN, "status": SD_STATUS,
        "spells": {"type": "array", "items": obj({"regime": SD_REGIME, "start_month": MONTH_N, "end_month": MONTH_N,
                                                  "months": {"type": "integer", "minimum": 1}}, extra=False)},
        "months_in_regime": {"anyOf": [{"type": "null"}, {"type": "object", "required": ["glut", "balanced", "shortage"],
                                                          "additionalProperties": {"type": "integer", "minimum": 0}}]},
        "switches": {"type": ["integer", "null"], "minimum": 0},
        "first_month_in_regime": {"anyOf": [{"type": "null"}, {"type": "object", "additionalProperties": MONTH_N}]},
        "rule": {"type": "object"}}, extra=False),
    "sd_capex_validation": {"oneOf": [
        obj({"kind": {"const": "summary"}, "label": STR, "cutoff_quarter": STR, "cutoff_filed": STR,
             "n_calibration": INT, "n_holdout": INT, "fitted": {"type": "object"}, "calibration_fit": {"type": "object"},
             "holdout": {"type": "object"}, "direction_agreement": NUM, "growth_path": {"type": "object"},
             "baseline_direction_agreement": {"type": "object"}, "c3_note": STR,
             "trend_annual_growth_calibration": NUM, "criteria": {"type": "object", "additionalProperties": {"type": "boolean"}},
             "verdict": {"enum": ["PASS", "FAIL"]}, "coverage": {"type": "object"}, "revisions": {"type": "array"}}, extra=False),
        obj({"kind": {"const": "alternative"}, "id": STR, "label": STR, "supply_line_form": {"enum": ["legacy", "anchored"]},
             "growth_used": NUM, "growth_source": STR, "holdout": {"type": ["object", "null"]}, "direction_agreement": NUM,
             "sd_usd": {"type": ["array", "null"], "items": NUM}}, extra=False),
        obj({"kind": {"const": "quarter"}, "quarter": STR, "split": {"enum": ["calibration", "holdout"]},
             "observed_usd": NUM, "filed_max": STR, "sd_usd": NUM, "persistence_usd": NUM, "trend_usd": NUM}, extra=False),
        obj({"kind": {"const": "identification"}, "parameter": STR, "unit": STR,
             "range": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}, "default": {"type": "number"},
             "points": {"type": "array", "items": {"type": "object"}}, "sse_spread": NUM, "argmin_index": INT,
             "minimum_interior": {"type": "boolean"}, "status": STR}, extra=False),
        obj({"kind": {"const": "observed"}, "ticker": STR, "fiscal_label": STR, "calendar_quarter": STR, "period_start": STR,
             "period_end": STR, "value_usd": INT, "method": STR, "filed": STR, "filing_form": STR, "accession": STR,
             "filing_url": STR, "retrieved": STR, "xbrl_tag": STR, "line_item_label": STR_N}, extra=False)]},
}
ROWS.update(SD_ROWS)
ROWS["frontier_points"] = {"oneOf": [
    obj({"kind": {"const": "design"}, "n_points": {"const": 1024}, "dimensions": {"type": "array", "items": STR, "minItems": 6, "maxItems": 6},
         "units": {"type": "object", "additionalProperties": STR},
         "points": {"type": "array", "minItems": 1024, "maxItems": 1024,
                    "items": {"type": "array", "items": {"type": "number"}, "minItems": 6, "maxItems": 6}},
         "note": STR}, extra=False),
    obj({"kind": {"const": "set"}, **DIM, "measure": {"enum": ["cost_feasible", "commercial_feasible"]},
         "threshold_eur": {"type": "number"},
         "first_reached_month_index": {"type": "array", "minItems": 1024, "maxItems": 1024,
                                       "items": {"type": ["integer", "null"], "minimum": 0, "maximum": 131}},
         "feasible_by_deadline": {"type": "object", "required": ["2030-12", "2033-12", "2036-12"],
                                  "additionalProperties": {"type": "string", "pattern": "^[01]{1024}$"}},
         "n_feasible": {"type": "object", "required": ["2030-12", "2033-12", "2036-12"],
                        "additionalProperties": {"type": "integer", "minimum": 0, "maximum": 1024}}}, extra=False)]}


def datasets_schemas(model_version):
    """Map dataset name -> JSON Schema. model_version is accepted for forward compatibility."""
    return {name: envelope(name, row) for name, row in ROWS.items()}
