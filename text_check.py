#!/usr/bin/env python3
"""text_check.py — الفحص الأساسي على **النص المصدر** اللي بيتحط في الكارت (قبل الرندر).

ليه: الكروت عندنا بلا أرقام في نص البودي. فحص النص نفسه حتمي: من غير OCR ولا ثقة ولا هلوسة. ده اللي بيوقف.
ocr_check.py شبكة تانية تحذيرية للصور بس.

**النطاق (مهم):** الفحص على **نصوص البودي** (title, line2, name, badge, hook, brand, cta). في الخانات دي بيرفض:
  digit     أي حرف رقم (Unicode Nd): 0-9 ٠-٩ ۰-۹ وأرقام عرض كامل
  percent   % ٪ ﹪
  currency  علامة عملة (Sc) أو كلمة عملة (جنيه، ج.م، دولار، ريال، درهم، EGP, USD, LE)
  url       http(s):// أو www. أو .com .net .org .io .me
  handle    @اسم
  hidden    محارف غير مرئية (zero-width, bidi override)
**الحقول المعلنة (time_chip, episode):** مش بتتمنع، **بتتقارن بالحرف بالقيمة اللي السكريبت بيقولها** (expected). الاختلاف = رفض
(declared_mismatch)، وحقل معلن من غير قيمة متوقعة = رفض (declared_unverified). وكمان أي قيمة معلنة اتحقق منها بتتسمح كـ«حرفية مسموحة»
جوه نص البودي (مثلًا «الساعة ٣:١٠ ص» لو time_chip = «٣:١٠ ص»، أو «ح٩» لو episode = «ح٩»). والسكريبت يقدر يعلن حرفيات تانية
بـexpected["allow"]. الأرقام بره الحرفيات المسموحة بتتمنع زي ما هي.
أي حقل مش معروف في card.json = رفض (unknown_field)، عشان نص ما يستخبّاش في حقل ما بنفحصوش. الحقول الوصفية (hash, text_sha256, schema, size) مسموحة.
**حدود:** الأرقام المكتوبة حروف («الساعة تلاتة»، «خمسين جنيه») مش بتتمسك، غير كلمة العملة. «لقيت إشارة» مش «النص سليم».

الاستخدام:
  python3 text_check.py file.txt [--allow "٣:١٠"]        # سطر = نص (أو - من stdin)
  python3 text_check.py --csv cards.csv --col title --col line2
  python3 text_check.py --card card.json --expect expect.json   # expect.json: {"time_chip": "...", "episode": "...", "allow": [...]}
من بايثون: check_text(text, allow=()) و check_card(card, expected) بيرجعوا **list** من (kind, matched) (فاضية = ما لقيناش إشارة).
كود خروج الـCLI (بس): 0 كل النصوص اتفحصت وما فيهاش إشارة، 1 لقى إشارة، 2 مفيش نص اتفحص أو الملف مش UTF-8 أو مش موجود.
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


BODY_FIELDS = ("title", "line2", "name", "badge", "hook", "brand", "cta")
DECLARED_FIELDS = ("time_chip", "episode", "cta_phone")
META_FIELDS = ("schema", "hash", "text_sha256", "size", "file", "kind", "assets")


def _norm(s):
    return unicodedata.normalize("NFC", s).strip()


def check_text(text, allow=()):
    """-> list of (kind, matched). فاضي = ما لقيناش إشارة. allow: حرفيات اتحقق منها وبيتشالوا قبل الفحص."""
    found = []
    if not isinstance(text, str):
        return [("invalid", repr(type(text)))]
    for lit in sorted({_norm(x) for x in allow if isinstance(x, str) and _norm(x)}, key=len, reverse=True):
        text = text.replace(lit, " ")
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


def check_card(card, expected):
    """card: dict من card.json. expected: القيم اللي السكريبت بيعلنها. -> list of (kind, matched)."""
    out = []
    if not isinstance(card, dict):
        return [("invalid", "card.json مش object")]
    expected = expected or {}
    if not isinstance(expected, dict):
        return [("invalid_expected", "expected لازم يبقى object")]
    raw_allow = expected.get("allow", [])
    if not isinstance(raw_allow, list) or not all(isinstance(x, str) for x in raw_allow):
        return [("invalid_expected", "allow لازم يبقى list من النصوص، مش %s" % type(raw_allow).__name__)]
    allow = list(raw_allow)
    for f in DECLARED_FIELDS:
        if f in expected and f not in card:
            out.append(("declared_missing", "%s معلن من السكريبت (%r) والكارت مفيهوش الحقل ده" % (f, expected[f])))
    for f in DECLARED_FIELDS:
        if f in card:
            v = card[f]
            if f not in expected:
                out.append(("declared_unverified", "%s=%r بدون قيمة متوقعة من السكريبت" % (f, v)))
            elif not isinstance(v, str) or _norm(v) != _norm(str(expected[f])):
                out.append(("declared_mismatch", "%s: الكارت %r والسكريبت %r" % (f, v, expected[f])))
            else:
                allow.append(v)
                out += [(k, m) for k, m in check_text(v) if k != "digit"]
    if isinstance(card.get("kind"), str):
        out += [(k, "kind: %s" % m) for k, m in check_text(card["kind"])]
    for f, v in card.items():
        if f in DECLARED_FIELDS or f in META_FIELDS:
            continue
        if f not in BODY_FIELDS:
            out.append(("unknown_field", f)); continue
        if not isinstance(v, str):
            out.append(("invalid", "%s مش نص" % f)); continue
        out += [(k, "%s: %s" % (f, m)) for k, m in check_text(v, allow=allow)]
    return out


def has_body_text(card):
    """True لو في حقل بودي واحد على الأقل فيه نص فعلي."""
    return isinstance(card, dict) and any(isinstance(card.get(f), str) and card[f].strip() for f in BODY_FIELDS)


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
    ap.add_argument("--allow", action="append", default=[]); ap.add_argument("--card"); ap.add_argument("--expect")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not (a.file or a.csv or a.card):
        ap.error("لازم ملف أو --csv أو --card")
    if a.card:
        try:
            card = json.loads(open(a.card, "rb").read().decode("utf-8"))
            exp = json.loads(open(a.expect, "rb").read().decode("utf-8")) if a.expect else {}
        except (OSError, ValueError) as e:
            print("لم يُفحص:", e, file=sys.stderr); return 2
        f = check_card(card, exp)
        empty = not has_body_text(card)
        if a.json:
            print(json.dumps({"where": a.card, "found": f, "checked": not empty,
                              "status": "FOUND" if f else ("NOT_CHECKED" if empty else "CLEAR")}, ensure_ascii=False))
        elif f:
            print("FOUND " + a.card + "  " + "; ".join("%s=%r" % x for x in f))
        elif empty:
            print("لم يُفحص: مفيش حقل بودي فيه نص في " + a.card, file=sys.stderr)
        else:
            print("CLEAR " + a.card)
        if f:
            return 1
        return 2 if empty else 0
    try:
        items = _lines(a)
    except UnicodeDecodeError:
        print("لم يُفحص: الملف مش UTF-8", file=sys.stderr); return 2
    except OSError as e:
        print("لم يُفحص:", e, file=sys.stderr); return 2
    if not items:
        print("لم يُفحص: مفيش نص في الملف", file=sys.stderr); return 2
    res = [{"where": w, "found": check_text(t, a.allow), "text": t} for w, t in items]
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
