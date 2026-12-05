#!/usr/bin/env python3
"""ocr_check.py — بيقرا النص المرسوم على الكارت ويمسك الأرقام اللاتينية والأسعار والتليفونات.

ليه: check_cards.py بيقيس المقاس والفراغ والقص بس، مش بيقرا اللي مكتوب. رقم اتطبع على كارت ترويج
عدّى من كل الفحوص ومسكته العين.

**حد صريح (مهم):** tesseract المركّب هنا إنجليزي بس (eng, osd). مفيش نموذج عربي.
- بيمسك: أرقام لاتينية (٣ أرقام ورا بعض أو أكتر، أو رقم جنب $ £ € أو EGP/LE/USD)، وروابط (http, www, .com)، و@.
- **مش بيقرا العربي**، وأرقام عربية-هندية (١٢٣) ما بيمسكهاش. النتيجة PASS معناها «ما لقيناش أرقام لاتينية»، مش «الكارت نضيف».
- OCR بيغلط: ممكن يفوّت رقم صغير أو مزخرف. الفحص حاجز واحد من حواجز، مش بديل لعين ريم.
- الثقة: بنتجاهل الكلمات اللي ثقتها تحت --min-conf (افتراضي 50) عشان العربي ما يطلّع هلوسة.

الاستخدام: python3 ocr_check.py <ملف أو مجلد> [--min-conf 50] [--json]
يرجع 1 لو لقى حاجة، 2 لو tesseract مش موجود (ما بنقولش PASS لو ما اتفحصش).
"""
import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

PATTERNS = [
    ("latin_digits", re.compile(r"\d{3,}")),
    ("currency", re.compile(r"[$£€]\s*\d|\d\s*[$£€]|\b\d+\s*(EGP|LE|USD|L\.E)\b|\b(EGP|LE|USD)\s*\d", re.I)),
    ("url", re.compile(r"https?://|www\.|\.(com|net|org|io|me)\b", re.I)),
    ("handle", re.compile(r"@\w{2,}")),
]


def ocr_words(path, min_conf=50):
    if not shutil.which("tesseract"):
        raise RuntimeError("tesseract مش موجود")
    img = Image.open(path).convert("L")
    if img.width < 1600:  # تكبير بيحسّن قراية الأرقام الصغيرة
        k = 1600 / img.width
        img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.png"); img.save(p)
        r = subprocess.run(["tesseract", p, "stdout", "-l", "eng", "--psm", "11", "tsv"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("tesseract فشل: " + r.stderr.strip()[:150])
    words = []
    for row in csv.DictReader(io.StringIO(r.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        t = (row.get("text") or "").strip()
        try:
            c = float(row.get("conf", -1))
        except ValueError:
            c = -1
        if t and c >= min_conf:
            words.append((int(row["top"]), int(row["left"]), t))
    words.sort()
    return words


def scan(path, min_conf=50):
    """-> list of (kind, matched_text). ببحث في كل كلمة، وفي النص المتجمّع."""
    words = ocr_words(path, min_conf)
    text = " ".join(w[2] for w in words)
    found = []
    for kind, rx in PATTERNS:
        for m in rx.finditer(text):
            found.append((kind, m.group(0)))
    return found, text


def files_in(p):
    if os.path.isfile(p):
        return [p]
    return sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith((".png", ".jpg", ".jpeg")))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path"); ap.add_argument("--min-conf", type=float, default=50); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    out = []; bad = 0
    for f in files_in(a.path):
        try:
            found, text = scan(f, a.min_conf)
        except RuntimeError as e:
            print("لم يُفحص:", e, file=sys.stderr); return 2
        out.append({"file": f, "found": found, "ok": not found})
        bad += bool(found)
        if not a.json:
            print(("FAIL " if found else "PASS ") + os.path.basename(f) + ("  " + "; ".join("%s=%r" % x for x in found) if found else "  (مفيش أرقام لاتينية؛ العربي مش مقروء)"))
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
