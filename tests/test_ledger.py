import json

import pytest

import ledger


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = str(tmp_path / 'ledger.jsonl')
    monkeypatch.setattr(ledger, 'LEDGER_FILE', path)
    return path


def make_task(**kw):
    return ledger.add(kw.get('title', 'حزمة قالب الأسبوع'), kw.get('owner', 'رانيا'), 'تقني')


def test_add_creates_pending_task(db):
    tid = make_task()
    t = ledger.tasks()[tid]
    assert t['state'] == 'Pending' and t['owner'] == 'رانيا'


def test_task_without_owner_is_rejected(db):
    with pytest.raises(ValueError):
        ledger.add('مهمة', '  ')


def test_happy_path_to_completed(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', 'تقني')
    ledger.move(tid, 'Under Review', 'رانيا', 'تقني')
    ledger.approve(tid, 'ريم', 'مراجعة المحتوى')
    ledger.move(tid, 'Completed', 'رانيا', 'تقني')
    assert ledger.tasks()[tid]['state'] == 'Completed'


def test_illegal_transition_is_rejected(db):
    tid = make_task()
    with pytest.raises(ValueError) as exc:
        ledger.move(tid, 'Completed', 'رانيا')
    assert 'انتقال مرفوض' in str(exc.value)


def test_approval_only_from_under_review(db):
    tid = make_task()
    with pytest.raises(ValueError):
        ledger.approve(tid, 'ريم', 'مراجعة المحتوى')


def test_approval_needs_name_and_role(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا')
    ledger.move(tid, 'Under Review', 'رانيا')
    with pytest.raises(ValueError):
        ledger.approve(tid, 'ريم', '')


def test_attach_records_hash(db, tmp_path):
    tid = make_task()
    f = tmp_path / 'card.png'
    f.write_bytes(b'bytes')
    ledger.attach(tid, str(f))
    files = ledger.tasks()[tid]['files']
    assert files and len(files[0]['sha256']) == 64


def test_attach_missing_file(db):
    tid = make_task()
    with pytest.raises(FileNotFoundError):
        ledger.attach(tid, '/tmp/definitely-not-here.png')


def test_unknown_task_is_rejected(db):
    with pytest.raises(KeyError):
        ledger.move('T-9999', 'In Progress', 'رانيا')


def test_ledger_is_append_only(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا')
    ledger.note(tid, 'ريم', 'محتاج تعديل بسيط')
    with open(db, encoding='utf-8') as f:
        events = [json.loads(l) for l in f if l.strip()]
    assert [e['event'] for e in events] == ['created', 'moved', 'noted']


def test_summary_is_a_feed_not_the_nightly_report(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا')
    ledger.move(tid, 'Under Review', 'رانيا')
    out = ledger.summary()
    assert out.startswith('ملخص السجل')
    assert 'تقرير' not in out.split('\n')[0]
    assert tid in out
