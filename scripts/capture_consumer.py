"""Optional fresh private captures of the official panel pages. Never edit frozen inputs."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/private"


def capture(path):
    source = json.loads(path.read_text(encoding="utf-8"))
    row = dict(source=path.stem, url=source["url"], retrieved_at=datetime.now(timezone.utc).isoformat())
    try:
        request = Request(row["url"], headers={"User-Agent":"TokenFloor/0.1 (public pricing research)"})
        with urlopen(request, timeout=8) as response:
            data = response.read(8_000_001)
            row.update(status=response.status, final_url=response.geturl())
        if len(data) > 8_000_000:
            row["error"] = "Capture exceeded 8 MB"
        else:
            digest = hashlib.sha256(data).hexdigest()
            target = CACHE / digest
            if not target.exists():
                target.write_bytes(data)
            row.update(body_sha256=digest, bytes=len(data))
    except (OSError, URLError) as exc:
        row["error"] = str(exc)
        if isinstance(exc, HTTPError):
            row["status"] = exc.code
    return row


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(capture, sorted((ROOT / "data/raw/m2_1").glob("*.json"))))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    manifest = ROOT / "data/raw" / f"m2_1-capture-{stamp}.json"
    manifest.write_text(json.dumps(results,indent=2)+"\n", encoding="utf-8")
    print(manifest.name, sum("body_sha256" in row for row in results), "bodies of", len(results))
