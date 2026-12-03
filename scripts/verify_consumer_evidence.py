"""Check every M2.1 excerpt and per-observation evidence string against the private local captures.

Captures live in data/raw/private/<sha256> (gitignored; license-unverified pages are not redistributed).
The committed result, data/processed/m2_1/evidence_check.csv, records which strings were reproduced.
Run after scripts/capture_consumer.py or after adding sources with a capture_sha256 field.
"""
import csv
import gzip
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/m2_1"
PRIVATE = ROOT / "data/raw/private"
OUT = ROOT / "data/processed/m2_1/evidence_check.csv"
SWAPS = ((" ", " "), (" ", " "), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'))


def normalize(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    for old, new in SWAPS:
        text = text.replace(old, new)
    return re.sub(r"\s+", " ", text).strip()


def page_text(path):
    body = path.read_bytes()
    if body[:2] == bytes([31, 139]):
        body = gzip.decompress(body)
    return normalize(body.decode("utf-8", "replace"))


def capture_map():
    """Latest successful capture per source from the capture manifests."""
    found = {}
    for manifest in sorted((ROOT / "data/raw").glob("m2_1-capture-*.json")):
        for row in json.loads(manifest.read_text(encoding="utf-8")):
            if row.get("body_sha256"):
                found[row["source"]] = row["body_sha256"]
    return found


def verify():
    captures = capture_map()
    rows = []
    for path in sorted(RAW.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        sha = data.get("capture_sha256") or captures.get(path.stem)
        strings = [("source excerpt", data["excerpt"])]
        for obs in data["observations"]:
            strings += [(f"{obs['plan']} {obs['date']}", text) for text in obs.get("evidence", [])]
        body = PRIVATE / sha if sha else None
        text = page_text(body) if body and body.exists() else None
        for scope, string in strings:
            status = ("no local capture" if text is None else
                      "verified" if normalize(string) in text else "not found in capture")
            rows.append(dict(source=path.stem, scope=scope, string=string, capture_sha256=sha or "", status=status))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    result = verify()
    counts = {}
    for row in result:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print(counts)
    for row in result:
        if row["status"] != "verified":
            print(row["source"], "|", row["scope"], "|", row["status"])
