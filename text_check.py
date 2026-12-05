#!/usr/bin/env python3
"""text_check.py — الفحص الأساسي على **النص المصدر** اللي بيتحط في الكارت (قبل الرندر).

ليه: الكروت عندنا بلا أرقام (قاعدة). فحص النص نفسه حتمي: بيمسك أي رقم (عربي-هندي أو لاتيني أو أي نظام ترقيم Unicode)،
نسبة، علامة عملة، رابط، @، وموعد، من غير OCR ولا ثقة ولا هلوسة. ده اللي بيوقف. ocr_check.py شبكة تانية تحذيرية للصور بس.

بيرفض أي نص فيه:
  digit     أي حرف رقم (Unicode Nd): 0-9 ٠-٩ ۰-۹ وأرقام عرض كامل
  percent   % ٪ ﹪
  currency  علامة عملة (Sc: $ £ € ¥ ₹ ...) أو كلمة عملة (جنيه، ج.م، دولار، ريال، درهم، EGP, USD, LE)
  url       http(s):// أو www. أو .com .net .org .io .me
  handle    @اسم
  time      موعد بأرقام (ده بيتمسك كـdigit برضه) أو بالحروف ٢:٤٢ بعد التطبيع
  hidden    محارف غير مرئية (zero-width, bidi override) جوه النص: ممكن تخبّي رقم أو تكسر المطابقة
**حد:** الأرقام المكتوبة حروف («خمسين جنيه») بيتمسك منها كلمة العملة بس، مش الرقم نفسه. الفحص ده بيقول «لقيت إشارة»، مش «النص سليم».

الاستخدام:
  python3 text_check.py file.txt            # سطر = نص؛ أو - من stdin
  python3 text_check.py --json file.txt
  python3 text_check.py --csv cards.csv --col title --col subtitle
من بايثون: text_check.check_text("..") -> [(kind, matched)].  يرجع 1 لو لقى حاجة، 2 لو مفيش حاجة اتفحصت أو الملف مش UTF-8.
"""
import argparse
import csv
import json
import re
import sys
import unicodedata

CUR_WORDS = re.compile(r"(?:\bEGP\b|\bUSD\b|\bLE\b|\bL\.E\b|جنيه|جنية|ج\.م|دولار|ريال|درهم)", re.I)
URL = re.compile(r"https?://|www\.|\.(?:com|net|org|io|me)\b", re.I)
HANDLE = re.compile(r"@\w{2,}")
PERCENT = re.compile(r"[%٪﹪]")
HIDDEN = set("\u200b\u200c\u200d\u2060\ufeff\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def check_text(text):
    """-> list of (kind, matched). فاضي = ما لقيناش إشارة."""
    found = []
    if not isinstance(text, str):
        return [("invalid", repr(type(text)))]
    for ch in text:
        if unicodedata.category(ch) == "Nd":
            found.append(("digit", ch))
        elif unicodedata.category(ch) == "Sc":
            found.append(("currency", ch))
        elif ch in HIDDEN:
            found.append(("hidden", "U+%04X" % ord(ch)))
    for kind, rx in (("percent", PERCENT), ("currency", CUR_WORDS), ("url", URL), ("handle", HANDLE)):
        found += [(kind, m.group(0)) for m in rx.finditer(text)]
    seen, out = set(), []
    for f in found:
        if f not in seen:
            seen.add(f); out.append(f)
    return out


def _lines(args):
    texts = []
    if args.csv:
        with open(args.csv, "rb") as f:
            raw = f.read().decode("utf-8")
        cols = args.col or []
        rd = csv.DictReader(raw.splitlines())
        for n, row in enumerate(rd, 2):
            for c in cols:
                if c not in row:
                    raise SystemExit("العمود %r مش موجود في %s" % (c, args.csv))
                texts.append(("%s:%d:%s" % (args.csv, n, c), row[c] or ""))
    else:
        src = sys.stdin.buffer.read() if args.file == "-" else open(args.file, "rb").read()
        for n, l in enumerate(src.decode("utf-8").split("\n"), 1):
            if l.strip():
                texts.append(("%s:%d" % (args.file, n), l))
    return texts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?"); ap.add_argument("--csv"); ap.add_argument("--col", action="append")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not (a.file or a.csv):
        ap.error("لازم ملف أو --csv")
    try:
        items = _lines(a)
    except UnicodeDecodeError:
        print("لم يُفحص: الملف مش UTF-8", file=sys.stderr); return 2
    except OSError as e:
        print("لم يُفحص:", e, file=sys.stderr); return 2
    if not items:
        print("لم يُفحص: مفيش نص في الملف", file=sys.stderr); return 2
    res = [{"where": w, "found": check_text(t), "text": t} for w, t in items]
    bad = [r for r in res if r["found"]]
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for r in res:
            print(("FOUND " if r["found"] else "CLEAR ") + r["where"] + ("  " + "; ".join("%s=%r" % x for x in r["found"]) if r["found"] else ""))
        print("%d نص اتفحص، %d فيهم إشارات" % (len(res), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
