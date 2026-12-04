"""Write config/m5_prereg_manifest.json: sha256 (LF-normalised) of every file the M5 pre-registration freezes, plus the source text of
consumer_history.like_for_like. Run LAST, after the markdown, the criteria and the test are final; then tag m5-prereg-v1 at the freeze commit.
This script scores nothing."""
import datetime
import hashlib
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from token_floor.consumer_history import like_for_like  # noqa: E402

MANIFEST = "config/m5_prereg_manifest.json"
FILES = [f for f in json.loads((ROOT / "config" / "m5_criteria.json").read_text(encoding="utf-8"))["scoring_precondition"]["frozen_files"]
         if f != MANIFEST]


def sha(raw):
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


def main():
    manifest = {"version": "M5-prereg v1", "git_tag": "m5-prereg-v1", "freeze_script_run_date_utc": datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                "hash_rule": "sha256 of bytes after replacing CRLF by LF",
                "files": {f: sha((ROOT / f).read_bytes()) for f in FILES},
                "like_for_like_source_sha256": sha(inspect.getsource(like_for_like).encode("utf-8"))}
    (ROOT / "config" / "m5_prereg_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
