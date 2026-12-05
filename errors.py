#!/usr/bin/env python3
"""errors.py — سجل أخطاء واحد (append-only): كل خطأ بنصه بالحرف ومحاولاته.

ليه: الخطأ اللي بيتكرر (زي «الملف غير قابل للقراءة») بيتجمّع دليله يدوي كل مرة.
مش من شغله: مش بيعيد المحاولة ولا بيشغّل حاجة، ولا بيربط نفسه بالسجل تلقائيًا.
الملف errors.jsonl، سطر JSON لكل حدث، مفيش تعديل ولا حذف. الإغلاق حدث جديد.

  python3 errors.py log --where "youtube-upload" --error-file err.txt --file F --session ID [--task T-0001] [--by رانيا]
  python3 errors.py retry E-0001 --result ok|fail --session ID [--error-file err.txt] [--note ...]
  python3 errors.py resolve E-0001 --cause "..." --by رانيا            (بعد recovered)
  python3 errors.py resolve E-0001 --cause "مش هيتصلح: ..." --by رانيا --direct   (إغلاق مباشر من open، بسبب صريح)
  python3 errors.py list [--open]
  python3 errors.py show E-0001
نص الخطأ بيتقرا من ملف مش من سطر الأوامر، وبيتخزن بالحرف.
"""
import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager
from datetime import datetime, timezone

ERRORS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "errors.jsonl")


def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def die(msg):
    raise SystemExit(msg)


@contextmanager
def _lock():
    """قفل حصري على القراءة والحساب والكتابة (تصادم الأرقام تحت التوازي)."""
    fd = os.open(ERRORS_FILE + ".lock", os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN); os.close(fd)


def _repair_tail():
    """انهيار وسط الكتابة سايب سطر ناقص من غير سطر جديد. بننقله لملف .torn (مش بنمسحه) ونقص الملف عند آخر سطر كامل."""
    if not os.path.exists(ERRORS_FILE):
        return
    with open(ERRORS_FILE, "rb") as f:
        data = f.read()
    if not data or data.endswith(b"\n"):
        return
    cut = data.rfind(b"\n") + 1
    with open(ERRORS_FILE + ".torn", "ab") as t:
        t.write(data[cut:] + b"\n"); t.flush(); os.fsync(t.fileno())
    with open(ERRORS_FILE, "r+b") as f:
        f.truncate(cut); f.flush(); os.fsync(f.fileno())


