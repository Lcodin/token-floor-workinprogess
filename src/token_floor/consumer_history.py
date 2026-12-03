"""Point-in-time comparisons within documented plan observations."""
import csv
from datetime import date
from pathlib import Path

PANEL = Path(__file__).resolve().parents[2] / "data/processed/m2_1"


def read_panel(folder=PANEL):
    def read(name):
        with (folder / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))
    sources = {r["source"]: r for r in read("sources")}
    prices = {r["id"]: r for r in read("prices")}
    access = {}
    for row in read("access"):
        access.setdefault(row["id"], []).append(row)
    result = []
    for row in read("observations"):
        price = prices.get(row["id"], {})
        result.append(dict(**row, url=sources[row["source"]]["url"], price=float(price["amount"]) if price else None,
                           currency=price.get("currency"), access=access.get(row["id"], [])))
    return sorted(result, key=lambda row: (row["date"], row["id"]))


def bundle(rows, price, currency, region):
    return [r for r in rows if (r["price"], r["currency"], r["region"]) == (price, currency, region)]


def access_price(rows, day, region, currency, capability, unit, reset, minimum, service):
    """Minimum witnessed monthly fee among offers documenting the entire contract."""
    if minimum <= 0:
        raise ValueError("A positive allowance is required")
    fees = []
    for row in rows:
        if (row["date"], row["region"], row["currency"]) != (day, region, currency):
            continue
        for item in row["access"]:
            if (item["capability"], item["unit"], item["reset"], item["service"]) != (capability, unit, reset, service):
                continue
            if item["allowance"] == "documented unlimited" or (
                    item["allowance"] == "numerical" and float(item["amount"]) >= minimum):
                fees.append(row["price"])
    return min(fees, default=None)


def diffusion(rows, capability, premium, cheaper, start, last_checked):
    """Named-feature rollout. Caller supplies dated monitoring/exclusivity evidence."""
    def dates(plan):
        return [r["date"] for r in rows if r["plan_id"] == plan and start <= r["date"] <= last_checked
                and any(a["capability"] == capability for a in r["access"])]
    if start not in dates(premium):
        raise ValueError("Premium introduction lacks evidence")
    end = min(dates(cheaper), default=None)
    return dict(days=(date.fromisoformat(end or last_checked) - date.fromisoformat(start)).days,
                censored=end is None, endpoint=end or last_checked)


def historical_results(rows):
    """Fixed comparisons selected for documented geography, reset and access mode."""
    prefix = "OpenAI/ChatGPT/"
    plus_us = [r for r in rows if r["plan_id"] == prefix+"Plus" and r["region"] == "US"
               and r["currency"] == "USD" and r["price"] is not None]
    plus_us.sort(key=lambda r: r["date"])
    holdouts = [dict(training_end=earlier["date"], target=later["date"], predicted_usd=earlier["price"],
                     actual_usd=later["price"], absolute_error_usd=abs(earlier["price"]-later["price"]))
                for earlier,later in zip(plus_us,plus_us[1:])]
    reference = [r for r in rows if r["region"] == "USD reference"]
    voice = {str(hours): access_price(reference, "2026-09-09","USD reference","USD","GPT-Live-1",
                                      "hours","day",hours,"voice") for hours in (10,16)}
    return {"US Plus chronological persistence": holdouts,
            "USD reference GPT-Live-1 voice hours per day to witnessed fee": voice,
            "Deep research feature Pro to Plus": diffusion(reference,"Deep research (original)",
                prefix+"Pro 200",prefix+"Plus","2025-02-02","2025-02-25"),
            "Astra Ultrafast Pro 500 to Pro 100": diffusion(reference,"Astra Ultrafast",
                prefix+"Pro 500",prefix+"Pro 100","2026-09-29","2026-12-03")}
