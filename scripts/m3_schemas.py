"""JSON Schemas (draft 2020-12) for the M3 static exports in exports/v1. Standard library only.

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
CLASS = {"enum": ["OBSERVED", "ESTIMATED", "ASSUMED", "MIXED"]}
BASIS = {"enum": ["Owned", "Rental"]}
DIM = {"scenario_id": STR, "basis": BASIS, "tier_id": STR}
STATS = {"type": "object", "required": ["n", "mean", "min", "p05", "p50", "p95", "max"],
         "properties": {"n": {"type": "integer", "minimum": 0}, "mean": NUM, "min": NUM, "p05": NUM, "p50": NUM,
                        "p95": NUM, "max": NUM},
         "additionalProperties": False}
FEE_FLAGS = {"type": "object", "additionalProperties": BOOL_N}


def obj(props, required=None, extra=True):
    return {"type": "object", "properties": props, "required": sorted(required or props),
            "additionalProperties": extra}


def envelope(name, row):
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"token-floor/exports/v1/{name}.schema.json",
        "title": f"TOKEN-FLOOR M3 export: {name}",
        "type": "object",
        "required": ["schema_version", "model_version", "dataset", "units", "provenance", "classification",
                     "limitations", "rows"],
        "properties": {
            "schema_version": {"const": "1"},
            "model_version": STR,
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
              "capacity_baskets": NUM, "requested_baskets": NUM, "sessions_served": NUM, "jobs_served": NUM,
              "equilibrium_usd_per_basket": NUM, "full_service": BOOL_N, "fee_premium_fraction": NUM,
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
    "distributions": obj({**DIM, "year": YEAR, "metric": {"enum": ["unit_cost_eur", "sustainable_fee_eur",
                                                                    "commercial_fee_eur"]},
                          "count": {"type": "integer", "minimum": 1},
                          "support": {"type": "array", "items": obj({"value": {"type": "number"},
                                                                     "draws": {"type": "integer", "minimum": 1}},
                                                                    extra=False)}}),
    "thresholds": obj({**DIM, "measure": {"enum": ["cost_feasible", "commercial_feasible"]},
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
    "sensitivity": obj({**DIM, "year": YEAR, "parameter": STR, "assumed_value": {"type": "number"}, "control": STR,
                        "baseline": {"type": "object", "additionalProperties": NUM},
                        "adjusted": {"type": "object", "additionalProperties": NUM}}),
    "convergence": obj({**DIM, "year": YEAR, "metric": STR, "n": {"type": "integer", "minimum": 1}, "seed": INT,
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
                     "unweighted_scenarios": {"const": True}}),
}


def datasets_schemas(model_version):
    """Map dataset name -> JSON Schema. model_version is accepted for forward compatibility."""
    return {name: envelope(name, row) for name, row in ROWS.items()}
