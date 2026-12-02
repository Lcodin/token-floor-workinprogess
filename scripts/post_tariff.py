from collect import RAW, fetch, now, body
import json

if __name__ == "__main__":
    row=fetch(("post-index","https://web.archive.org/cdx/search/cdx?url=api-docs.deepseek.com/quick_start/pricing&from=20250209&to=20250323&output=json&filter=statuscode:200&collapse=digest"))
    rows=[row]
    if row["sha256"]:
        entries=body(row)[1:]
        # First and last distinct captures to cover standard and discounted hours.
        for entry in (entries[:1]+entries[-1:] if len(entries)>1 else entries):
            stamp,url=entry[1:3]
            rows.append(fetch(("post-"+stamp,f"https://web.archive.org/web/{stamp}id_/{url}")))
    stamp=now().replace(":","").replace("+","_")
    (RAW/f"post-{stamp}.json").write_text(json.dumps(rows,indent=2))
    print([(r["key"],r["status"]) for r in rows])
