"""Frozen source index and immutable byte verification for milestone M1.1."""
import gzip
import hashlib
import html
import json
import re
from pathlib import Path
from collect import RAW,ROOT
from zipfile import ZipFile

def records():
    rows={}
    for path in sorted(RAW.glob("m1_1-*.json")):
        for record in json.loads(path.read_text()):
            rows.setdefault(record["key"],record)
    return rows

SOURCES=records()
def raw(key):
    source=SOURCES[key]
    data=(ROOT/source["path"]).read_bytes()
    if hashlib.sha256(data).hexdigest()!=source["sha256"]:
        raise ValueError(f"{key} digest mismatch")
    return gzip.decompress(data) if data.startswith(b"\x1f\x8b") else data

def plain(key):
    s=raw(key).decode("utf-8-sig")
    s=re.sub(r"<(script|style)\b[^>]*>.*?</\1>"," ",s,flags=re.I|re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]*>"," ",s)).split())

def study_archive():
    import io
    return ZipFile(io.BytesIO(raw("hf_2023")))

def member(z,suffix):
    return z.read(next(n for n in z.namelist() if n.endswith("/"+suffix)))
