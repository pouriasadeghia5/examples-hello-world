#!/usr/bin/env python3
"""Tolerant text extraction (pptx/ppt/pdf) -> analysis/text/<name>.txt with slide/page markers."""
import glob
import os
import re
import zipfile
import xml.etree.ElementTree as ET

from pypdf import PdfReader
import olefile

BASE = "/workspace/in/a"
OUT = "/workspace/analysis/text"
os.makedirs(OUT, exist_ok=True)
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}


def pptx_slides(path):
    """Return list of slide texts, parsed straight from XML (tolerates bad CRC in media)."""
    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
    names.sort(key=lambda n: int(re.search(r"(\d+)", n.split("/")[-1]).group(1)))
    out = []
    for n in names:
        try:
            raw = z.read(n)
        except Exception:
            raw = b""
        txt = []
        if raw:
            root = ET.fromstring(raw)
            for p in root.iter("{%s}p" % NS["a"]):
                line = "".join(t.text or "" for t in p.iter("{%s}t" % NS["a"]))
                if line.strip():
                    txt.append(line.strip())
        out.append("\n".join(txt))
    return out


def pdf_pages(path):
    r = PdfReader(path)
    out = []
    for pg in r.pages:
        try:
            out.append((pg.extract_text() or "").strip())
        except Exception:
            out.append("")
    return out


def ppt_slides(path):
    ole = olefile.OleFileIO(path)
    buf = ole.openstream("PowerPoint Document").read()
    ole.close()
    texts = []

    def walk(start, end, depth=0):
        i = start
        while i + 8 <= end:
            ver_inst = int.from_bytes(buf[i:i+2], "little")
            rtype = int.from_bytes(buf[i+2:i+4], "little")
            rlen = int.from_bytes(buf[i+4:i+8], "little")
            body = i + 8
            if rtype == 0x0FA0:
                texts.append(buf[body:body+rlen].decode("utf-16-le", "ignore"))
            elif rtype == 0x0FA8:
                texts.append(buf[body:body+rlen].decode("cp1252", "ignore"))
            elif rtype == 0x0FBA:
                texts.append("\n@@SLIDE@@\n")
            if ver_inst & 0x000F == 0x000F and depth < 12 and rlen > 0:
                walk(body, min(body + rlen, end), depth + 1)
            i = body + rlen

    walk(0, len(buf))
    blob = "\n".join(texts)
    parts = [p.strip() for p in blob.split("@@SLIDE@@")]
    return [p for p in parts if p]


for p in sorted(glob.glob(os.path.join(BASE, "*"))):
    name = os.path.basename(p)
    ext = name.rsplit(".", 1)[-1].lower()
    if ext not in ("pptx", "ppt", "pdf"):
        continue
    try:
        pages = pptx_slides(p) if ext == "pptx" else pdf_pages(p) if ext == "pdf" else ppt_slides(p)
    except Exception as e:
        print("FAIL", name, e)
        continue
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:60]
    with open(os.path.join(OUT, stem + ".txt"), "w") as f:
        for i, t in enumerate(pages, 1):
            f.write(f"\n\n@@@{i}@@@\n{t}")
    print(f"{name}: {len(pages)} pages/slides")
