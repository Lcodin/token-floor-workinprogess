"""Publish parameter provenance from the same frozen catalogues used by the engine."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor.audit import load_comparisons


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def build():
    records = []

    def add(id_, unit, value, source, *, classification="ASSUMED", source_url=None,
            geography="Hypothetical reference deployment", coverage="2026-01 to 2036-12",
            transformation="Fixed within each specified case", retrieved=None,
            uncertainty="Illustrative design choice. No matched calibration.",
            sampling="fixed", **extra):
        records.append(dict(id=id_, classification=classification, unit=unit, value=value,
                            source=source, source_url=source_url, geography=geography,
                            coverage=coverage, transformation=transformation, retrieved=retrieved,
                            uncertainty=uncertainty, sampling=sampling, **extra))

    registry = read("config/m2_parameters.json")
    base = read("config/m2.json")
    tariff = next(s for s in read("data/processed/m1_1/source_manifest.json")
                  if s["key"] == "sm_2026-02")
    for key, (low, high, unit, meaning) in registry["settings"].items():
        context = {}
        if key == "rental_usd_gpu_hour":
            context = dict(classification="OBSERVED", source_url=tariff["url"],
                           geography="US-OR", coverage="February 2026 quote",
                           retrieved=tariff["retrieved"], transformation="ml.p5.48xlarge list quote divided by eight GPUs",
                           uncertainty="Regional on-demand alternative. Forward use holds list price fixed absent a specified shock.")
        add("m2." + key, unit, base[key], "config/m2.json", meaning=meaning,
            allowed_bounds=[low, high], **context)
    profile = next(r for r in load_comparisons() if r["id"] == base["profile_id"])
    for key, unit in {"output_tps_gpu": "output tokens/s/GPU", "p99_ttft_s": "seconds",
                      "p99_e2e_s": "seconds", "input_length": "input tokens/request",
                      "output_length": "output tokens/request", "concurrency": "requests",
                      "gpus": "GPUs", "precision": "format", "hardware": "accelerator"}.items():
        add("profile." + key, unit, profile[key], "data/processed/m1_2/gpt_oss_tail.csv + data/processed/m1_1/reference_costs.csv",
            classification="OBSERVED", source_url=profile["run"], geography="Benchmark site unverified",
            coverage=profile["workflow_start_utc"], retrieved="2026-12-02",
            transformation="Match record 95297 by ID and workflow, producer date 2026-02-25",
            uncertainty="One offered-load setting; no measurements of forward quality, joint tail or production utilization.")
    add("service.tail_limits", "seconds [p99 TTFT, p99 end-to-end]", [1, 10], "src/token_floor/m3.py")
    add("consumer.thresholds", "EUR/subscriber/30 days", [5, 10, 20, 100], "src/token_floor/households.py")
    add("consumer.cost_proximity", "fraction above required fee", [.1,.2,.3], "AGENTS.md")
    spec = read("config/m3.json")
    default = read("config/m2_2_events.json")["consumer_assumptions"]
    units = {"annual_speed_gain":"fraction/year", "pass_through":"fraction of cost change",
             "subscribers":"subscribers", "human_sessions":"sessions/subscriber/30 days",
             "agent_jobs":"jobs/subscriber/30 days", "margin":"fraction of revenue",
             "subscriber_elasticity":"absolute price elasticity", "eur_per_usd":"EUR/USD",
             "baskets_per_session":"baskets/human session", "baskets_per_job":"baskets/agent job"}
    for section in ("tiers", "scenarios"):
        for id_, row in spec[section].items():
            for key, value in row.items():
                if key not in ("label", "events", "structural"):
                    add(f"{section}.{id_}.{key}", units.get(key, "EUR/subscriber/30 days (real 2026, net of VAT)"),
                        value, "config/m3.json")
            for key, value in row.get("structural", {}).items():
                add(f"{section}.{id_}.{key}", "real fraction/yr" if key == "capital_rate" else registry["settings"][key][2],
                    value, "config/m3.json",
                    transformation=("Real pre-tax cost of capital (outputs are real 2026 EUR). Fisher-adjusted at 2% "
                                    "inflation from the DECISIONS #17 nominal labels: hyperscaler 6-8% -> 3.9-5.9%, "
                                    "neocloud 10-13% -> 7.8-10.8%; scarcity takes a neocloud-plus premium.")
                    if key == "capital_rate" else "Fixed within each specified case",
                    uncertainty="ASSUMED scenario label, not an estimate of any firm's cost of capital. Observed debt "
                                "points: Meta Hyperion SPV 6.58% yield at issue (nominal), CoreWeave 2030 notes 9.25% coupon (nominal).")
    for key in ("eur_per_usd","baskets_per_session","baskets_per_job"):
        context = {}
        if key == "eur_per_usd":
            context = dict(transformation="Real exchange rate at 2026 prices: held constant under relative PPP, so USD "
                                          "costs at 2026 prices convert to real 2026 EUR.",
                           uncertainty="ASSUMED. Relative PPP is a scenario convention, not an FX forecast.")
        add("consumer." + key, "EUR/USD (real, 2026 prices)" if key == "eur_per_usd" else units[key],
            default[key], "config/m2_2_events.json", **context)
    for id_, row in spec["events"].items():
        for key in ("start_month","duration_months","ramp_months","recovery_months","persistence"):
            add(f"events.{id_}.{key}", "fraction" if key=="persistence" else "months",
                row[key], "config/m3.json", transformation="M2 event envelope; null duration denotes an ongoing event.")
        for key, value in row["severity"].items():
            unit = registry["shocks"].get(key, [None,None,{"pipeline_nodes_added":"nodes",
                                                           "capital_rate_added":"real fraction/yr added to capital_rate"}
                                                .get(key,"EUR/subscriber/30 days")])[2]
            add(f"events.{id_}.{key}", unit, value, "config/m3.json",
                uncertainty="Hypothetical intervention; no causal coefficient or event frequency established."
                + (" Applied to the whole owned fleet's amortization (no vintages): an upper bound."
                   if key == "capital_rate_added" else ""))
    v2(add, spec)
    eia = read("data/raw/m3/manifest.json")
    add("eia_or_industrial_price", "nominal USD/kWh", None, "data/raw/m3/manifest.json",
        classification="OBSERVED", source_url=eia["source_url"], geography="US-OR", coverage=eia["coverage"],
        retrieved=eia["retrieved_at"], sampling="observed levels within a selected historical block",
        transformation="Divide cents/kWh by 100, deflate by CPI-U. Each window is used as a real relative path: (price/CPI)(year k) / (price/CPI)(first year) multiplies the M3 electricity anchor energy_usd_kwh (0.082, Oregon 2025, config/m3.json structural_defaults). Vectors in data/processed/m3/energy_windows.json.",
        uncertainty=eia["uncertainty"])
    cpi = read("data/raw/m3/cpi_manifest.json")
    add("cpi_u_annual", "index 1982-84=100", None, "data/raw/m3/cpi_manifest.json", classification="OBSERVED",
        source_url=cpi["source_url"], geography="US", coverage=cpi["coverage"], retrieved=cpi["retrieved_at"],
        sampling="deflator of the sampled window (moves with it)",
        transformation="FRED annual average of monthly CPI-U; a blank source year stays missing and excludes its windows. FRED leaves 2025 blank (October 2025 unpublished); BLS computes its 2025 annual average from the 11 published months, not frozen here.",
        uncertainty="National urban consumer prices, not an electricity-specific or Oregon deflator.")
    add("historical_window_start", "source calendar year", list(range(2001,2015)), "data/processed/m3/energy_windows.json",
        geography="US-OR", coverage="2001–2024 replayed on 2026–2036",
        sampling="exact enumeration of 14 starts (default) or uniform draws with replacement",
        transformation="All admissible contiguous eleven-year windows. Same draw in paired cases.",
        uncertainty="Overlapping windows preserve dependence and trend. Equal design weights have no predictive interpretation.")
    return {"model_version":spec["model_version"], "parameters":records}


def v2(add, spec):
    """M3 model v2 parameters (DECISIONS #29-#38). Retrieval dates are the dates QuantBuilder checked the source."""
    d = spec["defaults"]
    eia = read("data/raw/m3/manifest.json")
    ens = spec["ensemble"]
    add("m3.energy_usd_kwh", "USD/kWh: 2025 nominal value used as the 2026 real anchor (ASSUMED use)",
        spec["structural_defaults"]["energy_usd_kwh"],
        "data/raw/m3/eia_oregon_industrial.json", classification="OBSERVED", source_url=eia["source_url"],
        geography="US-OR", coverage="2025 annual average (industrial sector)", retrieved=eia["retrieved_at"],
        transformation="8.20 cents/kWh / 100 (OBSERVED 2025 nominal level). Using it unchanged as the real 2026 "
                       "anchor of every scenario is an ASSUMED use; analogue windows scale it.",
        uncertainty="Retail sector average, not a procurement contract; one state.")
    add("m3.energy_usd_kwh_high", "USD/kWh (2026 prices)", 0.12, "config/m2.json",
        transformation="M2 default kept as the high sensitivity value.")
    add("m3.anchor_indexation", "category", d["anchor_indexation"], "config/m3.json",
        transformation="nominal_sticky (default): nominal sticker fixed, real value erodes with HICP; real_constant: "
                       "indexed; step_reset: sticker resets to the real anchor once real erosion exceeds the threshold.",
        uncertainty="ASSUMED pricing convention; no observed AI-subscription repricing history (DATA_GAPS M2.1).")
    add("m3.hicp", "fraction/yr", d["hicp"], "https://www.ecb.europa.eu/mopo/strategy/html/index.en.html",
        source_url="https://www.ecb.europa.eu/mopo/strategy/html/index.en.html", geography="Euro area",
        retrieved="2026-12-04", transformation="ECB medium-term HICP target used as a constant path; price index "
                                              "(1+hicp)^(month/12), January 2026 = 1.",
        uncertainty="ASSUMED path equal to the target, not a forecast.")
    add("m3.hicp_stress", "fraction/yr", 0.03, "config/m3.json#ensemble", geography="Euro area",
        sampling="enumerated", uncertainty="ASSUMED stress path.")
    add("m3.step_reset_threshold", "fraction of real anchor", d["step_reset_threshold"], "config/m3.json")
    add("m3.anchor_tax_basis", "category", d["anchor_tax_basis"], "config/m3.json",
        transformation="EUR anchors and thresholds are net of VAT; gross sticker = net x (1 + VAT).")
    add("m3.vat_rate_es", "fraction", d["vat_rate"],
        "https://administracion.gob.es/pag_Home/Tu-espacio-europeo/derechos-obligaciones/empresas/impuestos/IVA/tipos-exenciones.html",
        classification="OBSERVED",
        source_url="https://administracion.gob.es/pag_Home/Tu-espacio-europeo/derechos-obligaciones/empresas/impuestos/IVA/tipos-exenciones.html",
        geography="ES (peninsula and Balearics; IGIC in the Canary Islands)", coverage="Statutory general rate, Ley 37/1992 art. 90.Uno",
        retrieved="2026-12-04", transformation="Used only to compare gross observed stickers with net anchors.",
        uncertainty="Statutory rate. Not used in model arithmetic.")
    add("context.google_ai_pro_es_net", "EUR/month net of VAT", round(21.99 / 1.21, 2), "data/processed/m2_1/prices.csv",
        classification="ESTIMATED", geography="ES", coverage="2025-10-07",
        transformation="Observed gross sticker 21.99 EUR (row Google/Gemini/Google AI Pro|ES|2025-10-07) / 1.21.",
        uncertainty="Tax treatment of the page is unstated in the panel; gross assumed.")
    add("context.low_tier_usd8", "USD/month", [8, 8], "data/processed/m2_1/prices.csv", classification="OBSERVED",
        geography="US / USD reference", coverage="ChatGPT Go 2026-01-16; X Subscription Plus 2026-10-12",
        transformation="Panel rows OpenAI/ChatGPT/Go|US|2026-01-16 and xAI/The X Subscription/Plus|USD reference|2026-10-12.",
        uncertainty="Context for a contestable low tier only; not calibration targets; USD not converted.")
    add("m3.pricing_regime", "category", d["pricing_regime"], "config/m3.json",
        transformation="sticky: additive two-sided pass-through on the indexed anchor (v1 mechanism); "
                       "contestable_low_tier: explicit entrant, posted = (baskets x unit cost + entrant overhead) x (1+m), "
                       "margin 0, same unit-cost path, right-sized fleet, no resale shortfall; "
                       "proportional: anchor x (c_t/c_0)^rho, no theoretical basis when inference < 10% of price.")
    add("m3.contestable_markup", "fraction", [p["contestable_markup"] for p in ens["pricing"] if "contestable_markup" in p],
        "config/m3.json#ensemble", sampling="enumerated", uncertainty="ASSUMED grid; no observed entrant margin.")
    add("m3.proportional_rho", "elasticity of price to unit cost", d["proportional_rho"], "config/m3.json",
        uncertainty="ASSUMED; sensitivity only, excluded from the ensemble.")
    add("m3.resale", "category", d["resale"], "config/m3.json",
        transformation="discount: spare capacity sold at (1-d) x unit cost; market: d = max(0, 1 - min(c, P_inv(Q_spare))/c) "
                       "on the M2 inverse demand curve shared with subscribers. Shortfall min(d x c, c - marginal x FX) x spare "
                       "is charged to subscribers; spare = min(max(0, planned_load x capacity - basket), planned_load x "
                       "capacity x node_share) for a right-sized fleet (DECISIONS #39-#42).")
    add("m3.resale_discount", "fraction of unit cost", [r["resale_discount"] for r in ens["resale"] if "resale_discount" in r],
        "config/m3.json#ensemble", sampling="enumerated", uncertainty="ASSUMED; no secondary-market inference capacity price series (DATA_GAPS).")
    add("m3.overhead_multiplier", "multiple of tier overhead", ens["overhead_multiplier"], "config/m3.json#ensemble",
        sampling="enumerated",
        transformation="Mainstream EUR 1/2/4; premium EUR 2.5/5/10 per subscriber-month.")
    add("context.netflix_non_content_opex", "USD/member-month", round(7544888 / ((260.28 + 301.63) / 2) / 12 / 1000, 4),
        "Netflix Q4 2024 shareholder letter exhibit 99.1",
        classification="ESTIMATED", source_url="https://www.sec.gov/Archives/edgar/data/1065280/000106528025000033/ex991_q424.htm",
        geography="Global", coverage="FY2024", retrieved="2026-12-04",
        transformation="(Sales and marketing 2,917,554 + Technology and development 2,925,295 + G&A 1,702,039) kUSD = "
                       "7,544,888 kUSD over the endpoint average of paid memberships (260.28m, 301.63m) = 280.955m, / 12.",
        uncertainty="Different industry and scale; supports the EUR 2 mainstream overhead order of magnitude only. "
                    "Excludes payment processing in cost of revenues.")
    add("context.stripe_eea_card_fee", "[fraction of charge, EUR per charge]", [0.015, 0.25], "Stripe pricing (Ireland)",
        classification="OBSERVED", source_url="https://stripe.com/ie/pricing", geography="EEA standard cards",
        coverage="Pricing page checked 2026-12-04", retrieved="2026-12-04",
        transformation="Payment cost of a fee F: 0.015 F + 0.25. EUR 0.325 at EUR 5, 0.40 at 10, 0.55 at 20.",
        uncertainty="List price; negotiated rates differ. Context for break-even overhead, not added to the account.")
    add("m3.fleet_sizing", "category", d.get("fleet_sizing", "right_sized"), "config/m3.json",
        transformation="right_sized (default): the operator provisions whole nodes at the planned load and resells the "
                       "exact whole-node spare per subscriber = min(n x node, planned_load x capacity) - baskets, "
                       "n = ceil(baskets / node), node = planned_load x one node's capacity per subscriber (Owned and "
                       "Rental); fleet_not_right_sized: the whole idle fleet must be resold (sensitivity variant only, "
                       "excluded from headlines).",
        uncertainty="ASSUMED operator behaviour (DECISIONS #39, exact whole-node formula DECISIONS #46).")
    add("m3.entrant_overhead", "EUR/subscriber/30 days (real 2026)", d.get("entrant_overhead"), "config/m3.json",
        transformation="Null = the setting's overhead grid value (x0.5/1/2 of tier overhead) is also the entrant's "
                       "overhead. Entrant margin 0; markup m on cost.",
        uncertainty="ASSUMED entrant; no observed EUR low-tier cost (DECISIONS #41).")
    add("m3.model_rd_eur", "EUR/subscriber/30 days (real 2026)", None, "config/m3.json",
        transformation="Null: unidentified and excluded from the sustainable fee; sensitivity sets 1 and 3 EUR.",
        uncertainty="Model research and training cost per subscriber is not observed for any provider.")
    add("context.debt_meta_hyperion_spv", "nominal yield at issue, fraction", 0.0658,
        "Press lead (Fortune, 2025-10-31); primary offering document not retrieved",
        classification="ASSUMED",
        source_url="https://fortune.com/2025/10/31/metas-27-billion-bet-turns-ai-compute-into-wall-streets-hottest-new-investment/",
        geography="US", coverage="Beignet SPV notes, issued October 2025", retrieved="2026-12-04",
        transformation="Press-reported yield, not a coupon. Context for the real capital-rate labels only.",
        uncertainty="Press lead from a secondary source, not verified against the primary filing; one deal.")
    add("context.debt_coreweave_notes", "nominal coupon, fraction", [0.09, 0.0925], "CoreWeave Inc. FY2025 Form 10-K",
        classification="OBSERVED",
        source_url="https://s205.q4cdn.com/133937190/files/doc_financials/2025/q4/CoreWeave-Inc-FY25-10-K-7.pdf",
        geography="US", coverage="CoreWeave senior notes", retrieved="2026-12-03",
        transformation="Verified coupons (DECISIONS #17; cited in reports/memos/2026-12-03_economist_rates_capital.md). "
                       "Context for the real capital-rate labels.",
        uncertainty="Issuer-specific.")
    from token_floor import frontier
    for dim in frontier.DIMENSIONS:
        add("m3_1.sweep." + dim["id"], dim["unit"], [dim["low"], dim["high"]], "src/token_floor/frontier.py",
            sampling="swept_sobol",
            transformation=f"Swept range [low, high] by {frontier.N_POINTS} deterministic unscrambled Sobol points "
                           "(uniform design measure; scenario discovery, not a distribution; DECISIONS #45).",
            uncertainty="ASSUMED range. Shares of the swept box are not probabilities.")
    add("m3.ensemble_grid", "settings per scenario x basis x tier",
        len(ens["pricing"]) * len(ens["resale"]) * len(ens["overhead_multiplier"]), "config/m3.json#ensemble",
        sampling="enumerated",
        transformation=ens["design"],
        uncertainty="Grid shares depend on which values were declared; no probabilities.")


if __name__ == "__main__":
    (ROOT / "config/m3_evidence.json").write_bytes((json.dumps(build(), indent=2) + "\n").encode())
