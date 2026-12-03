"""Point-in-time comparisons within documented plan observations."""
import csv
from datetime import date
from math import exp, log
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
        source = sources[row["source"]]
        result.append(dict(**row, url=source["url"], archive_url=source.get("archive_url") or None,
                           price=float(price["amount"]) if price else None, currency=price.get("currency"),
                           price_basis=price.get("price_basis"), tax=price.get("tax"),
                           access=access.get(row["id"], [])))
    return sorted(result, key=lambda row: (row["date"], row["id"]))


def provider(row):
    return row["plan_id"].split("/")[0]


def allowance_series(rows):
    """Dated numerical allowances per plan_id and capability class, from ANY source (help pages included).

    Each point keeps amount, unit, reset, bound (lower/approx/upper/exact) and source. Points are listed
    in date order and are NOT a like-for-like series: model, reset window and bound qualifier may differ
    between dates (DECISIONS.md #10). `reset_unambiguous` is a per-point flag only; use like_for_like() to
    decide whether two points may be compared.
    """
    out = {}
    for r in rows:
        for a in r["access"]:
            if a["allowance"] != "numerical":
                continue
            reset = a.get("reset") or None
            point = dict(date=r["date"], region=r["region"], amount=float(a["amount"]) if a["amount"] else None,
                         unit=a["unit"] or None, reset=reset, bound=a.get("bound") or None, source=r["source"],
                         reset_unambiguous=bool(reset) and not reset.startswith("ambiguous"))
            out.setdefault(r["plan_id"], {}).setdefault(a["capability"], []).append(point)
    return {plan: {cap: sorted(pts, key=lambda p: p["date"]) for cap, pts in sorted(caps.items())}
            for plan, caps in sorted(out.items())}


def like_for_like(p, q):
    """Two allowance points of the same plan/capability are comparable only with identical unit, reset and
    bound, both resets unambiguous and both bounds known and not provisional."""
    return (p["reset_unambiguous"] and q["reset_unambiguous"] and p["unit"] == q["unit"]
            and p["reset"] == q["reset"] and p["bound"] == q["bound"]
            and p["bound"] not in (None, "provisional"))


def bundle_timeline(rows, low=19.99, high=20.0, currency="USD"):
    """Priced-page observations: what the flagship ~USD 20 tier documents on each observed priced page.
    Unobserved dates stay absent. Help-page allowances are in allowance_series, not here."""
    out = []
    for r in rows:
        if r["currency"] != currency or r["price"] is None or not low <= r["price"] <= high:
            continue
        out.append(dict(date=r["date"], plan=r["plan_id"], region=r["region"], price=r["price"],
                        access=[dict(capability=a["capability"], allowance=a["allowance"], amount=a["amount"] or None,
                                     unit=a["unit"] or None) for a in r["access"]]))
    return out


def price_ladder(rows):
    """Distinct witnessed list price points by provider, market and calendar year (no carry-forward)."""
    ladder = {}
    for r in rows:
        if r["price"] is None:
            continue
        key = f"{provider(r)}|{r['region']}|{r['currency']}|{r['date'][:4]}"
        ladder.setdefault(key, set()).add(r["price"])
    return {k: sorted(v) for k, v in sorted(ladder.items())}


def _trend(points, target_day):
    """Log-linear OLS on (day, price) pairs fitted only to earlier observations."""
    xs = [d for d, _ in points]
    ys = [log(p) for _, p in points]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return exp(my + slope * (target_day - mx))


def chronological_baselines(rows):
    """Prior-only forecasts of the next witnessed list price within each plan/market series.

    Constant nominal: last witnessed price. Trend: log-linear fit to all earlier witnessed prices,
    available only with at least two earlier distinct dates. Starting ('from') prices are excluded.
    """
    series = {}
    for r in rows:
        if r["price"] is None or r.get("price_basis") == "from":
            continue
        series.setdefault((r["plan_id"], r["region"], r["currency"]), []).append(r)
    targets = []
    for (plan, region, currency), items in sorted(series.items()):
        items.sort(key=lambda r: r["date"])
        for i in range(1, len(items)):
            prior = [(date.fromisoformat(r["date"]).toordinal(), r["price"]) for r in items[:i]]
            day = date.fromisoformat(items[i]["date"]).toordinal()
            actual = items[i]["price"]
            trend = _trend(prior, day) if len({d for d, _ in prior}) >= 2 else None
            targets.append(dict(plan=plan, region=region, currency=currency, training_end=items[i - 1]["date"],
                                target=items[i]["date"], actual=actual, constant=prior[-1][1],
                                constant_abs_error=abs(prior[-1][1] - actual),
                                trend=None if trend is None else round(trend, 6),
                                trend_abs_error=None if trend is None else round(abs(trend - actual), 6)))
    scored = [t for t in targets if t["trend"] is not None]
    return dict(targets=targets, series=len(series), n_targets=len(targets),
                n_series_with_targets=len({(t["plan"], t["region"]) for t in targets}),
                constant_mae=None if not targets else sum(t["constant_abs_error"] for t in targets) / len(targets),
                n_trend_targets=len(scored),
                trend_mae=None if not scored else sum(t["trend_abs_error"] for t in scored) / len(scored),
                nominal_changes_within_series=sum(t["constant_abs_error"] > 0 for t in targets))


def api_equivalent_value(allowance_mtok, usd_per_mtok):
    """List-price comparison only: documented token allowance times a posted API rate. Not a cost or a value."""
    if allowance_mtok is None or usd_per_mtok is None:
        return None
    if allowance_mtok < 0 or usd_per_mtok < 0:
        raise ValueError("Allowance and rate must be nonnegative")
    return allowance_mtok * usd_per_mtok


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
    numeric_tokens = [a for r in rows for a in r["access"]
                      if a["allowance"] == "numerical" and "token" in (a["unit"] or "")]
    credits = [dict(date=r["date"], plan=r["plan_id"], credits=r["additional_credits"]) for r in rows
               if r["additional_credits"]]
    return {"US Plus chronological persistence": holdouts,
            "USD reference GPT-Live-1 voice hours per day to witnessed fee": voice,
            "Deep research feature Pro to Plus": dict(match="identical named feature", **diffusion(
                reference,"Deep research (original)",prefix+"Pro 200",prefix+"Plus","2025-02-02","2025-02-25")),
            "Astra Ultrafast Pro 500 to Pro 100": dict(match="identical named feature", **diffusion(
                reference,"Astra Ultrafast",prefix+"Pro 500",prefix+"Pro 100","2026-09-29","2026-12-03")),
            "Equivalent-benchmark diffusion": "Not computed: no licensed, dated benchmark mapping between plan "
                                              "models was assembled; identical-feature cases only.",
            "Flagship USD 19.99-20 priced-page observations": bundle_timeline(rows),
            "Dated numerical allowances by plan": allowance_series(rows),
            "Witnessed price ladder by provider, market and year": price_ladder(rows),
            "Chronological list-price baselines": chronological_baselines(rows),
            "API-equivalent plan value": dict(
                status="not computed" if not numeric_tokens else "computable",
                reason="No observed plan documents a numerical allowance denominated in tokens; message, hour and "
                       "query allowances have no defensible token conversion.",
                api_credit_face_values=credits)}
