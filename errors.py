#!/usr/bin/env python3
"""errors.py — سجل أخطاء واحد (append-only): كل خطأ بنصه بالحرف ومحاولاته.

ليه: الخطأ اللي بيتكرر (زي «الملف غير قابل للقراءة») بيتجمّع دليله يدوي كل مرة.
مش من شغله: مش بيعيد المحاولة ولا بيشغّل حاجة، ولا بيربط نفسه بالسجل تلقائيًا.
الملف errors.jsonl، سطر JSON لكل حدث، مفيش تعديل ولا حذف. الإغلاق حدث جديد.

  python3 errors.py log --where "youtube-upload" --error-file err.txt [--task T-0001] [--file F] [--session ID] [--by رانيا]
  python3 errors.py retry E-0001 --result ok|fail [--error-file err.txt] [--session ID] [--note ...]
  python3 errors.py resolve E-0001 --cause "..." --by رانيا     (السبب بنص المقرّ، مش تخمين)
  python3 errors.py list [--open]
  python3 errors.py show E-0001
نص الخطأ بيتقرا من ملف مش من سطر الأوامر، وبيتخزن بالحرف.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

ERRORS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "errors.jsonl")


def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _read():
    if not os.path.exists(ERRORS_FILE):
        return []
    with open(ERRORS_FILE, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def _append(rec):
    rec = {"schema": 1, "ts": _now(), **rec}
    with open(ERRORS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return rec


def _text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read()
    if not t.strip():
        raise SystemExit("نص الخطأ فاضي: مفيش تسجيل من غير النص بالحرف")
    return t


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return "sha256:" + h.hexdigest()


def errors():
    out = {}
    for e in _read():
        if e["event"] == "log":
            out[e["id"]] = {**e, "attempts": [{"n": 1, "ts": e["ts"], "result": "fail", "error": e["error"], "session": e.get("session")}],
                            "status": "open", "cause": None}
        elif e["id"] in out:
            x = out[e["id"]]
            if e["event"] == "retry":
                x["attempts"].append({"n": len(x["attempts"]) + 1, "ts": e["ts"], "result": e["result"], "error": e.get("error"),
                                      "session": e.get("session"), "note": e.get("note")})
                if e["result"] == "ok":
                    x["status"] = "recovered"
            elif e["event"] == "resolve":
                x["status"] = "resolved"; x["cause"] = e["cause"]
    return out


def log(where, error_file, task=None, file=None, session=None, by=None):
    n = sum(1 for e in _read() if e["event"] == "log") + 1
    rec = {"event": "log", "id": "E-%04d" % n, "where": where, "error": _text(error_file), "task": task,
           "session": session, "by": by}
    if file:
        rec.update(file=os.path.abspath(file), hash=_sha(file))
    return _append(rec)["id"]


def retry(eid, result, error_file=None, session=None, note=None):
    if eid not in errors():
        raise SystemExit("مفيش خطأ بالرقم ده: " + eid)
    if result == "fail" and not error_file:
        raise SystemExit("retry بنتيجة fail لازم --error-file بالنص بالحرف")
    return _append({"event": "retry", "id": eid, "result": result, "error": _text(error_file) if error_file else None,
                    "session": session, "note": note})


def resolve(eid, cause, by):
    if eid not in errors():
        raise SystemExit("مفيش خطأ بالرقم ده: " + eid)
    if not (cause and cause.strip() and by):
        raise SystemExit("resolve لازم سبب ومين قرّره")
    return _append({"event": "resolve", "id": eid, "cause": cause, "by": by})


def main(argv=None):
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("log"); a.add_argument("--where", required=True); a.add_argument("--error-file", required=True)
    for k in ("task", "file", "session", "by"): a.add_argument("--" + k)
    r = s.add_parser("retry"); r.add_argument("id"); r.add_argument("--result", required=True, choices=["ok", "fail"])
    for k in ("error-file", "session", "note"): r.add_argument("--" + k)
    v = s.add_parser("resolve"); v.add_argument("id"); v.add_argument("--cause", required=True); v.add_argument("--by", required=True)
    l = s.add_parser("list"); l.add_argument("--open", action="store_true")
    w = s.add_parser("show"); w.add_argument("id")
    x = p.parse_args(argv)
    if x.cmd == "log": print(log(x.where, x.error_file, x.task, x.file, x.session, x.by))
    elif x.cmd == "retry": print("محاولة", len(errors()[x.id]["attempts"]) + 1, retry(x.id, x.result, x.error_file, x.session, x.note)["id"])
    elif x.cmd == "resolve": resolve(x.id, x.cause, x.by); print("resolved", x.id)
    elif x.cmd == "list":
        for i, e in errors().items():
            if not x.open or e["status"] == "open":
                print(i, e["status"], e["where"], "محاولات:", len(e["attempts"]))
    elif x.cmd == "show":
        e = errors().get(x.id) or sys.exit("مفيش خطأ بالرقم ده")
        print(json.dumps(e, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
