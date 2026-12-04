"""Build the finite historical electricity library offline from the frozen EIA and CPI responses."""
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/m3/eia_oregon_industrial.json"
MANIFEST = SOURCE.with_name("manifest.json")
CPI = ROOT / "data/raw/m3/fred_cpiaucns_annual.csv"
CPI_MANIFEST = CPI.with_name("cpi_manifest.json")
OUTPUT = ROOT / "data/processed/m3/energy_windows.json"
LENGTH = 11


def _verified(path, manifest):
    meta = json.loads(manifest.read_text(encoding="utf-8-sig"))
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError(f"Frozen checksum mismatch: {path.name}")
    return data


def cpi_by_year():
    """Annual CPI-U averages; a blank source value stays missing (never estimated)."""
    text = _verified(CPI, CPI_MANIFEST).decode("utf-8-sig")
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        value = row["CPIAUCNS"].strip()
        out[int(row["observation_date"][:4])] = float(value) if value else None
    return out


def build():
    response = json.loads(_verified(SOURCE, MANIFEST))["response"]
    years = list(range(2001, 2026))
    rows = response["data"]
    if (response["frequency"] != "annual" or int(response["total"]) != len(years)
            or [int(row["period"]) for row in rows] != years):
        raise ValueError("Incomplete, unordered or duplicate years")
    prices = []
    for row in rows:
        if (row["stateid"], row["sectorid"], row["price-units"]) != (
                "OR", "IND", "cents per kilowatt-hour"):
            raise ValueError("Unexpected geography, sector or price unit")
        price = float(row["price"]) / 100
        if not 0 < price < float("inf"):
            raise ValueError("Invalid industrial retail price")
        prices.append(round(price, 8))
    cpi = cpi_by_year()
    windows = []
    for i, year in enumerate(years[:len(years) - LENGTH + 1]):
        span = years[i:i + LENGTH]
        if any(cpi.get(y) is None for y in span):
            continue  # no deflator for a year in the window: the window is not admissible
        windows.append({"start_year": year, "usd_per_kwh": prices[i:i + LENGTH],
                        "cpi_u": [cpi[y] for y in span]})
    return {
        "series_id": "eia_or_industrial_price", "evidence_class": "OBSERVED",
        "window_selection_class": "ASSUMED", "geography": "US-OR",
        "unit": "nominal USD/kWh", "deflator": "CPIAUCNS annual average (data/raw/m3/cpi_manifest.json)",
        "coverage": [years[0], years[-1]], "source": "data/raw/m3/manifest.json",
        "method": ("Each contiguous 11-year window with complete EIA and CPI-U years once, ascending by start year. "
                   "The engine replays a window as its real relative path, (price/CPI)(year k) / (price/CPI)(first "
                   "year), multiplying the scenario's energy_usd_kwh anchor (config/m3.json). Windows are enumerated exactly or drawn whole "
                   "with replacement."),
        "limitations": ("Overlapping historical retail-sector averages. Equal window weights have no predictive "
                        "calibration. The 2015 start is excluded: the frozen FRED CPIAUCNS annual file leaves 2025 blank "
                        "because October 2025 was never published. BLS computes its official 2025 annual average from "
                        "the 11 published months; that value has not been frozen here from a primary source."),
        "windows": windows,
    }


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes((json.dumps(build(), indent=2) + "\n").encode())
