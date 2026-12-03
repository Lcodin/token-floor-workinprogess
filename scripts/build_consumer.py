"""Normalize the frozen first-party transcriptions without carry-forward."""
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/m2_1"
sys.path.insert(0,str(ROOT / "src"))
from token_floor.consumer_history import historical_results, read_panel


def build(raw=ROOT / "data/raw/m2_1", out=OUT):
    tables = {name: [] for name in ("sources", "observations", "prices", "access")}
    for path in sorted(raw.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        records = data.pop("observations")
        tables["sources"].append(dict(source=path.stem, **data, sha256_lf=digest,
                                      provenance="OBSERVED", confidence="first-party transcription"))
        for row in records:
            region = row.get("region", data["region"])
            plan_id = "/".join([data["provider"], data["product"], row["plan"]])
            key = "|".join([plan_id, region, row["date"]])
            tables["observations"].append(dict(id=key, source=path.stem, plan_id=plan_id,
                date=row["date"], effective_date=row.get("effective_date", ""),
                region=region, ads=row.get("ads"), additional_credits=row.get("credits"),
                notes=row.get("note")))
            if "price" in row:
                tables["prices"].append(dict(id=key, amount=row["price"], currency="EUR" if region=="ES" else "USD",
                                             frequency="monthly", tax="unstated"))
            for entry in row["features"]:
                tables["access"].append(dict(id=key, capability=entry["name"], allowance=entry["kind"],
                    amount=entry.get("amount"), unit=entry.get("unit"), reset=entry.get("reset"),
                    service=entry.get("service")))
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (out / (name + ".csv")).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    metrics = historical_results(read_panel(out))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2)+"\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
