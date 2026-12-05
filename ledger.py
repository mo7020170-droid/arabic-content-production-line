#!/usr/bin/env python3
"""ledger.py — سجل مهام واحد: كل مهمة بسطر، وحالتها من الأحداث.

ليه موجود: حالة الشغل عندنا عايشة في محادثات. الملف ده بيدي مكان واحد تقرا منه
«إيه اللي شغال، ومين مسؤوله، ووصل لفين، ومين اعتمده».

مش من شغله: مش بيوافق، مش بيوزّع شغل، مش بينشر، مش بيقيّم حد، ومش بيكتب تقرير الليل.

حدود الحقيقة (مهم): السجل ده حقيقة **خط الإنتاج** بس — إيه اللي اتعمل، بإيه، ومين اعتمده.
موافقات حميدو وقراراته، وأي شغل بره خط الإنتاج، مرجعهم مكان تاني مش هنا.
وتقرير الليل بيفضل بتاع صاحبه؛ السجل بيغذيه بملخص، مش بيكتبه.

السجل append-only: ملف JSONL، كل سطر حدث، وحالة المهمة بتتحسب من آخر حدث.
مفيش تعديل ولا حذف — أي تصحيح بيبقى حدث جديد.

الاستخدام:
  python3 ledger.py add --title "حزمة قالب الأسبوع" --owner "رانيا" --role "تقني" --due 2026-12-04T11:00
  python3 ledger.py move T-0001 --to "In Progress" --by "رانيا" --role "تقني"
  python3 ledger.py attach T-0001 --file out/post/card.png
  python3 ledger.py approve T-0001 --by "ريم" --role "مراجعة المحتوى" --note "الكارتين والكابشن"
  python3 ledger.py list --open
  python3 ledger.py show T-0001
  python3 ledger.py summary
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER_FILE = os.environ.get('LEDGER_FILE') or os.path.join(HERE, 'ledger.jsonl')

STATES = ['Pending', 'Assigned', 'In Progress', 'Under Review', 'Approved', 'Rejected', 'Failed', 'Completed']
OPEN_STATES = {'Pending', 'Assigned', 'In Progress', 'Under Review'}

# نسخة المخطط: كل سطر جديد بيبدأ بـ"schema": 2. السطور القديمة من غير الحقل معناها 1.
SCHEMA = 2
# فرق أكبر من كده بين ts و written_at = السطر اتكتب بعد الحدث (backfilled).
BACKFILL_SECONDS = 60

# الانتقالات المسموحة. أي انتقال مش موجود هنا بيترفض برسالة.
TRANSITIONS = {
    'Pending': {'Assigned', 'In Progress', 'Failed'},
    'Assigned': {'In Progress', 'Failed', 'Pending'},
    'In Progress': {'Under Review', 'Failed'},
    'Under Review': {'Approved', 'Rejected', 'In Progress'},
    'Rejected': {'In Progress', 'Failed'},
    'Approved': {'Completed', 'In Progress'},
    'Failed': {'In Progress', 'Pending'},
    'Completed': set(),
}


def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def _parse_ts(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def backfilled(event):
    """محسوب وقت القراءة، مش مكتوب بإيد: السطر اتكتب بعد الحدث بفترة؟
    None يعني مش معروف — سطر قديم من غير written_at."""
    written = _parse_ts(event.get('written_at'))
    happened = _parse_ts(event.get('ts'))
    if written is None or happened is None:
        return None
    return abs((written - happened).total_seconds()) > BACKFILL_SECONDS


def _read(path=None):
    path = path or LEDGER_FILE
    if not os.path.isfile(path):
        return []
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def _stamp(event, recorded_by='', fallback=''):
    """بيضيف written_at و recorded_by. الـfallback مسموح في created بس (صاحب المهمة)،
    وفي move/approve/note الاسم مطلوب صريح — عشان محدش ينسب سطر لحد غلط بصمت."""
    event['written_at'] = _now()
    event['recorded_by'] = (recorded_by or fallback).strip() or None
    return event


def _require_recorder(recorded_by):
    if not recorded_by.strip():
        raise ValueError('اسم اللي كتب السطر مطلوب — --recorded-by '
                         '(مش بنفترضه من صاحب الحدث)')
    return recorded_by.strip()


def _append(event, path=None):
    path = path or LEDGER_FILE
    line = {'schema': SCHEMA, **event}
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(line, ensure_ascii=False) + '\n')


def tasks(events=None):
    """المهام مجمّعة من الأحداث: {id: {'title':..., 'state':..., 'history': [...]}}"""
    events = events if events is not None else _read()
    out = {}
    for e in events:
        tid = e['task']
        t = out.setdefault(tid, {'id': tid, 'state': None, 'history': []})
        e = dict(e)
        e.setdefault('schema', 1)
        e['backfilled'] = backfilled(e)
        t['history'].append(e)
        if e['event'] == 'created':
            t.update({k: e.get(k) for k in ('title', 'owner', 'role', 'due', 'channel', 'priority')})
            t['state'] = e.get('state', 'Pending')
        elif e['event'] == 'moved':
            t['state'] = e['to']
        elif e['event'] == 'approved':
            t['state'] = 'Approved'
            t['approved_by'] = e['by']
            t['approved_role'] = e.get('role', '')
            t['approved_at'] = e['ts']
        elif e['event'] == 'attached':
            t.setdefault('files', []).append({'path': e['path'], 'sha256': e.get('sha256', '')})
        elif e['event'] == 'noted':
            t.setdefault('notes', []).append({'by': e['by'], 'text': e['text'], 'ts': e['ts']})
    return out


def next_id(events):
    n = sum(1 for e in events if e['event'] == 'created') + 1
    return f'T-{n:04d}'


def add(title, owner, role='', due='', channel='', priority='normal', recorded_by='', path=None):
    if not title.strip():
        raise ValueError('عنوان المهمة مطلوب')
    if not owner.strip():
        raise ValueError('صاحبة المهمة مطلوبة — مهمة من غير مسؤول مش مهمة')
    events = _read(path)
    tid = next_id(events)
    event = {'ts': _now(), 'event': 'created', 'task': tid, 'title': title.strip(),
             'owner': owner.strip(), 'role': role.strip(), 'due': due.strip(),
             'channel': channel.strip(), 'priority': priority, 'state': 'Pending'}
    _stamp(event, recorded_by, fallback=owner.strip())
    _append(event, path)
    return tid


def _require(tid, path=None):
    t = tasks(_read(path)).get(tid)
    if not t:
        raise KeyError(f'مهمة {tid} مش موجودة في السجل')
    return t


def move(tid, to, by, role='', note='', recorded_by='', path=None):
    if to not in STATES:
        raise ValueError(f'حالة مش معروفة: {to} — المتاح: {", ".join(STATES)}')
    t = _require(tid, path)
    current = t['state']
    if to not in TRANSITIONS.get(current, set()):
        raise ValueError(f'انتقال مرفوض: {current} ← {to}. المسموح من {current}: '
                         f'{", ".join(sorted(TRANSITIONS.get(current, set()))) or "مفيش"}')
    if not by.strip():
        raise ValueError('اسم اللي حرّك المهمة مطلوب')
    event = {'ts': _now(), 'event': 'moved', 'task': tid, 'from': current, 'to': to,
             'by': by.strip(), 'role': role.strip(), 'note': note.strip()}
    _require_recorder(recorded_by)
    _stamp(event, recorded_by)
    _append(event, path)
    return event


def approve(tid, by, role='', note='', basis='', recorded_by='', path=None):
    t = _require(tid, path)
    if t['state'] != 'Under Review':
        raise ValueError(f'الاعتماد بيحصل من حالة Under Review بس — المهمة دلوقتي {t["state"]}')
    if not by.strip() or not role.strip():
        raise ValueError('اسم المعتمد ودوره مطلوبين')
    event = {'ts': _now(), 'event': 'approved', 'task': tid, 'by': by.strip(),
             'role': role.strip(), 'note': note.strip(), 'basis': basis.strip()}
    _require_recorder(recorded_by)
    _stamp(event, recorded_by)
    _append(event, path)
    return event


def attach(tid, file_path, recorded_by='', path=None):
    _require(tid, path)
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f'ملف مش موجود: {file_path}')
    import hashlib
    h = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    event = {'ts': _now(), 'event': 'attached', 'task': tid, 'path': file_path,
             'sha256': h.hexdigest(), 'bytes': os.path.getsize(file_path)}
    _stamp(event, recorded_by)
    _append(event, path)
    return event


def note(tid, by, text, recorded_by='', path=None):
    _require(tid, path)
    event = {'ts': _now(), 'event': 'noted', 'task': tid, 'by': by.strip(), 'text': text.strip()}
    _require_recorder(recorded_by)
    _stamp(event, recorded_by)
    _append(event, path)
    return event


def summary(events=None, day=None):
    """ملخص من السجل يغذي تقرير الليل — مش تقرير الليل نفسه."""
    ts = tasks(events)
    day = day or _now()[:10]
    lines = [f'ملخص السجل — {day}', '']
    done = [t for t in ts.values() if t['state'] == 'Completed' and t['history'][-1]['ts'][:10] == day]
    ready = [t for t in ts.values() if t['state'] == 'Approved']
    stopped = [t for t in ts.values() if t['state'] in ('Failed', 'Rejected')]
    waiting = [t for t in ts.values() if t['state'] == 'Under Review']
    lines.append('١) خلص النهاردة: ' + (', '.join(f'{t["id"]} {t["title"]}' for t in done) or 'مفيش'))
    lines.append('٢) جاهز ومستني نشر: ' + (', '.join(f'{t["id"]} {t["title"]}' for t in ready) or 'مفيش'))
    lines.append('٣) متوقف: ' + (', '.join(f'{t["id"]} {t["title"]} ({t["state"]})' for t in stopped) or 'مفيش'))
    lines.append('٤) مستني اعتماد: ' + (', '.join(f'{t["id"]} {t["title"]}' for t in waiting) or 'مفيش'))
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description='سجل مهام واحد')
    sub = ap.add_subparsers(dest='cmd', required=True)

    a = sub.add_parser('add'); a.add_argument('--title', required=True); a.add_argument('--owner', required=True)
    a.add_argument('--role', default=''); a.add_argument('--due', default=''); a.add_argument('--channel', default='')
    a.add_argument('--priority', default='normal'); a.add_argument('--recorded-by', default='')

    m = sub.add_parser('move'); m.add_argument('task'); m.add_argument('--to', required=True)
    m.add_argument('--by', required=True); m.add_argument('--role', default=''); m.add_argument('--note', default='')
    m.add_argument('--recorded-by', default='')

    ap_ = sub.add_parser('approve'); ap_.add_argument('task'); ap_.add_argument('--by', required=True)
    ap_.add_argument('--role', required=True); ap_.add_argument('--note', default='')
    ap_.add_argument('--basis', default=''); ap_.add_argument('--recorded-by', default='')

    at = sub.add_parser('attach'); at.add_argument('task'); at.add_argument('--file', required=True)
    at.add_argument('--recorded-by', default='')

    n = sub.add_parser('note'); n.add_argument('task'); n.add_argument('--by', required=True); n.add_argument('--text', required=True)
    n.add_argument('--recorded-by', default='')

    l = sub.add_parser('list'); l.add_argument('--open', action='store_true'); l.add_argument('--state')
    l.add_argument('--owner')

    s = sub.add_parser('show'); s.add_argument('task')

    r = sub.add_parser('summary'); r.add_argument('--day')

    args = ap.parse_args()
    try:
        if args.cmd == 'add':
            print('اتضافت ' + add(args.title, args.owner, args.role, args.due, args.channel, args.priority, args.recorded_by))
        elif args.cmd == 'move':
            e = move(args.task, args.to, args.by, args.role, args.note, args.recorded_by)
            print(f'{args.task}: {e["from"]} ← {e["to"]} ({e["by"]})')
        elif args.cmd == 'approve':
            e = approve(args.task, args.by, args.role, args.note, args.basis, args.recorded_by)
            print(f'{args.task}: اتاعتمد من {e["by"]} — {e["role"]} — {e["ts"]}')
        elif args.cmd == 'attach':
            e = attach(args.task, args.file, args.recorded_by)
            print(f'{args.task}: اتعلّق {e["path"]} — {e["sha256"][:16]}…')
        elif args.cmd == 'note':
            note(args.task, args.by, args.text, args.recorded_by); print(f'{args.task}: اتضافت ملاحظة')
        elif args.cmd == 'list':
            ts = tasks()
            rows = [t for t in ts.values() if (not args.open or t['state'] in OPEN_STATES)
                    and (not args.state or t['state'] == args.state)
                    and (not args.owner or t.get('owner') == args.owner)]
            if not rows:
                print('مفيش مهام مطابقة')
            for t in rows:
                print(f'{t["id"]}  {t["state"]:<12}  {t.get("owner", ""):<10}  {t["title"]}')
        elif args.cmd == 'show':
            t = _require(args.task)
            print(json.dumps(t, ensure_ascii=False, indent=1))
        elif args.cmd == 'summary':
            print(summary(day=args.day))
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(f'خطأ: {exc}')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
