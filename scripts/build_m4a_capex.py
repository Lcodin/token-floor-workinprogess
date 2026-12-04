"""Build the M4a hyperscaler capex panel (OBSERVED) from SEC EDGAR XBRL company facts.

    python scripts/build_m4a_capex.py            # offline: rebuild data/processed/m4a from data/raw/m4a
    python scripts/build_m4a_capex.py --fetch    # first download company facts (network), then rebuild

The fetch sends a generic User-Agent (no personal contact data). Only the capex-related tags and periods ending on or
after 2018-06-01 are stored raw, together with the SHA-256 of the full company-facts response.
"""
import argparse
import csv
import hashlib
import json
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor import capex

RAW = ROOT / "data/raw/m4a"
OUT = ROOT / "data/processed/m4a"
USER_AGENT = "TOKEN-FLOOR research bot"
COMPANIES = {
    "MSFT": dict(name="Microsoft", cik="0000789019", capex="PaymentsToAcquirePropertyPlantAndEquipment"),
    "GOOGL": dict(name="Alphabet", cik="0001652044", capex="PaymentsToAcquirePropertyPlantAndEquipment"),
    "AMZN": dict(name="Amazon", cik="0001018724", capex="PaymentsToAcquireProductiveAssets"),
    "META": dict(name="Meta Platforms", cik="0001326801", capex="PaymentsToAcquirePropertyPlantAndEquipment"),
    "ORCL": dict(name="Oracle", cik="0001341439", capex="PaymentsToAcquirePropertyPlantAndEquipment"),
}
FINANCE_LEASE_TAG = "RightOfUseAssetObtainedInExchangeForFinanceLeaseLiability"
FIRST_CALENDAR_QUARTER = "2019Q1"
EARLIEST_PERIOD_END = "2018-06-01"
FIELDS = ["company", "ticker", "cik", "series", "fiscal_label", "period_start", "period_end", "calendar_quarter",
          "value_usd", "xbrl_tag", "xbrl_standard_label", "filing_line_item_label", "method", "components_json",
          "filing_form", "accession", "filing_url", "filed", "retrieved", "latest_filed_value_usd", "latest_filed",
          "cross_check_diff_usd"]


def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    for ticker, c in COMPANIES.items():
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c['cik']}.json"
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read()
        facts = json.loads(body)["facts"]["us-gaap"]
        stored = {}
        for tag in (c["capex"], FINANCE_LEASE_TAG):
            if tag in facts:
                entries = [e for e in facts[tag]["units"].get("USD", []) if e["end"] >= EARLIEST_PERIOD_END]
                stored[tag] = dict(label=facts[tag]["label"], entries=entries)
        payload = dict(ticker=ticker, company=c["name"], cik=c["cik"], source_url=url, retrieved=today,
                       companyfacts_sha256=hashlib.sha256(body).hexdigest(), companyfacts_bytes=len(body),
                       user_agent=USER_AGENT, tags=stored)
        (RAW / f"{ticker}_capex_facts.json").write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n",
                                                        encoding="utf-8")
        print(ticker, len(body), "bytes", {t: len(v["entries"]) for t, v in stored.items()})
        time.sleep(1)


def captions():
    path = RAW / "caption_checks.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    checks = captions()
    rows = {"capex": [], "finance_lease_additions": []}
    audit = {}
    latest_quarter = ""
    for ticker, c in COMPANIES.items():
        raw = json.loads((RAW / f"{ticker}_capex_facts.json").read_text(encoding="utf-8"))
        bad = capex.check_fiscal_year(ticker, [e for t in raw["tags"].values() for e in t["entries"]])
        audit[ticker] = dict(fiscal_year_end_mismatches=bad, companyfacts_sha256=raw["companyfacts_sha256"],
                             retrieved=raw["retrieved"])
        for series, tag in (("capex", c["capex"]), ("finance_lease_additions", FINANCE_LEASE_TAG)):
            if tag not in raw["tags"]:
                continue
            recs = capex.build_quarters(ticker, raw["tags"][tag]["entries"], 2019, 2027)
            for r in recs:
                if r["calendar_quarter"] < FIRST_CALENDAR_QUARTER:
                    continue
                last = max(r["components"], key=lambda x: (x["filed"], x["accn"]))
                caption = checks.get(ticker, {}).get(series)
                rows[series].append({
                    "company": c["name"], "ticker": ticker, "cik": c["cik"], "series": series,
                    "fiscal_label": r["fiscal_label"], "period_start": r["period_start"], "period_end": r["period_end"],
                    "calendar_quarter": r["calendar_quarter"], "value_usd": r["value_usd"], "xbrl_tag": tag,
                    "xbrl_standard_label": raw["tags"][tag]["label"],
                    "filing_line_item_label": (caption["caption"] + " [verified in " + caption["verified_in"] + " only]") if caption and caption["caption"] else None,
                    "method": r["method"], "components_json": json.dumps(r["components"], sort_keys=True),
                    "filing_form": last["form"], "accession": last["accn"],
                    "filing_url": f"https://www.sec.gov/Archives/edgar/data/{int(c['cik'])}/{last['accn'].replace('-', '')}/",
                    "filed": r["filed"], "retrieved": raw["retrieved"],
                    "latest_filed_value_usd": r["latest_filed_value_usd"], "latest_filed": r["latest_filed"],
                    "cross_check_diff_usd": r["cross_check_diff_usd"]})
                if series == "capex":
                    latest_quarter = max(latest_quarter, r["calendar_quarter"])
    for series, data in rows.items():
        data.sort(key=lambda r: (r["ticker"], r["period_end"]))
        with (OUT / f"{series}_quarterly.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(data)
    quarters = [f"{y}Q{q}" for y in range(2019, int(latest_quarter[:4]) + 1) for q in (1, 2, 3, 4)
                if f"{y}Q{q}" <= latest_quarter]
    coverage = {}
    for series, data in rows.items():
        coverage[series] = {}
        for ticker in COMPANIES:
            have = {r["calendar_quarter"] for r in data if r["ticker"] == ticker}
            coverage[series][ticker] = dict(found=sorted(have), missing=[q for q in quarters if q not in have])
    totals = capex.calendar_totals([r | {"value_usd": r["value_usd"]} for r in rows["capex"]], quarters)
    summary = dict(
        built_from="data/raw/m4a/*_capex_facts.json", calendar_quarters=quarters, latest_calendar_quarter=latest_quarter,
        coverage=coverage, audit=audit,
        calendar_total_capex_usd=totals,
        calendar_total_rule="Sum of the five filers by calendar quarter (midpoint of the fiscal quarter); null unless all "
                            "five have a value. Oracle fiscal quarters end Aug/Nov/Feb/May, so its calendar quarter is "
                            "the one holding the period midpoint (about one month earlier than the quarter end).",
        revisions=[dict(ticker=r["ticker"], calendar_quarter=r["calendar_quarter"], first=r["value_usd"],
                        latest=r["latest_filed_value_usd"], latest_filed=r["latest_filed"])
                   for r in rows["capex"] if r["latest_filed_value_usd"] is not None],
        cross_check_mismatches=[dict(ticker=r["ticker"], calendar_quarter=r["calendar_quarter"],
                                     diff=r["cross_check_diff_usd"]) for r in rows["capex"]
                                if r["cross_check_diff_usd"] not in (None, 0)])
    (OUT / "capex_summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("capex rows", len(rows["capex"]), "finance lease rows", len(rows["finance_lease_additions"]),
          "latest", latest_quarter)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        fetch()
    build()
