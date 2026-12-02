"""Retrieve only public GET endpoints. Preserve responses by digest and attempts by run."""
import concurrent.futures
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DESIGN = json.loads((ROOT / "config/design.json").read_text())
API = "https://api.github.com/repos/"
LITE = "BerriAI/litellm"
MAP = "model_prices_and_context_window.json"

def now():
    return datetime.now(timezone.utc).isoformat()

def fetch(item):
    key, url = item
    rec = dict(key=key, url=url, retrieved=now(), status=None, sha256=None,
               license="unverified; local evidence only")
    try:
        req = Request(url, headers={"User-Agent": "TokenFloor-Research/0.1"})
        with urlopen(req, timeout=30) as r:
            rec.update(status=r.status, final_url=r.url)
            data = r.read()
        digest = hashlib.sha256(data).hexdigest()
        public = key.startswith("map-")
        path = RAW / ("objects" if public else "private") / digest
        path.parent.mkdir(exist_ok=True)
        try:
            with path.open("xb") as file:
                file.write(data)
        except FileExistsError:
            pass
        rec.update(sha256=digest, path=path.relative_to(ROOT).as_posix(), bytes=len(data))
        if public:
            rec["license"] = "LiteLLM MIT core; see data/raw/LITELLM-LICENSE"
    except (OSError, ValueError) as err:
        rec.update(error=str(err), status=err.code if isinstance(err, HTTPError) else rec["status"])
    return rec

def body(r):
    return json.loads((ROOT / r["path"]).read_bytes())

def main():
    urls = {
        "epoch":"https://epoch.ai/", "openrouter":"https://openrouter.ai/docs",
        "openai":"https://openai.com/api/pricing/", "anthropic":"https://www.anthropic.com/pricing",
        "gemini":"https://ai.google.dev/gemini-api/docs/pricing",
        "inferencemax":"https://github.com/InferenceMAX/InferenceMAX", "vidur":"https://github.com/microsoft/vidur",
        "priceofcompute":"https://priceofcompute.com/", "ornn":"https://data.ornn.com/",
        "ercot":"https://www.ercot.com/", "lbl":"https://emp.lbl.gov/queues",
        "launch":"https://api-docs.deepseek.com/news/news1226/", "cache":"https://api-docs.deepseek.com/news/news0802/",
        "revision":"https://api-docs.deepseek.com/news/news250325/",
        "benchmark":API+"sgl-project/sglang/pulls/2738",
        "bench-tree":API+"datacrunch-research/h200-benchmarks/git/trees/main?recursive=1",
        "verda":"https://verda.com/blog/deepseek-v3-llm-nvidia-h200-gpu-inference-benchmarking",
        "license":"https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE",
    }
    day = date.fromisoformat(DESIGN["first_week_end"])
    while day <= date.fromisoformat(DESIGN["last_week_end"]):
        urls[f"commit-{day}"] = API+f"{LITE}/commits?path={MAP}&until={day}T23:59:59Z&per_page=1"
        day += timedelta(days=7)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(fetch, urls.items()))
        maps = {}
        for r in rows:
            if r["key"].startswith("commit-") and r["sha256"] and body(r):
                sha = body(r)[0]["sha"]
                maps["map-"+sha] = f"https://raw.githubusercontent.com/{LITE}/{sha}/{MAP}"
        rows.extend(pool.map(fetch, maps.items()))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    with (RAW/f"manifest-{stamp}.json").open("x") as f:
        json.dump(rows, f, indent=2)
    for r in rows:
        print(r["key"], r["status"], r.get("error",""))
if __name__ == "__main__":
    main()
