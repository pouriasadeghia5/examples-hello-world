#!/usr/bin/env python3
"""Content-volume analysis: unique knowledge units in decks, transcripts, Q-bank, Nelson."""
import glob
import json
import os
import re
import unicodedata

A = "/workspace/analysis"
DECKS = sorted(glob.glob(os.path.join(A, "text", "*.txt")))
SESS = sorted(glob.glob("/workspace/in/transcripts/full_sessions/*.md"))
QB = sorted(glob.glob("/workspace/in/b/کیوبی*.md"))
NEL = "/workspace/in/b/Nelson_Essentials_of_Pediatrics_9th_Edition_2158264.md"

WORD = re.compile(r"[A-Za-z0-9\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF\u200c'/-]*")


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("ي", "ی").replace("ك", "ک")
    s = re.sub(r"[*_`#>|•●▪–—\-\u200c]", " ", s)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def key(s):
    return norm(s)[:80]


deck_rows = []
uniq_lines = {}
numeric_lines = set()
for p in DECKS:
    raw = open(p).read()
    slides = re.split(r"@@@\d+@@@", raw)[1:]
    body = "\n".join(slides)
    lines = [l.strip() for l in body.split("\n") if l.strip()]
    bullets = [l for l in lines if len(WORD.findall(l)) >= 3]
    nums = [l for l in lines if re.search(r"\d", l) and len(WORD.findall(l)) >= 3]
    for l in bullets:
        uniq_lines.setdefault(key(l), 0)
        uniq_lines[key(l)] += 1
    for l in nums:
        numeric_lines.add(key(l))
    deck_rows.append(dict(file=os.path.basename(p), slides=len(slides),
                          words=len(WORD.findall(body)), lines=len(lines),
                          bullets=len(bullets), numeric=len(nums),
                          img_only_slides=sum(1 for s in slides if len(WORD.findall(s)) < 3)))

# --- transcripts: pearls vs verbatim, deduped pearls
pearl_rows = []
pearl_keys = set()
for p in SESS:
    t = open(p).read()
    cut = t.lower().find("verbatim")
    pearls = t[:cut] if cut > 0 else t
    verb = t[cut:] if cut > 0 else ""
    plines = [l.strip(" *-–—\t") for l in pearls.split("\n") if len(WORD.findall(l)) >= 4]
    new = 0
    for l in plines:
        k = key(l)
        if k not in pearl_keys:
            pearl_keys.add(k)
            new += 1
    pearl_rows.append(dict(file=os.path.basename(p)[:34], pearls_words=len(WORD.findall(pearls)),
                           verb_words=len(WORD.findall(verb)), pearl_lines=len(plines), uniq_new=new))

# --- Q bank
qb_rows = []
for p in QB:
    t = open(p).read()
    qs = len(re.findall(r"^#{1,4} .*(?:سئوال|سوال)", t, re.M))
    ans = len(re.findall(r"\*\*پاسخ", t))
    explain = len(re.findall(r"^\*\*پاسخ", t, re.M))
    pages = len(re.findall(r"^## صفحه", t, re.M))
    qb_rows.append(dict(file=os.path.basename(p), pages=pages, words=len(WORD.findall(t)),
                        question_heads=qs, answers=ans,
                        numbers=len(re.findall(r"\d", t))))

nel = open(NEL).read()
nel_words = len(WORD.findall(nel))
nel_pages = 1010

summary = {}
summary["decks"] = deck_rows
summary["deck_totals"] = dict(files=len(deck_rows), slides=sum(d["slides"] for d in deck_rows),
                              words=sum(d["words"] for d in deck_rows),
                              bullets=sum(d["bullets"] for d in deck_rows),
                              numeric=sum(d["numeric"] for d in deck_rows),
                              img_only=sum(d["img_only_slides"] for d in deck_rows),
                              uniq_bullets=len(uniq_lines),
                              uniq_numeric=len(numeric_lines))
summary["transcripts"] = pearl_rows
summary["transcript_totals"] = dict(files=len(pearl_rows),
                                    pearls_words=sum(r["pearls_words"] for r in pearl_rows),
                                    verb_words=sum(r["verb_words"] for r in pearl_rows),
                                    pearl_lines=sum(r["pearl_lines"] for r in pearl_rows),
                                    uniq_new=sum(r["uniq_new"] for r in pearl_rows),
                                    uniq_pearl_set=len(pearl_keys))
summary["qbank"] = qb_rows
summary["qbank_totals"] = dict(files=len(qb_rows), pages=sum(r["pages"] for r in qb_rows),
                               words=sum(r["words"] for r in qb_rows),
                               answers=sum(r["answers"] for r in qb_rows),
                               question_heads=sum(r["question_heads"] for r in qb_rows))
summary["nelson"] = dict(words=nel_words, pages=nel_pages, words_per_page=round(nel_words / nel_pages))

with open(os.path.join(A, "content_analysis.json"), "w") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)

print(json.dumps(summary["deck_totals"], ensure_ascii=False))
print(json.dumps(summary["transcript_totals"], ensure_ascii=False))
print(json.dumps(summary["qbank_totals"], ensure_ascii=False))
print(json.dumps(summary["nelson"], ensure_ascii=False))
for d in deck_rows:
    print(d["file"][:45], d["slides"], d["words"], d["bullets"], d["numeric"], d["img_only_slides"])
