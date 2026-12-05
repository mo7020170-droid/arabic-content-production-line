import json
from datetime import date

import dashboard as db


def w(p, rows):
    p.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')


def created(tid, title, due='', state='Pending'):
    return {'ts': '2026-12-05T05:00:00+02:00', 'event': 'created', 'task': tid, 'title': title, 'owner': 'x', 'role': 'r',
            'due': due, 'channel': 'kdp', 'priority': 'normal', 'state': state}


def page(tmp_path, ledger, errors=None, today=date(2026, 12, 6)):
    lp = tmp_path / 'l.jsonl'; w(lp, ledger)
    ep = tmp_path / 'e.jsonl'
    if errors is not None:
        w(ep, errors)
    d = db.collect(str(lp), str(ep), today)
    return d, db.render(d)


def test_title_is_escaped(tmp_path):
    _, h = page(tmp_path, [created('T-1', '<script>alert(1)</script>')])
    assert '<script>alert' not in h and '&lt;script&gt;' in h


def test_overdue_only_when_open_and_past(tmp_path):
    _, h = page(tmp_path, [created('T-1', 'a', due='2026-12-01'), created('T-2', 'b', due='2026-12-01', state='Completed'),
                           created('T-3', 'c', due='2026-12-30'), created('T-4', 'd', due='بكرة')])
    assert h.count('متأخرة') == 1 and 'تاريخ مش مفهوم' in h


def test_missing_errors_file_is_said_not_hidden(tmp_path):
    d, h = page(tmp_path, [created('T-1', 'a')])
    assert any('مش موجود' in n for n in d['notes']) and 'ملف الأخطاء مش موجود' in h


def test_empty_ledger_says_empty(tmp_path):
    _, h = page(tmp_path, [], errors=[])
    assert 'مفيش مهام' in h and 'مفيش اعتمادات' in h and 'مفيش أخطاء' in h


def test_corrupt_errors_log_reported(tmp_path):
    lp = tmp_path / 'l.jsonl'; w(lp, [created('T-1', 'a')])
    ep = tmp_path / 'e.jsonl'; ep.write_text('{bad\n{"event":"log","id":"E-0001"}\n', encoding='utf-8')
    d = db.collect(str(lp), str(ep), date(2026, 12, 6))
    assert any('متكسّر' in n for n in d['notes'])


def test_main_writes_file_and_does_not_touch_sources(tmp_path):
    lp = tmp_path / 'l.jsonl'; w(lp, [created('T-1', 'a')]); before = lp.read_bytes()
    out = tmp_path / 'o.html'
    assert db.main(['--ledger', str(lp), '--errors', str(tmp_path / 'none.jsonl'), '--out', str(out), '--today', '2026-12-06']) == 0
    assert lp.read_bytes() == before and 'T-1' in out.read_text(encoding='utf-8')
    assert 'http://' not in out.read_text(encoding='utf-8') and 'https://' not in out.read_text(encoding='utf-8')


def test_backfill_unknown_when_no_written_at(tmp_path):
    ev = {'ts': '2026-12-05T05:30:00+02:00', 'event': 'approved', 'task': 'T-1', 'by': 'x', 'role': 'r', 'note': ''}
    _, h = page(tmp_path, [created('T-1', 'a'), ev])
    assert 'غير معروف' in h
