"""Retrieve benchmark artifacts, contemporaneous provider corroboration and rental archive index."""
from collect import RAW, API, fetch, now, body
import json
from concurrent.futures import ThreadPoolExecutor

URLS = {
    "bench-files": API+"sgl-project/sglang/pulls/2738/files",
    "bench-logs": API+"datacrunch-research/h200-benchmarks/git/trees/700675be3e55a62925f9c1a80f0b68ecf724ec13?recursive=1",
    "changelog":"https://api-docs.deepseek.com/updates/",
    "v2":"https://raw.githubusercontent.com/deepseek-ai/DeepSeek-V2/main/README.md",
    "archive":"https://web.archive.org/cdx/search/cdx?url=datacrunch.io/pricing&from=20241226&to=20250323&output=json&filter=statuscode:200&collapse=digest",
    "verda-deploy":"https://verda.com/blog/verda-formerly-datacrunch-deploys-first-h200-gpus-in-europe",
}
if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(fetch, URLS.items()))
    if rows[0]["sha256"]:
        for item in body(rows[0]):
            url = item["raw_url"].replace("https://github.com/","https://raw.githubusercontent.com/").replace("/raw/","/")
            rows.append(fetch(("benchmark-file-"+item["filename"].split("/")[-1],url)))
    stamp = now().replace(":","").replace("+","_")
    with (RAW/f"supplement-{stamp}.json").open("x") as f:
        json.dump(rows,f,indent=2)
    for row in rows:
        print(row["key"],row["status"],row.get("error",""))