def _read():
    if not os.path.exists(ERRORS_FILE):
        return []
    with open(ERRORS_FILE, "rb") as f:
        raw = f.read()
    lines = raw.split(b"\n")
    complete = raw.endswith(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    out = []
    for i, l in enumerate(lines):
        if not l.strip():
            continue
        try:
            rec = json.loads(l.decode("utf-8"))
            if not (isinstance(rec, dict) and rec.get("event") in ("log", "retry", "resolve")
                    and isinstance(rec.get("id"), str) and re.fullmatch(r"E-\d+", rec["id"])):
                die("سطر رقم %d مش بصيغة سجل صالحة (event/id)" % (i + 1))
            out.append(rec)
        except (ValueError, UnicodeDecodeError):
            if i == len(lines) - 1 and not complete:
                print("تنبيه: آخر سطر ناقص (انهيار وسط الكتابة) اتخطّى", file=sys.stderr)
                continue
            die("سطر تالف في منتصف الملف (رقم %d): ما نكمّلش على سجل متكسّر" % (i + 1))
    return out


def _append(rec):
    """لازم يتنده جوه _lock(). fsync للملف، وللمجلد عند أول إنشاء."""
    _repair_tail()
    new = not os.path.exists(ERRORS_FILE)
    rec = {"schema": 2, "ts": _now(), **rec}
    with open(ERRORS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush(); os.fsync(f.fileno())
    if new:
        d = os.open(os.path.dirname(ERRORS_FILE) or ".", os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
    return rec


def _text(path):
    try:
        with open(path, "rb") as f:
            raw = f.read()
        t = raw.decode("utf-8")  # صارم: بايتات مش UTF-8 = رفض، مش استبدال
    except UnicodeDecodeError:
        die("نص الخطأ مش UTF-8 سليم: ما بنسجّلوش بتحويل، سجّليه UTF-8 بالحرف")
    except OSError as e:
        die("مش قادرة أقرا ملف الخطأ: %s" % e)
    if not t.strip():
        die("نص الخطأ فاضي: مفيش تسجيل من غير النص بالحرف")
    return t


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return "sha256:" + h.hexdigest()


ORPHANS = []


def orphans():
    """أحداث retry/resolve لرقم مالوش log. بتظهر في list وshow، مش بتتجاهل بصمت."""
    ORPHANS.clear(); errors()
    return list(ORPHANS)


def errors(events=None):
    """الحالة من الأحداث. رقم متكرر = رفض (مفيش overwrite صامت). الحالات أحادية الاتجاه."""
    out = {}
    ORPHANS.clear()
    for e in (_read() if events is None else events):
        if e["event"] == "log":
            if e["id"] in out:
                die("الرقم %s متكرر في السجل: السجل فيه تصادم، مش هنخزّن فوقه" % e["id"])
            out[e["id"]] = {**e, "attempts": [{"n": 1, "ts": e["ts"], "result": "fail", "error": e["error"], "session": e.get("session")}],
                            "status": "open", "cause": None, "direct_close": False}
        elif e["id"] not in out:
            ORPHANS.append(e)
        else:
            x = out[e["id"]]
            if e["event"] == "retry":
                x["attempts"].append({"n": len(x["attempts"]) + 1, "ts": e["ts"], "result": e["result"], "error": e.get("error"),
                                      "session": e.get("session"), "note": e.get("note")})
                if e["result"] == "ok" and x["status"] == "open":
                    x["status"] = "recovered"
            elif e["event"] == "resolve":
                x["status"] = "resolved"; x["cause"] = e["cause"]; x["direct_close"] = bool(e.get("direct"))
    return out


def _next_id():
    nums = [int(m.group(1)) for e in _read() if e["event"] == "log" and (m := re.fullmatch(r"E-(\d+)", e["id"]))]
    return "E-%04d" % (max(nums, default=0) + 1)


def log(where, error_file, file, session, task=None, by=None):
    if not (session and session.strip()):
        die("--session إلزامي")
    if not (file and os.path.isfile(file)):
        die("--file إلزامي ولازم يكون ملف موجود")
    err = _text(error_file)
    h = _sha(file)
    with _lock():
        eid = _next_id()
        _append({"event": "log", "id": eid, "where": where, "error": err, "task": task, "session": session, "by": by,
                 "file": os.path.abspath(file), "hash": h})
    return eid


def retry(eid, result, session, error_file=None, note=None):
    if not (session and session.strip()):
        die("--session إلزامي")
    err = _text(error_file) if error_file else None
    if result == "fail" and err is None:
        die("retry بنتيجة fail لازم --error-file بالنص بالحرف")
    with _lock():
        x = errors().get(eid)
        if x is None:
            die("مفيش خطأ بالرقم ده: " + eid)
        if x["status"] == "resolved":
            die("%s اتقفل (resolved): مفيش retry بعد الإغلاق. سجّلي خطأ جديد لو رجع" % eid)
        return _append({"event": "retry", "id": eid, "result": result, "error": err, "session": session, "note": note})


def resolve(eid, cause, by, direct=False):
    if not (cause and cause.strip() and by):
        die("resolve لازم سبب ومين قرّره")
    with _lock():
        x = errors().get(eid)
        if x is None:
            die("مفيش خطأ بالرقم ده: " + eid)
        if x["status"] == "resolved":
            die("%s اتقفل قبل كده" % eid)
        if x["status"] == "open" and not direct:
            die("%s لسه open (ما فيش محاولة نجحت). الإغلاق المباشر بيحتاج --direct وسبب صريح (زي «مش هيتصلح»)" % eid)
        return _append({"event": "resolve", "id": eid, "cause": cause, "by": by, "direct": bool(direct and x["status"] == "open")})


def migrate(apply=False):
    """يرقّم من جديد أي log مكرر الرقم (الأحداث اللي بعده بتتبع آخر log بالرقم ده)، ويعلّم السطر بـrenumbered_from وmigrated_at.
    افتراضي dry-run. --apply: نسخة copy2 في .bak-<وقت>، وكتابة في .tmp + fsync ثم os.replace (لو وقعت في النص errors.jsonl الأصلي سليم). بيرجع عدد الأرقام اللي اتغيرت."""
    with _lock():
        _repair_tail()
        recs = _read()
        seen, cur, changed, out = set(), {}, 0, []
        nxt = max([int(r["id"][2:]) for r in recs if r["event"] == "log"], default=0)
        for r in recs:
            r = dict(r)
            if r["event"] == "log":
                old = r["id"]
                if old in seen:
                    nxt += 1; r["id"] = "E-%04d" % nxt; r["renumbered_from"] = old; r["migrated_at"] = _now(); changed += 1
                seen.add(r["id"]); cur[old] = r["id"]
            else:
                r["id"] = cur.get(r["id"], r["id"])
            out.append(r)
        if apply and changed:
            import shutil
            bak = ERRORS_FILE + ".bak-" + datetime.now().strftime("%Y%m%dT%H%M%S")
            shutil.copy2(ERRORS_FILE, bak)            # نسخة، مش نقل: errors.jsonl فضل مكانه
            tmp = ERRORS_FILE + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    for r in out:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
                    f.flush(); os.fsync(f.fileno())
                shutil.copymode(ERRORS_FILE, tmp)      # نفس صلاحيات الأصلي
                os.replace(tmp, ERRORS_FILE)           # استبدال ذرّي
            except BaseException:
                try:
                    os.remove(tmp)                     # متسيبش .tmp مرمي
                except OSError:
                    pass
                raise
            d = os.open(os.path.dirname(ERRORS_FILE) or ".", os.O_RDONLY)
            try:
                os.fsync(d)
            finally:
                os.close(d)
        return changed


def main(argv=None):
    p = argparse.ArgumentParser(); s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("log"); a.add_argument("--where", required=True); a.add_argument("--error-file", required=True)
    a.add_argument("--file", required=True); a.add_argument("--session", required=True)
    for k in ("task", "by"): a.add_argument("--" + k)
    r = s.add_parser("retry"); r.add_argument("id"); r.add_argument("--result", required=True, choices=["ok", "fail"])
    r.add_argument("--session", required=True)
    for k in ("error-file", "note"): r.add_argument("--" + k)
    v = s.add_parser("resolve"); v.add_argument("id"); v.add_argument("--cause", required=True); v.add_argument("--by", required=True)
    v.add_argument("--direct", action="store_true")
    l = s.add_parser("list"); l.add_argument("--open", action="store_true")
    w = s.add_parser("show"); w.add_argument("id")
    m = s.add_parser("migrate"); m.add_argument("--apply", action="store_true")
    x = p.parse_args(argv)
    if x.cmd == "log": print(log(x.where, x.error_file, x.file, x.session, x.task, x.by))
    elif x.cmd == "retry": retry(x.id, x.result, x.session, x.error_file, x.note); print("retry مسجّل", x.id)
    elif x.cmd == "resolve": resolve(x.id, x.cause, x.by, x.direct); print("resolved", x.id)
    elif x.cmd == "list":
        for i, e in errors().items():
            if not x.open or e["status"] == "open":
                print(i, e["status"], e["where"], "محاولات:", len(e["attempts"]))
        for o in orphans():
            print("تحذير: حدث يتيم", o["event"], o["id"], "(مفيش log بالرقم ده)", file=sys.stderr)
    elif x.cmd == "show":
        e = errors().get(x.id) or die("مفيش خطأ بالرقم ده: " + x.id)
        print(json.dumps(e, ensure_ascii=False, indent=2))
    elif x.cmd == "migrate":
        n = migrate(x.apply); print(("اتغيّر " if x.apply else "هيتغيّر (dry-run) ") + str(n) + " رقم")
    return 0


if __name__ == "__main__":
    sys.exit(main())
