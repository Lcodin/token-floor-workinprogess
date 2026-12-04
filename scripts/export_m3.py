"""Build the version 1 static quantitative interface from frozen, local inputs."""
import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor import m3

METRICS = ("unit_cost_eur", "sustainable_fee_eur", "commercial_fee_eur",
           "capacity_baskets", "requested_baskets", "sessions_served", "jobs_served", "equilibrium_usd_per_basket")
PRICES = METRICS[:3]
UNITS = {
    "unit_cost_eur": "EUR per matched basket at the 2026 price level",
    "sustainable_fee_eur": "net EUR/subscriber/30 days at the 2026 price level",
    "commercial_fee_eur": "net EUR/subscriber/30 days at the 2026 price level",
    "inference_eur": "EUR/subscriber/30 days at the 2026 price level",
    "overhead_eur": "EUR/subscriber/30 days at the 2026 price level",
    "capacity_baskets": "matched baskets/subscriber/30 days",
    "requested_baskets": "matched baskets/subscriber/30 days",
    "sessions_served": "human sessions/subscriber/30 days",
    "jobs_served": "agent jobs/subscriber/30 days",
    "equilibrium_usd_per_basket": "USD per matched basket at the 2026 price level, theoretical shadow price",
}
MODEL_SOURCES = ["config/m3.json", "config/m2.json", "config/m2_2_events.json",
                 "data/processed/m3/energy_windows.json", "data/processed/m1_2/gpt_oss_tail.csv",
                 "data/processed/m1_1/reference_costs.csv"]
CAUTION = ("Spreads describe a finite library of 14 historical electricity analogues (CPI-deflated, equal ASSUMED "
           "weights) under fixed scenario assumptions. They are not probabilities of future prices; scenario choice "
           "dominates. Values are at the 2026 price level: every input is held at its 2026 value. Years are "
           "December snapshots.")
