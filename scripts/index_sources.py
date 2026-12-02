"""Distill attribution metadata without distributing third-party API bodies."""
import json
from collect import RAW, body

def main():
    records=json.loads(next(RAW.glob("manifest-20261202T153642924865Z.json")).read_text())
    out=[]
    for row in records:
        if row["key"].startswith("commit-"):
            commit=body(row)[0]
            out.append(dict(asof=row["key"][7:], sha=commit["sha"],
                            committed=commit["commit"]["committer"]["date"],
                            metadata_sha256=row["sha256"]))
    (RAW/"weekly-index.json").write_text(json.dumps(out,indent=2)+"\n")
if __name__=="__main__":
    main()
