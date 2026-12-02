from collect import RAW, fetch, now
from concurrent.futures import ThreadPoolExecutor
import json

if __name__ == "__main__":
    urls = {
        "production":"https://raw.githubusercontent.com/deepseek-ai/open-infra-index/main/202502OpenSourceWeek/day_6_one_more_thing_deepseekV3R1_inference_system_overview.md",
        "tariff-archive":"https://web.archive.org/cdx/search/cdx?url=api-docs.deepseek.com/quick_start/pricing&from=20250101&to=20250131&output=json&filter=statuscode:200&collapse=digest",
        "rental-archive":"https://web.archive.org/cdx/search/cdx?url=datacrunch.io/pricing*&from=20241226&to=20250323&output=json&filter=statuscode:200&collapse=digest",
    }
    with ThreadPoolExecutor(3) as pool:
        rows=list(pool.map(fetch,urls.items()))
    if rows[1]["sha256"]:
        entries=json.loads((RAW.parents[1]/rows[1]["path"]).read_bytes())
        if len(entries)>1:
            stamp,url=entries[1][1:3]
            rows.append(fetch(("tariff-capture",f"https://web.archive.org/web/{stamp}id_/{url}")))
    stamp=now().replace(":","").replace("+","_")
    (RAW/f"context-{stamp}.json").write_text(json.dumps(rows,indent=2))
    for row in rows:
        print(row["key"],row["status"],row.get("bytes"))
