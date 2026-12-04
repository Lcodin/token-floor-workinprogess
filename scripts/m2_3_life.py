"""Rebuild the M2.3 accounting-life sensitivity for a fixed workload on both cost bases."""
import json
import sys
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor.audit import load_comparisons
from token_floor.events import HORIZON_MONTHS, ScenarioSpec
from token_floor.households import feasibility
from token_floor.simulator import first_month_thresholds, load_config, month_label, run
from token_floor.structural import BASE, profile_from_row

LIVES = (3, 4, 5, 6)
CAPITAL_RATES = (0., .06, .08, .10, .13)
OUTPUT = ROOT / "data/processed/m2_3/life.json"


def build():
    profile = profile_from_row(next(row for row in load_comparisons() if row["id"] == BASE["profile_id"]))
    speeds, consumer, _, _ = load_config()
    rows = []
    for basis, life, rate, speed in product(("Owned", "Rental"), LIVES, CAPITAL_RATES, speeds.values()):
        cfg = {**BASE, "basis": basis, "life_years": life, "capital_rate": rate, "residual_fraction": 0.}
        records = run(ScenarioSpec(speed), profile, cfg, consumer, regimes=("Sticky pricing",))
        initial = records[0]
        fees = [feasibility(r.supply, r.workload, consumer.anchor, consumer.overhead, consumer.margin)["required_fee"]
                for r in records]
        thresholds = first_month_thresholds(records, consumer)["cost_feasible"]
        rows.append({
            "basis": basis, "life_years": life, "capital_rate_per_year": rate,
            "annual_speed_gain": speed.annual_speed_gain,
            "initial_eur_per_basket": initial.supply.eur_per_basket,
            "initial_required_eur_per_subscriber_month": fees[0],
            "final_required_eur_per_subscriber_month": fees[-1],
            "min_required_eur_per_subscriber_month": min(fees),
            "max_required_eur_per_subscriber_month": max(fees),
            "initial_capacity_baskets_per_subscriber_month": initial.supply.baskets_per_subscriber,
            "cost_feasible_by_fee_eur": {str(int(fee)): result for fee, result in thresholds.items()},
        })
    return {
        "scope": "Conditional scenario sensitivity using config/m2.json and config/m2_2_events.json.",
        "horizon": [month_label(0), month_label(HORIZON_MONTHS - 1)],
        "threshold_units": "Zero-based months since 2026-01. Infeasible spells after first reach have inclusive "
                           "endpoints. Null means no qualifying month within this horizon.",
        "profile_id": BASE["profile_id"],
        "assumptions": {
            "provenance": "ASSUMED", "events": [], "residual_fraction": 0.,
            "fixed_baskets_per_subscriber_month": consumer.workload.baskets,
            "workload_rebound": consumer.workload_rebound, "subscribers": consumer.subscribers,
            "eur_per_usd": consumer.eur_per_usd, "overhead_eur_per_subscriber_month": consumer.overhead,
            "target_margin": consumer.margin, "planned_load": BASE["planned_load"],
            "note": "The life and nominal pre-tax rate apply to owned equipment. Rental rows repeat the list "
                    "quote as paired controls. Accounting life changes the annuity. The fleet stays in service.",
        },
        "rows": rows,
    }


def main(output=OUTPUT):
    results = build()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(results, file, indent=2, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    main()
