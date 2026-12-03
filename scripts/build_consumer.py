"""Normalize the frozen first-party transcriptions without carry-forward.

Inputs: data/raw/m2_1/*.json (one file per source page or snapshot).
Outputs: data/processed/m2_1/{sources,observations,prices,access,coverage}.csv and metrics.json.
See data/processed/m2_1/DATA_DICTIONARY.md for every column.
"""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/m2_1"
sys.path.insert(0,str(ROOT / "src"))
from token_floor.consumer_history import historical_results, read_panel

FIELDS = {
    "sources": ["source", "provider", "product", "url", "type", "region", "retrieved", "archive_url",
                "capture_sha256", "excerpt", "tax", "sha256_lf", "provenance", "confidence", "correction"],
    "observations": ["id", "source", "plan_id", "date", "effective_date", "region", "ads", "additional_credits",
                     "notes", "evidence"],
    "prices": ["id", "amount", "currency", "frequency", "price_basis", "tax"],
    "access": ["id", "capability", "allowance", "amount", "unit", "reset", "bound", "service"],
    "coverage": ["provider", "region", "year", "observations", "priced", "numerical_allowances",
                 "plans", "sources"],
}


def coverage(observations, prices, access, providers):
    priced = {r["id"] for r in prices}
    numeric = {r["id"] for r in access if r["allowance"] == "numerical"}
    cells = defaultdict(lambda: dict(observations=0, priced=0, numerical_allowances=0, plans=set(), sources=set()))
    for row in observations:
        cell = cells[(providers[row["source"]], row["region"], row["date"][:4])]
        cell["observations"] += 1
        cell["priced"] += row["id"] in priced
        cell["numerical_allowances"] += row["id"] in numeric
        cell["plans"].add(row["plan_id"].split("/")[-1])
        cell["sources"].add(row["source"])
    return [dict(provider=p, region=r, year=y, **{k: (";".join(sorted(v)) if isinstance(v, set) else v)
                                                for k, v in cell.items()})
            for (p, r, y), cell in sorted(cells.items())]


def build(raw=ROOT / "data/raw/m2_1", out=OUT):
    tables = {name: [] for name in ("sources", "observations", "prices", "access")}
    for path in sorted(raw.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        records = data.pop("observations")
        tax = data.get("tax", "unstated")
        copied = {k: data[k] for k in FIELDS["sources"][1:] if k in data and k not in ("tax", "confidence")}
        tables["sources"].append(dict(source=path.stem, **copied, tax=tax, sha256_lf=digest,
                                      provenance="OBSERVED",
                                      confidence=data.get("confidence", "first-party transcription")))
        for row in records:
            region = row.get("region", data["region"])
            plan_id = "/".join([data["provider"], data["product"], row["plan"]])
            key = "|".join([plan_id, region, row["date"]])
            tables["observations"].append(dict(id=key, source=path.stem, plan_id=plan_id,
                date=row["date"], effective_date=row.get("effective_date", ""),
                region=region, ads=row.get("ads"), additional_credits=row.get("credits"),
                notes=row.get("note"), evidence=" | ".join(row.get("evidence", []))))
            if "price" in row:
                tables["prices"].append(dict(id=key, amount=row["price"], currency="EUR" if region=="ES" else "USD",
                                             frequency="monthly", price_basis=row.get("price_basis", "list"),
                                             tax=tax))
            for entry in row["features"]:
                tables["access"].append(dict(id=key, capability=entry["name"], allowance=entry["kind"],
                    amount=entry.get("amount"), unit=entry.get("unit"), reset=entry.get("reset"), bound=entry.get("bound"),
                    service=entry.get("service")))
    ids = [r["id"] for r in tables["observations"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate plan/region/date observation")
    providers = {r["source"]: r["provider"] for r in tables["sources"]}
    tables["coverage"] = coverage(tables["observations"], tables["prices"], tables["access"], providers)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (out / (name + ".csv")).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS[name], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    metrics = historical_results(read_panel(out))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2)+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