PANEL = ROOT / MODEL_SOURCES[3]
HISTORY_DIR = ROOT / "data/processed/m2_1"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def csv_rows(name):
    with (HISTORY_DIR / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def historical():
    prices = {r["id"]: r for r in csv_rows("prices.csv")}
    sources = {r["source"]: r for r in csv_rows("sources.csv")}
    access = defaultdict(list)
    for row in csv_rows("access.csv"):
        allowance = {k: v or None for k, v in row.items() if k != "id"}
        # Keep the page's wording; a numeric amount only when the page states a single number.
        allowance["amount_as_stated"] = allowance["amount"]
        try:
            allowance["amount"] = None if allowance["amount"] is None else float(allowance["amount"])
        except ValueError:
            allowance["amount"] = None
        access[row["id"]].append(allowance)
    rows = []
    for obs in csv_rows("observations.csv"):
        p = prices.get(obs["id"], {})
        s = sources[obs["source"]]
        rows.append(dict(id=obs["id"], plan_id=obs["plan_id"], date=obs["date"],
                         effective_date=obs["effective_date"] or None, region=obs["region"],
                         amount=float(p["amount"]) if p else None, currency=p.get("currency"),
                         frequency=p.get("frequency"), price_basis=p.get("price_basis"),
                         tax=s["tax"] or None, source_id=obs["source"],
                         source=s["archive_url"] or s["url"], retrieved=s["retrieved"],
                         confidence=s["confidence"], classification=s["provenance"],
                         notes=obs["notes"] or None, access=access[obs["id"]]))
    return rows


def summary(values):
    data = sorted(v for v in values if v is not None)

    def percentile(q):
        if not data:
            return None
        index = (len(data) - 1) * q
        lo, hi = math.floor(index), math.ceil(index)
        return data[lo] + (data[hi] - data[lo]) * (index - lo)

    return dict(n=len(data), mean=fmean(data) if data else None, min=data[0] if data else None,
                p05=percentile(.05), p50=percentile(.5), p95=percentile(.95), max=data[-1] if data else None)


def annually(months):
    return [r for r in months if r["month"].endswith("-12")]


ANNUAL_FIELDS = ("year", *METRICS, "full_service", "fee_premium_fraction", "cost_proximity", "substitutability")
BANDS = ("10", "20", "30")


def build(config, panel, count, seed, path_limit, evidence, geography):
    """count=None enumerates every library window once (exact, default); an integer draws that many windows."""
    if (count is not None and count < 1) or (path_limit is not None and path_limit < 0):
        raise ValueError("count must be positive and path-limit nonnegative")
    rows = defaultdict(list)
    rows["historical_prices"] = historical()
    rows["evidence"] = evidence["parameters"]
    rows["scenarios"] = [dict(id=k, scenario_id=k, **v, classification="ASSUMED") for k,v in config["scenarios"].items()]
    rows["tiers"] = [dict(id=k, tier_id=k, **v, classification="ASSUMED") for k,v in config["tiers"].items()]
    graph(rows, config, geography)
    reference = "balanced" if "balanced" in config["scenarios"] else next(iter(config["scenarios"]))
    for scenario in config["scenarios"]:
        for basis in ("Owned", "Rental"):
            for tier in config["tiers"]:
                dim = dict(scenario_id=scenario, basis=basis, tier_id=tier)
                simulation = dict(count=count, seed=seed, panel=panel)
                base = list(m3.simulate(config, scenario, basis, tier, **simulation))
                total = len(base)
                targets = defaultdict(Counter)
                summaries = {}
                sample = []
                distinct = {}
                for i, months in base:
                    window = months[0]["window_id"]
                    if window not in summaries:
                        summaries[window] = m3.threshold_summary(months)
                    for target in summaries[window]:
                        key = (target["measure"], target["threshold_eur"])
                        payload = {k:v for k,v in target.items() if k not in ("measure","threshold_eur")}
                        targets[key][json.dumps(payload, sort_keys=True)] += 1
                    annual = annually(months)
                    sample.append(annual)
                    if path_limit is None or i < path_limit:
                        # Draws that replay the same historical window give identical paths: export each
                        # distinct path once with its draw multiplicity (exactly equivalent, far smaller).
                        if window not in distinct:
                            distinct[window] = dict(**dim, path_index=i, window_id=window, draws=0,
                                annual=[{k:r[k] for k in ANNUAL_FIELDS} for r in annual])
                            rows["paths"].append(distinct[window])
                        distinct[window]["draws"] += 1
                for (measure, threshold), histories in targets.items():
                    rows["thresholds"].append(dict(**dim, measure=measure, threshold_eur=threshold,
                        count=total, histories=[dict(**json.loads(k), draws=n) for k,n in sorted(histories.items())]))
                for points in zip(*sample, strict=True):
                    year = points[0]["year"]
                    metrics = {k:summary(r[k] for r in points) for k in METRICS}
                    record = dict(**dim, year=year, snapshot_month=f"{year}-12", metrics=metrics, count=total,
                                  full_service_draws=sum(r["full_service"] is True for r in points),
                                  unknown_service_draws=sum(r["full_service"] is None for r in points),
                                  # AGENTS.md M3: posted fee within 10/20/30% above the sustainable fee with full
                                  # service (availability). Substitutability is unidentified: null.
                                  cost_proximity_draws={b: sum(r["cost_proximity"][b] is True for r in points)
                                                        for b in BANDS},
                                  cost_proximity_unknown_draws=sum(r["cost_proximity"]["10"] is None for r in points),
                                  substitutability=None)
                    rows["trajectories"].append(record)
                    if year in (2026, 2036):
                        rows["overview"].append(record)
                    if year == 2036:
                        for k in PRICES:
                            frequencies = Counter(r[k] for r in points if r[k] is not None)
                            rows["distributions"].append(dict(**dim, year=year, metric=k, count=total,
                                support=[dict(value=x,draws=n) for x,n in sorted(frequencies.items())]))
                    components = sorted(set().union(*(r["costs_eur_per_basket"] for r in points)))
                    rows["cost_breakdown"].append(dict(**dim, year=year,
                        components_eur_per_basket={k:summary(r["costs_eur_per_basket"].get(k) for r in points)["mean"]
                                                  for k in components},
                        subscriber_account={k:summary(r[k] for r in points)["mean"]
                                            for k in ("inference_eur","overhead_eur","margin","sustainable_fee_eur")}))
                if scenario == reference:
                    for event_id in config["events"]:
                        adjusted = m3.simulate(config,scenario,basis,tier,extra_events=[event_id],**simulation)
                        impacts(rows, dim, event_id, sample, adjusted)
                    sensitivity(rows, dim, config)
                    if basis == "Owned":
                        convergence(rows, dim, config, panel, seed)
    return rows


def impacts(rows, dim, event_id, sample, adjusted):
    per_year = defaultdict(lambda: defaultdict(list))
    for (i, months), baseline in zip(adjusted, sample, strict=True):
        for before, after in zip(baseline, annually(months), strict=True):
            if (before["window_id"], before["month"]) != (after["window_id"], after["month"]):
                raise ValueError("Shock comparison requires identical historical draws and dates")
            for metric in (*PRICES, "capacity_baskets","sessions_served","jobs_served","equilibrium_usd_per_basket"):
                a,b = before[metric],after[metric]
                if a is None or b is None:
                    continue
                per_year[before["year"]][metric].append((a,b,b-a,100*(b-a)/a if a else None))
    for year in range(2026,2037):
        values = {}
        for metric in (*PRICES,"capacity_baskets","sessions_served","jobs_served","equilibrium_usd_per_basket"):
            pairs = per_year[year][metric]
            values[metric] = dict(zip(("baseline","adjusted","absolute_delta","percent_delta"),
                                      [summary(items)["mean"] for items in zip(*pairs)] if pairs else [None]*4))
            values[metric]["n_pairs"] = len(pairs)
            values[metric]["n_percent"] = sum(pair[3] is not None for pair in pairs)
        rows["event_impacts"].append(dict(**dim,event_id=event_id,year=year,metrics=values))


def sensitivity(rows, dim, config):
    args = (config,dim["scenario_id"],dim["basis"],dim["tier_id"])
    control = m3.run_path(*args)[-1]
    for key,value in (("annual_speed_gain",0),("pass_through",0),("margin",.3),("life_years",3)):
        treated = m3.run_path(*args,overrides={key:value})[-1]
        rows["sensitivity"].append(dict(**dim, year=2036, parameter=key, assumed_value=value,
            control="Deterministic path at the ASSUMED baseline electricity price (no historical window replay)",
            baseline={k:control[k] for k in PRICES}, adjusted={k:treated[k] for k in PRICES}))


def convergence(rows, dim, config, panel, seed):
    """Seeded with-replacement sampler versus the exact equal-weight library mean (sampling error only)."""
    field = "sustainable_fee_eur"
    args = (config,dim["scenario_id"],dim["basis"],dim["tier_id"])
    exact = {w["start_year"]: m3.run_path(*args,annual_inputs=w)[-1][field] for w in panel["windows"]}
    target = fmean(exact.values())
    for n in (1, 16, 256, 4096):
        estimate = fmean(exact[w["start_year"]] for w in m3.draw_windows(panel, n, seed))
        rows["convergence"].append(dict(**dim, year=2036, metric=field, n=n, seed=seed, estimate=estimate,
            exact_finite_mean=target, library_size=len(exact), absolute_error=abs(estimate-target)))


def graph(rows, config, geography):
    rows["geographic_nodes"] = list(geography)
    real_nodes = {r["id"]:r for r in geography}
    for event_id,event in config["events"].items():
        node_ids = []
        edge_ids = []
        source = "config/m3.json#events/" + event_id
        for n,label in enumerate(event["mechanism"]):
            node_id = f"{event_id}.stage.{n}"
            rows["geographic_nodes"].append(dict(id=node_id, label=label, country=None,
                region=None, latitude=None, longitude=None, coordinate_basis=None,
                category="scenario_transmission_stage", variables=list(event["severity"]) if n == 0 else [],
                source=source, observation_date=None, classification="ASSUMED",
                limitations="Logical stage in the conditional experiment. Physical location is unspecified."))
            node_ids.append(node_id)

        def edge(origin,destination,mechanism,sources,context=False):
            eid = event_id + ":" + origin + ">" + destination
            edge_ids.append(eid)
            rows["causal_edges"].append(dict(id=eid,origin=origin,destination=destination,
                event_id=event_id,direction="origin_to_destination", mechanism=mechanism,
                role="hypothetical_geographic_context" if context else "model_transmission",
                estimated_magnitude=None, lag_months=None,
                duration_months=None,uncertainty="Scenario hypothesis. No identified causal coefficient.",
                evidence=sources,classification="ASSUMED",scenario_ids=list(config["scenarios"])))
        for origin,destination in zip(node_ids,node_ids[1:]):
            edge(origin,destination," → ".join(event["mechanism"][node_ids.index(origin):node_ids.index(destination)+1]),[source])
        locations = []
        if event_id == "export_restrictions":
            locations = ["netherlands","taiwan","oregon"]
            for origin,destination in zip(locations,locations[1:]):
                edge(origin,destination,"Illustrative equipment-to-fabrication-to-serving dependency. Shipment route and customer identity unknown.",
                     [real_nodes[origin]["source"],real_nodes[destination]["source"],source],True)
        elif event_id == "electricity":
            locations = ["oregon"]
        if locations:
            edge(locations[-1],node_ids[0],"Conditional application to the illustrative Oregon serving case.",
                 [source,real_nodes[locations[-1]]["source"]],True)
        rows["events"].append(dict(id=event_id,**event,classification="ASSUMED",
                                  geographic_node_ids=locations,stage_node_ids=node_ids,edge_ids=edge_ids))


def write_json(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    # One row per line keeps the static payload compact and allows meaningful diffs.
    if "rows" in obj and "dataset" in obj:
        header = {k:v for k,v in obj.items() if k != "rows"}
        prefix = json.dumps(header,ensure_ascii=False,allow_nan=False,indent=2)[:-1]
        lines = [json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(",",":")) for r in obj["rows"]]
        body = prefix.rstrip()+',\n  "rows":[\n'+',\n'.join(lines)+'\n  ]\n}\n'
    else:
        body = json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+"\n"
    path.write_bytes(body.encode("utf-8"))


def publish(args):
    config = m3.settings(args.config)
    panel = read(PANEL)
    evidence_path = ROOT / "config/m3_evidence.json"
    geography_path = ROOT / "config/m3_geography.json"
    rows = build(config,panel,args.count,args.seed,args.path_limit,read(evidence_path),read(geography_path))
    evidence = "config/m3_evidence.json"
    sources = {
        "historical_prices":[f"data/processed/m2_1/{f}.csv" for f in ("observations","prices","sources","access")],
        "geographic_nodes":["config/m3_geography.json","config/m3.json"],
        "causal_edges":["config/m3_geography.json","config/m3.json"],
        "evidence":[evidence],
    }
    inputs = set(MODEL_SOURCES + [p for paths in sources.values() for p in paths])
    inputs.update(("config/m2_parameters.json","data/raw/m3/manifest.json","data/raw/m3/cpi_manifest.json"))
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    library = len(panel["windows"])
    rows["metadata"] = [dict(seed=args.seed, mode="exact" if args.count is None else "sampled",
        simulation_count=library if args.count is None else args.count,
        path_limit=args.path_limit if args.path_limit is not None else (library if args.count is None else args.count),
        sampling_frame=panel["series_id"], deflator="CPIAUCNS", library_size=library, baseline_commit="72c7243",
        scenario_ids=list(config["scenarios"]),tier_ids=list(config["tiers"]), input_sha256={
            p:digest(args.config if p == MODEL_SOURCES[0] else ROOT/p) for p in sorted(inputs)},
        configuration_name=args.config.name, annual_sampling="December monthly snapshot", horizon=[2026,2036],
        datasets=sorted(set(rows)|{"metadata","paths"}), historical_predictive_validation="INCONCLUSIVE",
        sources_of_uncertainty=["CPI-deflated electricity analogue selection (owned fleet only)"], unweighted_scenarios=True)]
    rows.setdefault("paths",[])
    special_units = {
        "historical_prices":{"amount":"nominal monthly price in row currency, tax as stated","access":"native units and resets"},
        "geographic_nodes":{"latitude":"decimal degrees north","longitude":"decimal degrees east"},
        "events":{"start_month":"months after January 2026","duration_months":"months; null denotes open-ended hold",
                  "persistence":"fraction of peak after recovery","severity":"per channel (config/m2_parameters.json); pipeline_nodes_added in nodes"},
        "causal_edges":{"lag_months":"months","duration_months":"months","estimated_magnitude":"unidentified"},
        "thresholds":{"threshold_eur":UNITS["commercial_fee_eur"],"draws":"conditional replicate count","dates":"YYYY-MM"},
        "evidence":{"unit":"per parameter"},
        "scenarios":{"annual_speed_gain":"annual fraction","pass_through":"fraction","scarcity_surcharge":UNITS["commercial_fee_eur"]},
        "tiers":{"anchor":UNITS["commercial_fee_eur"],"margin":"fraction","human_sessions":"sessions/subscriber/30 days","agent_jobs":"jobs/subscriber/30 days","overhead":UNITS["overhead_eur"],"subscribers":"people","subscriber_elasticity":"dimensionless absolute elasticity","premium_eur":UNITS["commercial_fee_eur"],"wtp_ceiling":UNITS["commercial_fee_eur"],"subsidy_eur":UNITS["commercial_fee_eur"]},
        "cost_breakdown":{"components_eur_per_basket":UNITS["unit_cost_eur"],"margin":"fraction",**UNITS},
        "metadata":{"seed":"integer","simulation_count":"draws per case","horizon":"calendar years"},
        "sensitivity":{"annual_speed_gain":"annual fraction","pass_through":"fraction","margin":"fraction","life_years":"years",**UNITS},
        "event_impacts":{"percent_delta":"percent relative to same-draw baseline","absolute_delta":"underlying metric unit",**UNITS},
    }
    cautions = {
        "historical_prices":"Irregular dated quotes. Starting prices are lower bounds. Source-specific service, tax and region qualifiers apply.",
        "geographic_nodes":"Coordinate basis identifies regional or site display anchors. Scenario stages have null coordinates.",
        "causal_edges":"Hypothetical geographic routes lack matched shipment evidence. Numerical propagation uses only configured channels.",
        "evidence":"Parameter classifications apply separately to measurements and to their use as scenario inputs.",
    }
    schema_map = datasets_schemas(config["model_version"])
    if set(rows) != set(schema_map):
        raise ValueError(f"Missing schema or dataset: {set(rows)^set(schema_map)}")
    for name in sorted(rows):
        classification = ("OBSERVED" if name == "historical_prices" else "MIXED" if name in
                          ("geographic_nodes","evidence") else "ASSUMED" if name in
                          ("scenarios","tiers","events","causal_edges") else "ESTIMATED")
        payload = dict(schema_version="1",model_version=config["model_version"],dataset=name,
                       units=special_units.get(name,UNITS), provenance=sources.get(name,MODEL_SOURCES),
                       classification=classification,limitations=[cautions.get(name,CAUTION)],rows=rows[name])
        write_json(args.out/(name+".json"),payload)
        if args.schema_out:
            write_json(args.schema_out/(name+".schema.json"),schema_map[name])


if __name__ == "__main__":
    from m3_schemas import datasets_schemas
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=ROOT/"exports/v1")
    parser.add_argument("--config",type=Path,default=ROOT/"config/m3.json")
    parser.add_argument("--count",type=int,default=None,
                        help="Draws per case with replacement (default: exact enumeration of every window once)")
    parser.add_argument("--seed",type=int,default=20261204)
    parser.add_argument("--path-limit",type=int,default=None,
                        help="Draw-level paths to export per case (default: all draws, so quantiles are reproducible)")
    parser.add_argument("--schema-out",type=Path,help="Also emit JSON Schemas (contracts/schemas for release)")
    publish(parser.parse_args())

