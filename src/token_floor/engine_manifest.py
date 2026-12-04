"""Factual manifest of the TOKEN-FLOOR engine modules for the frontend "Engine" page (exports/v2/engine_manifest.json).

Everything here is read off this repository: source paths, commits (git log of the listed source files), equations
(from the docstrings and code) and the data files each module feeds. PLANNED and REJECTED entries repeat only what
DECISIONS.md #44 says; anything it does not specify is null (never invented). Statuses: IMPLEMENTED (code, tests and
outputs exist), PARTIAL, PLANNED (authorized direction, no code), REJECTED (considered and excluded, with reason).
"""
STATUSES = ("IMPLEMENTED", "PARTIAL", "PLANNED", "REJECTED")
NOT_COMMITTED = ("Working tree of branch quant-m3-codex on top of 99b7397; the commit hash is assigned by the main "
                 "session after QuantReviewer.")
PLAN_NOTE = "DECISIONS.md #44 (owner-approved roadmap); each milestone still needs explicit authorization."

MODULES = [
    dict(id="m2_engine", name="M2 structural cost and capacity engine", status="IMPLEMENTED",
         summary="Deterministic cost per basket (one million generated tokens plus matched input), fleet capacity and a "
                 "theoretical market price. A cost and capacity scenario engine, not a consumer-price model.",
         inputs=["config/m2.json (defaults)", "config/m2_parameters.json (registry and bounds)",
                 "config/m2_scenarios.json (shock presets)", "data/processed/m1_1/reference_costs.csv (benchmark profile)"],
         outputs=["USD per basket (sustainable cost, marginal cost, clearing and equilibrium price)",
                  "capacity in baskets per 30 days", "service eligibility under the latency limits"],
         equations=["nodes = floor(installed_gpus * inference_share / gpus_per_node)",
                    "provisioned_gpus = (floor(nodes * retained) + floor(pipeline_nodes * retained) * max(0, 1 - delay_days / days)) * gpus_per_node, retained = (1 - export_loss) * (1 - supply_loss)",
                    "rate = output_tps_gpu * (1 + speed_gain) * serving_efficiency * 3600 / 1e6 baskets per GPU-hour",
                    "capacity = provisioned_gpus * 24 * days * uptime * rate, uptime = hardware_availability * power_share * (1 - power_loss)",
                    "C_sustainable = sum over fixed items of cost_per_GPU_hour / (rate * planned_load * uptime) + variable service (+ active electricity increment, Owned)",
                    "Owned amortization per GPU-hour = (K - residual * K * (1 + r)^-n) * r / (1 - (1 + r)^-n) / 8760, K = purchase * (1 + tariff) + host (r = 0: K * (1 - residual) / n / 8760)",
                    "P_clearing = anchor_price * (demand_scale / capacity)^(1 / elasticity); P_equilibrium = max(C_sustainable, P_clearing)"],
         source_files=["src/token_floor/production.py", "src/token_floor/market.py", "src/token_floor/structural.py",
                       "src/token_floor/households.py", "scripts/run_m2.py"],
         commits=["24ab5b9", "e39f76a", "ef1257d"], commit_note=None,
         data_files=["data/processed/m2/scenarios.csv"],
         tests=["tests/test_structural.py", "tests/test_math.py"], specified_in="BRAIN.md section 3; DECISIONS.md",
         rejection_reason=None,
         limitations=["Proprietary costs, usage, margins and elasticities are ASSUMED scenario inputs.",
                      "The GPU tariff multiplies amortization of the whole owned fleet (DATA_GAPS.md)."]),
    dict(id="m2_2_simulator", name="M2.2 deterministic monthly event simulator", status="IMPLEMENTED",
         summary="Monthly path 2026-01 to 2036-12: the M2 engine under a baseline efficiency path and named, "
                 "unweighted events (start, ramp, duration, recovery, persistence); no event probabilities.",
         inputs=["config/m2_2_events.json (ASSUMED presets)", "config/m2.json", "M2 engine"],
         outputs=["monthly unit cost, capacity, fee and feasibility per commercial regime",
                  "first-reached month with last infeasible month and infeasible spells per EUR threshold"],
         equations=["EfficiencyPath.factor(t) = (1 + g)^(t / 12)",
                    "event deviation on a channel: ramp peak * s / ramp; hold peak; recovery peak * (1 - (1 - persistence) * min(1, r / recovery)), s = t - start",
                    "events on the same channel add, then are clipped to the registry bounds; clipping is reported",
                    "P_sustainable = (C_inference + C_other) / (1 - margin)"],
         source_files=["src/token_floor/events.py", "src/token_floor/simulator.py", "scripts/run_m2_2.py",
                       "config/m2_2_events.json"],
         commits=["58fa9a5", "e39f76a", "3eb72b9", "ef1257d"], commit_note=None,
         data_files=["data/processed/m2_2/paths.csv", "data/processed/m2_2/summary.json",
                     "data/processed/m2_2/sensitivity.csv"],
         tests=["tests/test_events.py", "tests/test_m2_2.py"], specified_in="DECISIONS.md #9, #13-#18",
         rejection_reason=None,
         limitations=["Event timing and severities are illustrative ASSUMED inputs.",
                      "Feasibility is not monotone in time; report first-reached with last infeasible month."]),
    dict(id="m2_3_validation", name="M2.3 accounting-life sensitivity and historical validation", status="IMPLEMENTED",
         summary="Accounting-life sweep (3 to 6 years) at several capital rates, and a retrospective replay of "
                 "chronological price baselines on the frozen consumer panel. Predictive verdict INCONCLUSIVE.",
         inputs=["data/processed/m2_1 (sources, observations, prices)", "M2.2 simulator"],
         outputs=["required Owned monthly fee by life and capital rate", "mean absolute error of constant and log-trend baselines"],
         equations=["Owned annuity per GPU-hour with life n and rate r: see M2 engine amortization",
                    "mean absolute log error = mean(|log(prediction / actual)|) over scored targets"],
         source_files=["scripts/m2_3_life.py", "scripts/m2_3_validation.py", "src/token_floor/consumer_history.py",
                       "reports/M2_3_validation.md"],
         commits=["72c7243"], commit_note=None,
         data_files=["data/processed/m2_3/life.json", "data/processed/m2_3/validation.json"],
         tests=["tests/test_m2_3_life.py", "tests/test_m2_3_validation.py"], specified_in="DECISIONS.md #19",
         rejection_reason=None,
         limitations=["Predictive verdict INCONCLUSIVE: no eligible EUR fee or cost targets in the frozen panel.",
                      "Passing tests is not empirical validation."]),
    dict(id="m3_ensemble", name="M3 subscriber economics and exhaustive scenario ensemble (model v2)", status="IMPLEMENTED",
         summary="Wraps the M2 engine in subscriber accounts (real 2026 EUR, net of VAT) and enumerates a declared "
                 "ASSUMED grid (96 consumer settings) crossed with 14 observed electricity analogues, per scenario, basis "
                 "and tier. Exhaustive enumeration; shares describe the grid and are not probabilities.",
         inputs=["config/m3.json", "config/m3_evidence.json", "data/processed/m3/energy_windows.json (EIA Oregon industrial, CPI-U)",
                 "M2 engine and M2.2 events"],
         outputs=["exports/v2 datasets (contract in QUANT_DATA_CONTRACT.md)"],
         equations=["P_sustainable = (b * c + overhead + resale_shortfall) / (1 - margin), b = baskets per subscriber, c = EUR per basket",
                    "sticky posted (real) = anchor_t + premium - subsidy (+ scarcity surcharge) + pass_through * b * (c_t - c_ref), capped at the willingness-to-pay ceiling",
                    "contestable posted (real) = (b * c + entrant_overhead) * (1 + m)",
                    "nominal_sticky real anchor = anchor / (1 + hicp)^(t / 12)",
                    "resale shortfall = min(d * c, c - marginal * FX) * spare; spare = min(n * node, planned_load * capacity) - b with n = ceil(b / node) (exact whole-node, DECISIONS #46)",
                    "Fisher: real = (1 + nominal) / (1 + inflation) - 1"],
         source_files=["src/token_floor/m3.py", "scripts/export_m3.py", "scripts/m3_schemas.py", "scripts/build_m3_energy.py",
                       "config/m3.json", "QUANT_DATA_CONTRACT.md", "reports/M3_validation.md"],
         commits=["776d3f2", "99b7397"], commit_note=None,
         data_files=["exports/v2/ensemble_settings.json", "exports/v2/ensemble_paths.json",
                     "exports/v2/ensemble_thresholds.json", "exports/v2/ensemble_summary.json",
                     "exports/v2/ensemble_physical.json", "exports/v2/paths.json", "exports/v2/thresholds.json",
                     "exports/v2/sensitivity.json", "exports/v2/metadata.json"],
         tests=["tests/test_m3_audit.py"], specified_in="DECISIONS.md #20-#43", rejection_reason=None,
         limitations=["Unidentified parameters (overhead, margins, resale, markup, capital rate) are ASSUMED scenario inputs.",
                      "The only uncertainty layer is the exhaustively enumerated, equal-weight replay of 14 electricity analogues (seeded resampling only in sampler_check); no probabilities."]),
    dict(id="m3_1_decomposition", name="M3.1 exact factorial variance decomposition", status="IMPLEMENTED",
         summary="ANOVA-style exact decomposition of the variance of selected outcomes over the declared M3 v2 grid "
                 "(pricing x resale x overhead x analogue window) into main effects, two-way interactions and a "
                 "higher-order remainder. Describes the grid design, not uncertainty in the world.",
         inputs=["declared M3 v2 grid (config/m3.json ensemble)", "one path per grid point from the M3 engine"],
         outputs=["exports/v2/variance_decomposition.json"],
         equations=["Var(y) = mean over grid points of (y - mean)^2, equal weights",
                    "m_T(x_T) = mean of y over the axes outside T; effect_S = sum over T subset of S of (-1)^(|S| - |T|) m_T",
                    "V_S = mean of effect_S^2; sum over nonempty S of V_S = Var(y) (exact)",
                    "share_S = V_S / Var(y); not a probability"],
         source_files=["src/token_floor/anova.py", "src/token_floor/grid_variance.py", "scripts/export_m3.py"],
         commits=[], commit_note=NOT_COMMITTED, data_files=["exports/v2/variance_decomposition.json"],
         tests=["tests/test_m3_1.py"], specified_in="DECISIONS.md #44, #45", rejection_reason=None,
         limitations=["A first-reached month is undefined where never reached: the indicator is decomposed, never imputed.",
                      "Shares depend on which grid values were declared."]),
    dict(id="m3_1_sobol", name="M3.1 Sobol space-filling frontier sweep", status="IMPLEMENTED",
         summary="Deterministic unscrambled Sobol sweep (N = 1024) of six continuous ASSUMED inputs, per scenario and "
                 "basis (mainstream tier), mapping where EUR 5 and EUR 10 fees become feasible. Scenario discovery, "
                 "never probability.",
         inputs=["ASSUMED ranges in src/token_floor/frontier.py (DECISIONS #45)", "M3 engine"],
         outputs=["exports/v2/frontier_sweep.json (shares of the swept box, minimal boxes, pair frontier tables, boundary points)"],
         equations=["u_k = Sobol point k in [0,1)^6 (Joe-Kuo direction numbers, Gray-code order, no scrambling)",
                    "x_k = low + u_k * (high - low) per dimension",
                    "share = feasible points / N: share of the swept space under the uniform design measure; not a probability",
                    "boundary point: bisection between a feasible and an infeasible sweep point until the sides are 2^-14 of the segment apart"],
         source_files=["src/token_floor/sobol.py", "src/token_floor/frontier.py", "scripts/export_m3.py"],
         commits=[], commit_note=NOT_COMMITTED, data_files=["exports/v2/frontier_sweep.json"],
         tests=["tests/test_m3_1.py"], specified_in="DECISIONS.md #44, #45", rejection_reason=None,
         limitations=["Quasi-Monte Carlo is not used for forecasting: no input has a defensible distribution.",
                      "Boundary points are crossings of chosen segments, not the complete boundary."]),
    dict(id="m4a_system_dynamics", name="M4a System Dynamics investment loop", status="PLANNED",
         summary="Per DECISIONS #44: a System Dynamics investment loop (margins and utilisation to capex to capacity, with "
                 "delay), loop gains ASSUMED and checked against OBSERVED hyperscaler capex (10-Q filings).",
         inputs=None, outputs=None, equations=None, source_files=[], commits=[], commit_note=PLAN_NOTE, data_files=[],
         tests=[], specified_in="DECISIONS.md #44", rejection_reason=None,
         limitations=["No code exists. Needs explicit authorization."]),
    dict(id="threshold_regimes", name="Deterministic threshold regime switching", status="PLANNED",
         summary="Per DECISIONS #44: deterministic state-dependent regime switching (threshold, not Markov), planned with M4a.",
         inputs=None, outputs=None, equations=None, source_files=[], commits=[], commit_note=PLAN_NOTE, data_files=[],
         tests=[], specified_in="DECISIONS.md #44", rejection_reason=None,
         limitations=["No code exists. Needs explicit authorization."]),
    dict(id="m5_abm", name="M5 Agent-Based Modeling", status="PLANNED",
         summary="Per DECISIONS #44: end goal. Starts with an oligopoly pricing game (providers on engine costs, "
                 "heterogeneous-WTP consumers, Mussa-Rosen versioning), published only if it reproduces observed patterns "
                 "unforced (flat USD 20 flagship, USD 8 and USD 200 tiers, allowance tightening); later chip makers, "
                 "data centres and governments.",
         inputs=None, outputs=None, equations=None, source_files=[], commits=[], commit_note=PLAN_NOTE, data_files=[],
         tests=[], specified_in="DECISIONS.md #44", rejection_reason=None,
         limitations=["No code exists. Needs explicit authorization."]),
    dict(id="dbn", name="Probabilistic Dynamic Bayesian Network", status="REJECTED",
         summary="Rejected in DECISIONS #44.", inputs=None, outputs=None, equations=None, source_files=[], commits=[],
         commit_note=None, data_files=[], tests=[], specified_in="DECISIONS.md #44",
         rejection_reason="No data to identify transition or conditional probabilities; it would introduce event "
                          "probabilities (DECISIONS #44; AGENTS.md forbids event probabilities).",
         limitations=[]),
    dict(id="markov_switching", name="Estimated Markov switching", status="REJECTED",
         summary="Rejected in DECISIONS #44; deterministic threshold switching is planned instead.", inputs=None,
         outputs=None, equations=None, source_files=[], commits=[], commit_note=None, data_files=[], tests=[],
         specified_in="DECISIONS.md #44",
         rejection_reason="No data to identify transition probabilities; it would introduce event probabilities "
                          "(DECISIONS #44).",
         limitations=[]),
]


def rows():
    for m in MODULES:
        if m["status"] not in STATUSES:
            raise ValueError("Unknown module status")
        if m["status"] == "REJECTED" and not m["rejection_reason"]:
            raise ValueError("A rejected module needs a reason")
    return [dict(m) for m in MODULES]
