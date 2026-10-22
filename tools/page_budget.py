#!/usr/bin/env python3
"""Per-chapter page budget model for a minimum-complete Persian summary."""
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
    tot = 0
    hits = []
    for name, p in deck_files.items():
        if re.search(pattern, name, re.I):
            tot += wc(open(p).read())
            hits.append(name)
    return tot, hits


def sess_words(num):
    for name, p in sess_files.items():
        if name.startswith(f"{num:02d}_"):
            t = open(p).read()
            cut = t.lower().find("verbatim")
            pearls = t[:cut] if cut > 0 else t
            return wc(pearls)
    return 0


CHAPTERS = [
    ("مبانی اطفال: گروه‌های سنی، وزن تولد، صدک‌های رشد و تکامل", r"DKA|Cyanotic", None),
]

# (title, deck regex, session numbers, extra note)
PLAN = [
    ("۱. تعاریف پایه، گروه‌های سنی، رشد و تکامل", r"growth_and_development", [15]),
    ("۲. شرح‌حال و معاینه فیزیکی کودک", r"HX_PE|_PE_2158174", [16]),
    ("۳. معاینه نوزاد سالم و علائم حیاتی", r"__2158198", [10]),
    ("۴. دیسترس تنفسی نوزاد (RDS/TTN/MAS)", r"Respiratory_distress", [17]),
    ("۵. کروپ و انسداد راه هوایی فوقانی", r"croup", [18]),
    ("۶. اپی‌گلوتیت", r"epiglottitis", []),
    ("۷. فارنژیت و گلودرد", r"pharyngitis", [7]),
    ("۸. عفونت‌های باکتریال پوست", r"Cutaneous", []),
    ("۹. سپسیس و مننژیت نوزادی", r"__2158192", [4]),
    ("۱۰. شوک در کودکان و احیا", r"Pediatric_Shock", [3]),
    ("۱۱. کتواسیدوز دیابتی (DKA)", r"DKA", [1]),
    ("۱۲. بیماری‌های مادرزادی قلب سیانوتیک", r"Cyanotic", [2]),
    ("۱۳. اختلالات خونریزی و هموستاز", r"Bleeding_Disorder", [8]),
    ("۱۴. تشنج نوزادی", r"neonatal_seizure", [11]),
    ("۱۵. زردی نوزادی", r"new_jaundice", [14]),
    ("۱۶. لنگش در کودکان", r"limping", [13]),
    ("۱۷. اسپلنومگالی", r"splenomegaly", []),
    ("۱۸. درد شکم عودکننده (RAP)", r"RAP", []),
    ("۱۹. شیرخوار بی‌قرار", r"irritable_infant", [9]),
    ("۲۰. شکم حاد در کودکان", r"^__NONE__", [5]),
    ("۲۱. استئومیلیت و آرتریت سپتیک", r"ABO_", [12]),
    ("۲۲. تغذیه با شیر مادر", r"BREASTFEEDING", [6]),
    ("۲۳. لنفادنوپاتی", r"^__NONE__", [19]),
]

rows = []
for title, pat, sessions in PLAN:
    dw, hits = deck_words(pat)
    sw = sum(sess_words(n) for n in sessions)
    src = dw + sw
    rows.append(dict(title=title, deck_words=dw, sess_words=sw, src=src,
                     decks=hits, sessions=sessions))

print(f"{'chapter':55s} {'deckW':>6s} {'sessW':>6s} {'srcW':>6s}")
tot = 0
for r in rows:
    tot += r["src"]
    print(f"{r['title'][:55]:55s} {r['deck_words']:6d} {r['sess_words']:6d} {r['src']:6d}")
print("TOTAL source notes words:", tot)

# ---- page model -------------------------------------------------------------
# 1) summary text = 0.55 x source-note words (bullet notes compress well),
#    floored at 1300 words/chapter so a zero-background reader gets term definitions.
# 2) + 320 words/chapter of connective "from-zero" explanation.
# 3) effective layout density (Persian A4, 2-col, 8.5-9pt, colorful cards) = 520 words/page
# 4) + per-chapter fixed visual matter: 0.6 page figures/tables + 0.3 page header/whitespace
MODELS = {
    "ultra-compact": dict(ratio=0.42, floor=900, connect=180, density=620, fig=0.4, head=0.2),
    "minimum-complete": dict(ratio=0.55, floor=1300, connect=320, density=520, fig=0.6, head=0.3),
    "deluxe": dict(ratio=0.70, floor=1700, connect=450, density=430, fig=0.9, head=0.45),
}
out = {}
for name, m in MODELS.items():
    pages = 0
    text_words = 0
    detail = []
    for r in rows:
        tw = max(int(r["src"] * m["ratio"]), m["floor"]) + m["connect"]
        pg = tw / m["density"] + m["fig"] + m["head"]
        text_words += tw
        pages += pg
        detail.append((r["title"], r["src"], tw, round(pg, 1)))
    out[name] = dict(text_words=text_words, body_pages=round(pages, 1), detail=detail)

FRONT = 14      # cover, foreword/how-to-use, abbreviation glossary, TOC
DIVIDERS = 8    # section divider pages
APPENDIX = 12   # mnemonics, normal-value tables, dose quick-ref, index
for name in out:
    out[name]["total"] = round(out[name]["body_pages"] + FRONT + DIVIDERS + APPENDIX)

print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "detail"} for k, v in out.items()},
                 ensure_ascii=False, indent=1))
for t, s, tw, pg in out["minimum-complete"]["detail"]:
    print(f"{t[:50]:52s} src={s:6d} summaryW={tw:5d} pages={pg}")
with open(os.path.join(A, "page_budget.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
