"""M2.3 retrospective price-baseline replay and eligibility audit of the frozen M2.2 paths."""
from collections import defaultdict
from math import log
from pathlib import Path
from statistics import mean
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor.consumer_history import chronological_baselines, read_panel
from token_floor.events import HORIZON_MONTHS
from token_floor.simulator import month_label

MODEL_VINTAGE = "2026-12-03"


def errors(targets, prediction):
    pairs = [(r[prediction], r["actual"]) for r in targets if r[prediction] is not None]
    return {
        "targets": len(pairs),
        "mae_native_currency": mean(abs(p-a) for p, a in pairs) if pairs else None,
        "mean_signed_error_native_currency": mean(p-a for p, a in pairs) if pairs else None,
        "mean_absolute_log_error": mean(abs(log(p/a)) for p, a in pairs) if pairs else None,
    }


def validate(rows):
    listed = [r for r in rows if r["price"] is not None and r["price_basis"] == "list"]
    groups = defaultdict(list)
    for row in listed:
        key = (row["plan_id"], row["region"], row["currency"], row["tax"])
        groups[key].append(row)

    targets = []
    for (_, _, _, tax), group in sorted(groups.items()):
        group.sort(key=lambda r: r["date"])
        if len({r["date"] for r in group}) != len(group):
            raise ValueError("Duplicate observation date inside a price series")
        for i, target in enumerate(chronological_baselines(group)["targets"], start=1):
            prior, current = group[i-1], group[i]
            targets.append(dict(**target, training_dates=i, previous_id=prior["id"],
                                target_id=current["id"], target_source=current["source"], tax=tax))

    currencies = {}
    for currency in sorted({r["currency"] for r in listed}):
        fixed = [t for t in targets if t["currency"] == currency]
        paired = [t for t in fixed if t["trend"] is not None]
        currencies[currency] = {
            "list_price_rows": sum(r["currency"] == currency for r in listed),
            "persistence": errors(fixed, "constant"), "log_linear_trend": errors(paired, "trend"),
            "persistence_on_trend_targets": errors(paired, "constant"),
            "observed_changes": sum(t["actual"] != t["constant"] for t in fixed),
        }

    start, end = month_label(0), month_label(HORIZON_MONTHS-1)
    overlap = [r for r in listed if start <= r["date"][:7] <= end]
    euros = [r for r in overlap if r["currency"] == "EUR"]
    net = [r for r in euros if (r["tax"] or "").startswith("excluded")]
    after_freeze = [r for r in net if r["date"] > MODEL_VINTAGE]
    # This gate audits the frozen panel. A new qualifying observation requires a reviewed
    # plan-to-regime and workload match before it can enter any error calculation.
    if after_freeze:
        raise ValueError("New comparable price after the model vintage: review the plan and regime match")
    return {
        "input": "data/processed/m2_1 (sources, observations and witnessed monthly prices)",
        "method": "Retrospective rolling origin. Group fixed nominal list prices by plan, region, currency and reported tax basis. "
                  "Persistence needs one earlier date. The log-linear trend needs two, uses prior dates only and "
                  "is exported by the shared M2.1 baseline rounded to six decimal places. Errors use the reported forecasts. "
                  "Both baselines use the known observation date. Sources were assembled retrospectively.",
        "period": {"from": min(r["date"] for r in rows), "through": max(r["date"] for r in rows)},
        "coverage": {"plan_observations": len(rows), "unpriced": sum(r["price"] is None for r in rows),
                     "starting_prices": sum(r["price"] is not None and r["price_basis"] == "from" for r in rows),
                     "list_price_rows": len(listed), "series": len(groups),
                     "series_with_history": sum(len(g) > 1 for g in groups.values()),
                     "first_observations_without_prior": len(groups), "targets": len(targets)},
        "by_currency": currencies,
        "targets": targets,
        "structural_eligibility": {
            "model_vintage": MODEL_VINTAGE, "scenario_horizon_months": [start, end],
            "nominal_fee_funnel": {"exact_list_price": len(listed), "in_simulated_months": len(overlap),
                                   "also_eur": len(euros), "also_documented_ex_tax": len(net),
                                   "also_after_model_vintage": len(after_freeze)},
            "euro_overlap_observations": [dict(id=r["id"], source=r["source"], tax=r["tax"]) for r in euros],
            "list_rows_after_model_vintage_any_currency": sum(r["date"] > MODEL_VINTAGE for r in listed),
            "nominal_fee_scorable": 0, "nominal_fee_mae_eur": None,
            "provider_cost_scorable": 0, "sustainable_fee_scorable": 0,
            "verdict": "INCONCLUSIVE",
            "reasons": ["M2.2 generates illustrative EUR net monthly prices under assumed commercial regimes. "
                        "A common date alone cannot establish matching tax, currency, plan, bundle, regime and as-of inputs.",
                        "The panel measures posted subscription quotes. It supplies no matched provider cost per basket, "
                        "realized workloads, operating margins or audited sustainable fees.",
                        "The model was built after the illustrative January 2026 start. Dates before freezing the model "
                        "cannot act as prospective holdouts for that model."],
        },
    }


def main(out=ROOT / "data/processed/m2_3/validation.json"):
    result = validate(read_panel())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
