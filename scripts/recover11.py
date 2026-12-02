"""Fetch public evidence without replacing any M1 object or prior manifest."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from collect import RAW, ROOT, fetch

def main():
    name=sys.argv[1] if len(sys.argv)>1 else "m1_1_sources"
    sources=json.loads((ROOT/"config"/(name+".json")).read_text())
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(fetch,sources.items()))
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    with (RAW/f"m1_1-{name}-{stamp}.json").open("x") as f:
        json.dump(rows,f,indent=2)
    for r in rows:
        print(r["key"],r["status"],r.get("bytes"),r.get("error",""))
if __name__=="__main__":
    main()
