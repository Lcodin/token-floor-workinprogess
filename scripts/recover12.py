"""Retrieve only the audited full-history URL and insist on the audit's exact bytes."""
import json
from collect import RAW, fetch

URL = "https://inferencex.semianalysis.com/api/v1/benchmarks/history?model=gpt-oss-120b&isl=1024&osl=1024"
DIGEST = "1360a1a89c31721c7ce85bbd475e8eca047d22711700d1472be0b9163ae862bd"

if __name__ == "__main__":
    row = fetch(("ix_gptoss_tail", URL))
    stamp = row["retrieved"].replace(":", "").replace("+", "_")
    row["matches_audit"] = row["sha256"] == DIGEST
    with (RAW/f"m1_2-retrieval-{stamp}.json").open("x", encoding="utf-8") as out:
        json.dump(row, out, indent=2)
    if not row["matches_audit"]:
        raise SystemExit(f"Audited bytes unavailable: {row.get('error', row['sha256'])}")
    print(row["status"], row["bytes"], row["sha256"])
