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
    ledger.move(tid, 'In Progress', 'رانيا', 'تقني', recorded_by='رانيا')
    ledger.move(tid, 'Under Review', 'رانيا', 'تقني', recorded_by='رانيا')
    ledger.approve(tid, 'ريم', 'مراجعة المحتوى', recorded_by='رانيا')
    ledger.move(tid, 'Completed', 'رانيا', 'تقني', recorded_by='رانيا')
    assert ledger.tasks()[tid]['state'] == 'Completed'


def test_illegal_transition_is_rejected(db):
    tid = make_task()
    with pytest.raises(ValueError) as exc:
        ledger.move(tid, 'Completed', 'رانيا', recorded_by='رانيا')
    assert 'انتقال مرفوض' in str(exc.value)


def test_approval_only_from_under_review(db):
    tid = make_task()
    with pytest.raises(ValueError):
        ledger.approve(tid, 'ريم', 'مراجعة المحتوى', recorded_by='رانيا')


def test_approval_needs_name_and_role(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', recorded_by='رانيا')
    ledger.move(tid, 'Under Review', 'رانيا', recorded_by='رانيا')
    with pytest.raises(ValueError):
        ledger.approve(tid, 'ريم', '', recorded_by='رانيا')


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
        ledger.move('T-9999', 'In Progress', 'رانيا', recorded_by='رانيا')


def test_ledger_is_append_only(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', recorded_by='رانيا')
    ledger.note(tid, 'ريم', 'محتاج تعديل بسيط', recorded_by='رانيا')
    with open(db, encoding='utf-8') as f:
        events = [json.loads(l) for l in f if l.strip()]
    assert [e['event'] for e in events] == ['created', 'moved', 'noted']


def test_summary_is_a_feed_not_the_nightly_report(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', recorded_by='رانيا')
    ledger.move(tid, 'Under Review', 'رانيا', recorded_by='رانيا')
    out = ledger.summary()
    assert out.startswith('ملخص السجل')
    assert 'تقرير' not in out.split('\n')[0]
    assert tid in out


def test_every_new_line_starts_with_schema_2(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', 'تقني', recorded_by='رانيا')
    lines = [json.loads(line) for line in open(db, encoding='utf-8') if line.strip()]
    assert all(list(l)[0] == 'schema' for l in lines)
    assert all(l['schema'] == 2 for l in lines)


def test_every_event_has_written_at_and_recorded_by(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', 'تقني', recorded_by='رانيا')
    ledger.note(tid, 'رانيا', 'ملاحظة', recorded_by='رانيا')
    for e in ledger.tasks()[tid]['history']:
        assert e['written_at']
        assert e['recorded_by']


def test_recorded_by_can_differ_from_actor(db):
    tid = make_task()
    ledger.note(tid, 'حميدو', 'كلامه', recorded_by='رانيا')
    e = ledger.tasks()[tid]['history'][-1]
    assert e['by'] == 'حميدو' and e['recorded_by'] == 'رانيا'


def test_approval_basis_is_a_field_not_a_note_sentence(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', recorded_by='رانيا')
    ledger.move(tid, 'Under Review', 'رانيا', recorded_by='رانيا')
    ledger.approve(tid, 'حميدو', 'النشر', basis='رفع الكتاب بنفسه 05:29', recorded_by='رانيا')
    e = ledger.tasks()[tid]['history'][-1]
    assert e['basis'] == 'رفع الكتاب بنفسه 05:29'
    assert e['note'] == '' and e['recorded_by'] == 'رانيا'


def test_backfilled_is_computed_at_read_time(db):
    tid = make_task()
    old = {'ts': '2026-12-05T05:00:00+02:00', 'event': 'noted', 'task': tid,
           'by': 'رانيا', 'text': 'سطر قديم من غير written_at'}
    late = {'schema': 2, 'ts': '2026-12-05T05:00:00+02:00', 'event': 'noted', 'task': tid,
            'by': 'رانيا', 'text': 'اتكتب بعد الحدث', 'written_at': '2026-12-05T05:10:00+02:00',
            'recorded_by': 'رانيا'}
    with open(db, 'a', encoding='utf-8') as f:
        f.write(json.dumps(old, ensure_ascii=False) + '\n')
        f.write(json.dumps(late, ensure_ascii=False) + '\n')
    h = ledger.tasks()[tid]['history']
    assert h[0]['backfilled'] is False   # الحدث الأول اتكتب في وقته
    assert h[1]['backfilled'] is None    # سطر قديم، مش معروف
    assert h[2]['backfilled'] is True    # اتكتب بعد الحدث


def test_old_lines_without_schema_stay_readable(db):
    with open(db, 'w', encoding='utf-8') as f:
        f.write(json.dumps({'ts': '2026-12-04T10:00:00+02:00', 'event': 'created',
                            'task': 'T-0001', 'title': 'قديمة', 'owner': 'رانيا',
                            'state': 'Pending'}, ensure_ascii=False) + '\n')
    t = ledger.tasks()['T-0001']
    assert t['title'] == 'قديمة' and t['state'] == 'Pending'
    assert t['history'][0]['schema'] == 1
    assert t['history'][0]['backfilled'] is None


def test_move_without_recorded_by_is_rejected(db):
    tid = make_task()
    with pytest.raises(ValueError) as exc:
        ledger.move(tid, 'In Progress', 'رانيا')
    assert '--recorded-by' in str(exc.value)


def test_approve_without_recorded_by_is_rejected(db):
    tid = make_task()
    ledger.move(tid, 'In Progress', 'رانيا', recorded_by='رانيا')
    ledger.move(tid, 'Under Review', 'رانيا', recorded_by='رانيا')
    with pytest.raises(ValueError) as exc:
        ledger.approve(tid, 'حميدو', 'النشر')
    assert '--recorded-by' in str(exc.value)


def test_note_without_recorded_by_is_rejected(db):
    tid = make_task()
    with pytest.raises(ValueError) as exc:
        ledger.note(tid, 'حميدو', 'كلامه')
    assert '--recorded-by' in str(exc.value)


def test_add_falls_back_to_owner_but_attach_stays_null(db, tmp_path):
    tid = make_task()
    f = tmp_path / 'x.txt'; f.write_text('x')
    ledger.attach(tid, str(f))
    h = ledger.tasks()[tid]['history']
    assert h[0]['recorded_by'] == 'رانيا'   # created: صاحب المهمة
    assert h[1]['recorded_by'] is None      # attached: مفيش افتراض


def test_actor_and_recorder_never_confused(db):
    tid = make_task()
    ledger.note(tid, 'حميدو', 'كلامه', recorded_by='رانيا')
    e = ledger.tasks()[tid]['history'][-1]
    assert e['by'] == 'حميدو' and e['recorded_by'] == 'رانيا'
