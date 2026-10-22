#!/usr/bin/env python3
"""Final page-budget model (v2): includes image-only slide content + Nelson/Q-bank add-on boxes."""
import glob
import json
import os
import re

A = "/workspace/analysis"
WORD = re.compile(r"[A-Za-z0-9\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF\u200c'/-]*")


def wc(t):
    return len(WORD.findall(t))


deck_files = {os.path.basename(p): p for p in glob.glob(os.path.join(A, "text", "*.txt"))}
sess_files = {os.path.basename(p): p for p in glob.glob("/workspace/in/transcripts/full_sessions/*.md")}


def deck_words(pattern):
    tot = img = 0
    for name, p in deck_files.items():
        if re.search(pattern, name, re.I):
            raw = open(p).read()
            tot += wc(raw)
            for s in re.split(r"@@@\d+@@@", raw)[1:]:
                if wc(s) < 3:
                    img += 1
    return tot, img


def sess_words(num):
    for name, p in sess_files.items():
        if name.startswith(f"{num:02d}_"):
            t = open(p).read()
            cut = t.lower().find("verbatim")
            return wc(t[:cut] if cut > 0 else t)
    return 0


PLAN = [
    ("۱. تعاریف پایه، گروه‌های سنی، رشد و تکامل", r"growth_and_development", [15], 6),
    ("۲. شرح‌حال و معاینه فیزیکی کودک", r"HX_PE|_PE_2158174", [16], 8),
    ("۳. معاینه نوزاد سالم", r"__2158198", [10], 6),
    ("۴. دیسترس تنفسی نوزاد", r"Respiratory_distress", [17], 5),
    ("۵. کروپ و راه هوایی فوقانی", r"croup", [18], 6),
    ("۶. اپی‌گلوتیت", r"epiglottitis", [], 5),
    ("۷. فارنژیت", r"pharyngitis", [7], 5),
    ("۸. عفونت‌های باکتریال پوست", r"Cutaneous", [], 5),
    ("۹. سپسیس و مننژیت نوزادی", r"__2158192", [4], 7),
    ("۱۰. شوک و احیا", r"Pediatric_Shock", [3], 9),
    ("۱۱. کتواسیدوز دیابتی", r"DKA", [1], 7),
    ("۱۲. قلب سیانوتیک", r"Cyanotic", [2], 7),
    ("۱۳. اختلالات خونریزی", r"Bleeding_Disorder", [8], 4),
    ("۱۴. تشنج نوزادی", r"neonatal_seizure", [11], 5),
    ("۱۵. زردی نوزادی", r"new_jaundice", [14], 7),
    ("۱۶. لنگش", r"limping", [13], 5),
    ("۱۷. اسپلنومگالی", r"splenomegaly", [], 4),
    ("۱۸. درد شکم عودکننده", r"RAP", [], 4),
    ("۱۹. شیرخوار بی‌قرار", r"irritable_infant", [9], 5),
    ("۲۰. شکم حاد", r"^__NONE__", [5], 5),
    ("۲۱. استئومیلیت و آرتریت سپتیک", r"ABO_", [12], 6),
    ("۲۲. تغذیه با شیر مادر", r"BREASTFEEDING", [6], 8),
    ("۲۳. لنفادنوپاتی", r"^__NONE__", [19], 4),
]

IMG_SLIDE_WORDS = 50      # measured: image-only slides are screenshots of 40-70 words of lecture text
QBANK_POINTS = 16         # exam-trap bullets distilled per chapter
NELSON_POINTS = 12        # supplementary Nelson bullets per chapter
PT_WORDS = 12             # average Persian words per atomic bullet

MODELS = {
    "A) جیبی/فشرده": dict(ratio=0.42, floor=900, connect=150, density=640, fig=0.35, head=0.15,
                          qb=8, nel=6),
    "B) حداقلی-کامل": dict(ratio=0.55, floor=1300, connect=320, density=520, fig=0.60, head=0.30,
                           qb=16, nel=12),
    "C) لوکس/تصویری": dict(ratio=0.70, floor=1700, connect=450, density=430, fig=0.95, head=0.45,
                           qb=22, nel=16),
}
FRONT, DIVIDERS, APPENDIX = 14, 6, 12

rows = []
for title, pat, sessions, _ in PLAN:
    dw, img = deck_words(pat)
    sw = sum(sess_words(n) for n in sessions)
    rows.append(dict(title=title, deck=dw, img_slides=img, img_words=img * IMG_SLIDE_WORDS,
                     sess=sw, src=dw + img * IMG_SLIDE_WORDS + sw))

result = {}
for name, m in MODELS.items():
    total_pages = FRONT + DIVIDERS + APPENDIX
    text_words_total = 0
    detail_pages = []
    for r in rows:
        tw = max(int(r["src"] * m["ratio"]), m["floor"]) + m["connect"]
        tw += (m["qb"] + m["nel"]) * PT_WORDS
        pg = tw / m["density"] + m["fig"] + m["head"]
        text_words_total += tw
        detail_pages.append(round(pg))
    result[name] = dict(summary_words=text_words_total, body_pages=sum(detail_pages),
                        total=total_pages + sum(detail_pages), per_chapter=detail_pages)

for r in rows:
    print(f"{r['title'][:46]:48s} deck={r['deck']:5d} img={r['img_slides']:3d} sess={r['sess']:5d} src={r['src']:6d}")
print("TOTAL src (with image slides):", sum(r["src"] for r in rows))
for k, v in result.items():
    print(k, "words:", v["summary_words"], "pages:", v["total"], "body:", v["body_pages"])
json.dump(result, open(os.path.join(A, "page_budget_v2.json"), "w"), ensure_ascii=False, indent=1)
json.dump(rows, open(os.path.join(A, "chapter_rows.json"), "w"), ensure_ascii=False, indent=1)
