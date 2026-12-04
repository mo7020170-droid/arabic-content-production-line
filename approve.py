#!/usr/bin/env python3
"""approve.py — بصمة الملف ومين اعتمده.

المشكلة اللي بيمنعها: ملف بيتعتمد، وبعدين بيتغير بايت واحد، وبينشر وهو مش اللي اتعتمد.
أو ملف بينشر ومحدش عارف مين اعتمده. الأداة دي بتسجّل الاعتماد ببصمة SHA-256 واسم المعتمد
ووقته، وبتتحقق إن اللي هينشر هو نفسه اللي اتعتمد.

الأداة بتسجّل بس — مش بتنشر، ومش بتبعت، ومش بتوافق على حد. الاعتماد البشري لسه بشري.

الاستخدام:
  python3 approve.py record --by "ريم" [--note "مراجعة السكريبت"] card.png caption.txt
  python3 approve.py verify card.png caption.txt      # يرجع 1 لو أي ملف مش مطابق
  python3 approve.py show card.png
  python3 approve.py log [--limit 20]
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.environ.get('APPROVALS_FILE') or os.path.join(HERE, 'approvals.jsonl')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _key(path):
    """مفتاح ثابت للملف: المسار النسبي للمستودع لو جواه، وإلا المسار المطلق."""
    full = os.path.abspath(path)
    try:
        rel = os.path.relpath(full, HERE)
        if not rel.startswith('..'):
            return rel
    except ValueError:
        pass
    return full


def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def record(paths, by, role='', note=''):
    """تسجيل اعتماد: سطر واحد لكل ملف، بالبصمة والاسم والدور والوقت."""
    if not by or not by.strip():
        raise ValueError('اسم المعتمد مطلوب — الاعتماد من غير اسم مش اعتماد')
    if not role or not role.strip():
        raise ValueError('دور المعتمد مطلوب — الاسم لوحده مش كفاية')
    missing = [p for p in paths if not os.path.isfile(p)]
    if missing:
        raise FileNotFoundError('ملفات مش موجودة: ' + ', '.join(missing))
    lines = []
    for p in paths:
        entry = {'ts': _now(), 'by': by.strip(), 'role': role.strip(), 'note': note.strip(),
                 'path': _key(p), 'sha256': sha256(p), 'bytes': os.path.getsize(p)}
        lines.append(entry)
    with open(LEDGER, 'a', encoding='utf-8') as f:
        for entry in lines:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return lines


def latest(path):
    """آخر اعتماد لملف واحد، أو None."""
    key = _key(path)
    found = None
    if not os.path.isfile(LEDGER):
        return None
    with open(LEDGER, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            if entry.get('path') == key:
                found = entry
    return found


def verify(paths):
    """(نجح؟، قايمة مشاكل). المشكلة بالعربي وفيها السبب."""
    problems = []
    for p in paths:
        if not os.path.isfile(p):
            problems.append(f'{p}: الملف مش موجود')
            continue
        entry = latest(p)
        if not entry:
            problems.append(f'{p}: مفيش اعتماد مسجّل')
            continue
        current = sha256(p)
        if current != entry['sha256']:
            problems.append(f'{p}: الملف اتغير بعد اعتماد {entry["by"]} — {entry.get("role", "")} ({entry["ts"]}) — '
                            f'البصمة اتعملت {current[:12]} والمتوقعة {entry["sha256"][:12]}')
    return (not problems), problems


def main():
    ap = argparse.ArgumentParser(description='بصمة الملف ومين اعتمده')
    sub = ap.add_subparsers(dest='cmd', required=True)

    r = sub.add_parser('record', help='تسجيل اعتماد ملفات')
    r.add_argument('--by', required=True, help='اسم اللي اعتمد')
    r.add_argument('--role', required=True, help='دور اللي اعتمد، مثال: مراجعة المحتوى')
    r.add_argument('--note', default='', help='ملاحظة قصيرة')
    r.add_argument('files', nargs='+')

    v = sub.add_parser('verify', help='التأكد إن الملفات زي ما اتعمدت')
    v.add_argument('files', nargs='+')

    s = sub.add_parser('show', help='آخر اعتماد لملف')
    s.add_argument('file')

    lg = sub.add_parser('log', help='آخر الاعتمادات')
    lg.add_argument('--limit', type=int, default=20)

    a = ap.parse_args()

    if a.cmd == 'record':
        try:
            entries = record(a.files, a.by, a.role, a.note)
        except (ValueError, FileNotFoundError) as exc:
            print(f'خطأ: {exc}')
            return 2
        for e in entries:
            print(f'اتسجل اعتماد {e["path"]} — {e["sha256"][:16]}… — {e["by"]} ({e["role"]}) — {e["ts"]}')
        return 0

    if a.cmd == 'verify':
        ok, problems = verify(a.files)
        if ok:
            print(f'تمام: {len(a.files)} ملف مطابق لاعتماده')
            return 0
        for p in problems:
            print('مش مطابق — ' + p)
        return 1

    if a.cmd == 'show':
        entry = latest(a.file)
        if not entry:
            print(f'مفيش اعتماد مسجّل لـ {a.file}')
            return 1
        print(json.dumps(entry, ensure_ascii=False, indent=1))
        return 0

    if a.cmd == 'log':
        if not os.path.isfile(LEDGER):
            print('مفيش سجل اعتمادات لسه')
            return 0
        with open(LEDGER, encoding='utf-8') as f:
            entries = [json.loads(l) for l in f if l.strip()]
        for e in entries[-a.limit:]:
            print(f'{e["ts"]}  {e["by"]} ({e.get("role", "")})  {e["sha256"][:12]}…  {e["path"]}')
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
