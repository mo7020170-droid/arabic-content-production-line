#!/usr/bin/env python3
"""ocr_check.py — شبكة تانية **تحذيرية** على صورة الكارت. مش الفحص الأساسي، ومش بيعتمد ولا بيوقف نشر.

الفحص الأساسي هو text_check.py على النص المصدر (حتمي). ده للأصول اللي مصدرها مش معانا.

بيقرا الصورة بـtesseract (ara+eng لو نموذج العربي موجود، وإلا eng بس، والمخرَج بيقول أنهي) ويدوّر على:
أرقام (٣ ورا بعض أو أكتر)، وقت (٢:٤٢)، تاريخ (١٢/٥)، نسبة (50%)، رقم جنب عملة، روابط، @.
الأرقام العربية-هندية بتتحوّل لعادية قبل المطابقة. بيعمل قراءتين (psm 6 على المقاس الأصلي، وpsm 11 على عرض 1600) ويدمج.

تركيب العربي بدون root: نزّلي ara.traineddata من https://github.com/tesseract-ocr/tessdata_fast جوه مجلد فيه
eng.traineddata وosd.traineddata، وحطي TESSDATA_PREFIX على المجلد. النموذج مش في المستودع (١.٤ ميجا).

**حدود (مقاسة في docs/OCR-CHECK.md):** OCR بيغلط في الأرقام (٤٩ اتقرت ٢٩ و٥٩) وبيفوّت كروت كاملة بحسب الخط.
رقم من رقمين لوحده من غير عملة/نسبة/وقت («99») **مش مغطى**. الخط الزخرفي بيقلل الدقة جدًا.

المخرَج: SIGNALS-FOUND (لقى إشارة) أو NO-SIGNALS-FOUND (ما لقاش، ومش معناها إن الكارت سليم) أو SKIPPED/UNREADABLE.
أكواد الخروج: 0 كل الملفات اتفحصت وما فيهاش إشارات. 1 لقى إشارة. 2 فيه ملف اتخطّى أو تالف أو مفيش ولا ملف اتفحص (حتى لو
غيره سليم). 2 أقوى من 0 لكن 1 أقوى من 2 لو الاتنين.
الاستخدام: python3 ocr_check.py <ملف أو مجلد> [--json]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
CUR = r"(?:(?<![A-Za-z])(?:EGP|LE|L\.E|USD)(?![A-Za-z])|جنيه|جنية|ج\.م|دولار|ريال|درهم)"
PATTERNS = [
    ("digits", re.compile(r"\d{3,}")),
    ("percent", re.compile(r"\d+\s*[%٪﹪]|[%٪﹪]\s*\d+")),
    ("time", re.compile(r"\b\d{1,2}\s*[:：]\s*\d{2}\b")),
    ("date", re.compile(r"\b\d{1,2}\s*/\s*\d{1,2}(?:\s*/\s*\d{2,4})?\b")),
    ("currency", re.compile(r"[$£€][ \t]*\d|\d[ \t]*[$£€]|\d+[ \t]*" + CUR + r"|" + CUR + r"[ \t]*\d|\d+[ \t]*le\b")),
    ("url", re.compile(r"https?://|www\.|\.(com|net|org|io|me)\b", re.I)),
    ("handle", re.compile(r"@\w{2,}")),
]
SUPPORTED = (".png", ".jpg", ".jpeg")
NON_IMAGE = (".txt", ".md", ".json", ".csv", ".log")


def langs():
    r = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
    return "ara+eng" if "ara" in set(r.stdout.split()) else "eng"


def _read_pass(img, psm, width, lang):
    im = img
    if width and im.width != width:
        k = width / im.width
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.png"); im.save(p)
        r = subprocess.run(["tesseract", p, "stdout", "-l", lang, "--psm", str(psm)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("tesseract فشل: " + r.stderr.strip()[:150])
    return r.stdout


def ocr_text(path):
    if not shutil.which("tesseract"):
        raise RuntimeError("tesseract مش موجود")
    img = Image.open(path).convert("L")
    lang = langs()
    return "\n".join([_read_pass(img, 6, None, lang), _read_pass(img, 11, 1600, lang)]).translate(AR_DIGITS), lang


def scan(path):
    text, lang = ocr_text(path)
    found = []
    for kind, rx in PATTERNS:
        for m in rx.finditer(text):
            f = (kind, m.group(0))
            if f not in found:
                found.append(f)
    return found, text, lang


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if os.path.isdir(a.path):
        names = sorted(os.listdir(a.path)); files = [os.path.join(a.path, n) for n in names]
    elif os.path.isfile(a.path):
        files = [a.path]
    else:
        print("UNREADABLE مسار مش موجود:", a.path, file=sys.stderr); return 2
    res = []
    for f in files:
        base = os.path.basename(f)
        if f.lower().endswith(NON_IMAGE):
            res.append({"file": f, "status": "NOT-IMAGE", "why": "مش صورة (نص/بيانات)، مش داخل في الفحص"}); continue
        if not f.lower().endswith(SUPPORTED):
            res.append({"file": f, "status": "SKIPPED", "why": "امتداد مش مدعوم (png/jpg/jpeg بس)"}); continue
        try:
            found, _, lang = scan(f)
        except RuntimeError as e:
            print("لم يُفحص:", e, file=sys.stderr); return 2
        except Exception as e:  # صورة تالفة: نكمّل باقي الملفات
            res.append({"file": f, "status": "UNREADABLE", "why": "%s: %s" % (type(e).__name__, str(e)[:80])}); continue
        res.append({"file": f, "status": "SIGNALS-FOUND" if found else "NO-SIGNALS-FOUND", "found": found, "lang": lang})
    res_img = [r for r in res if r["status"] != "NOT-IMAGE"]   # caption.txt/pack.md مش بتغيّر كود الخروج
    checked = [r for r in res if r["status"] in ("SIGNALS-FOUND", "NO-SIGNALS-FOUND")]
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for r in res:
            tail = ("  " + "; ".join("%s=%r" % x for x in r["found"])) if r.get("found") else ("  " + r["why"] if r.get("why") else "")
            print("%s %s%s" % (r["status"], os.path.basename(r["file"]), tail))
        print("اتفحص %d، اتخطّى/تالف %d. (تحذيري: NO-SIGNALS-FOUND مش ضمان)" % (len(checked), len(res_img) - len(checked)))
    if any(r["status"] == "SIGNALS-FOUND" for r in res):
        return 1
    if not checked or len(checked) != len(res_img):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
