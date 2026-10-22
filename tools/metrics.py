#!/usr/bin/env python3
"""Extract text + structural metrics from pptx / pdf / ppt lecture files."""
import glob
import json
import os
import re
import sys
import zipfile

from pptx import Presentation
from pypdf import PdfReader
import olefile

BASE = "/workspace/in/a"
OUT = "/workspace/analysis"
os.makedirs(OUT, exist_ok=True)

files = sorted(glob.glob(os.path.join(BASE, "*")))
results = []


def words(t):
    return len(re.findall(r"[A-Za-z0-9\u0600-\u06FF]+", t))


def pptx_info(p):
    prs = Presentation(p)
    n = len(prs.slides)
    txt = []
    picture_shapes = 0
    chart_shapes = 0
    table_shapes = 0
    empty = 0
    for s in prs.slides:
        st = []
        for sh in s.shapes:
            st.append(sh.shape_type is not None and str(sh.shape_type) or "")
            if sh.shape_type == 13:
                picture_shapes += 1
            if getattr(sh, "has_table", False) and sh.has_table:
                table_shapes += 1
            if getattr(sh, "has_chart", False) and sh.has_chart:
                chart_shapes += 1
            if sh.has_text_frame:
                st.append(sh.text_frame.text)
        t = "\n".join(x for x in st if x)
        if words(t) < 3:
            empty += 1
        txt.append(t)
    media = 0
    with zipfile.ZipFile(p) as z:
        media = len([n for n in z.namelist() if n.startswith("ppt/media/")])
    allt = "\n".join(txt)
    return dict(kind="pptx", slides=n, words=words(allt), chars=len(allt),
                images=picture_shapes, media_files=media,
                tables=table_shapes, charts=chart_shapes,
                near_empty_slides=empty,
                words_per_slide=round(words(allt) / max(n, 1), 1))


def pdf_info(p):
    r = PdfReader(p)
    txt = []
    for pg in r.pages:
        try:
            txt.append(pg.extract_text() or "")
        except Exception:
            txt.append("")
    allt = "\n".join(txt)
    return dict(kind="pdf", slides=len(r.pages), words=words(allt), chars=len(allt),
                words_per_slide=round(words(allt) / max(len(r.pages), 1), 1))


def ppt_info(p):
    ole = olefile.OleFileIO(p)
    stream = ole.openstream("PowerPoint Document").read()
    ole.close()

    # walk records to find TextCharsAtom (0x0FA0) / TextBytesAtom (0x0FA8) / SlidePersistAtom (0x03F3)
    texts = []
    counters = {"slides": 0, "textbytes": 0, "textchars": 0, "pictures": 0}

    def walk(buf, start, end, depth=0):
        i = start
        while i + 8 <= end:
            ver_inst, rtype, rlen = int.from_bytes(buf[i:i+2], "little"), int.from_bytes(buf[i+2:i+4], "little"), int.from_bytes(buf[i+4:i+8], "little")
            body = i + 8
            if rtype == 0x0FA0:
                counters["textchars"] += 1
                try:
                    texts.append(buf[body:body+rlen].decode("utf-16-le", "ignore"))
                except Exception:
                    pass
            elif rtype == 0x0FA8:
                counters["textbytes"] += 1
                try:
                    texts.append(buf[body:body+rlen].decode("cp1252", "ignore"))
                except Exception:
                    pass
            elif rtype == 0x03F3:
                counters["slides"] += 1
            elif rtype == 0x0FBA:  # Picture (pictures records)
                counters["pictures"] += 1
            if ver_inst & 0x000F == 0x000F and depth < 12 and rlen > 0:
                walk(buf, body, min(body + rlen, end), depth + 1)
            i = body + rlen
    walk(stream, 0, len(stream))
    allt = "\n".join(texts)
    return dict(kind="ppt", slides=counters["slides"], words=words(allt), chars=len(allt),
                images=counters["pictures"] // 2, records=counters,
                words_per_slide=round(words(allt) / max(counters["slides"], 1), 1))


for p in files:
    name = os.path.basename(p)
    ext = name.rsplit(".", 1)[-1].lower()
    if ext not in ("pptx", "pdf", "ppt"):
        continue
    try:
        info = pptx_info(p) if ext == "pptx" else pdf_info(p) if ext == "pdf" else ppt_info(p)
    except Exception as e:
        info = {"kind": ext, "error": repr(e)}
    info["file"] = name
    info["size_mb"] = round(os.path.getsize(p) / 1e6, 1)
    results.append(info)
    print(json.dumps(info, ensure_ascii=False))

with open(os.path.join(OUT, "lecture_metrics.json"), "w") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)

tot_slides = sum(r.get("slides", 0) for r in results)
tot_words = sum(r.get("words", 0) for r in results)
print("TOTAL", json.dumps(dict(files=len(results), slides=tot_slides, words=tot_words)))
