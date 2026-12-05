import json
import os
import subprocess
import sys

import pytest

import errors

HERE = os.path.dirname(os.path.abspath(errors.__file__))


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(errors, 'ERRORS_FILE', str(tmp_path / 'e.jsonl'))
    p = tmp_path / 'err.txt'
    p.write_text('الملف غير قابل للقراءة.\n', encoding='utf-8')
    f = tmp_path / 'v.mp4'; f.write_bytes(b'abc')
    return str(p), str(f), tmp_path


def mk(db, **kw):
    err, f, _ = db
    return errors.log(kw.get('where', 'youtube-upload'), err, f, kw.get('session', 's1'))


def test_log_keeps_error_verbatim_hash_and_session(db):
    eid = mk(db)
    e = errors.errors()[eid]
    assert e['error'] == 'الملف غير قابل للقراءة.\n'
    assert e['hash'].startswith('sha256:') and e['session'] == 's1' and e['status'] == 'open' and len(e['attempts']) == 1


def test_file_hash_session_are_mandatory(db):
    err, f, tp = db
    with pytest.raises(SystemExit):
        errors.log('x', err, f, None)
    with pytest.raises(SystemExit):
        errors.log('x', err, f, '  ')
    with pytest.raises(SystemExit):
        errors.log('x', err, str(tp / 'nope.mp4'), 's')


def test_empty_error_text_refused(db):
    _, f, tp = db
    z = tp / 'z.txt'; z.write_text('  \n')
    with pytest.raises(SystemExit):
        errors.log('x', str(z), f, 's')


def test_non_utf8_error_refused_not_replaced(db):
    _, f, tp = db
    b = tp / 'bad.txt'; b.write_bytes(b'caf\xe9 \xff\xfe')
    with pytest.raises(SystemExit):
        errors.log('x', str(b), f, 's')
    assert not os.path.exists(errors.ERRORS_FILE)


def test_state_order_open_recovered_resolved(db):
    err, _, _ = db
    eid = mk(db)
    errors.retry(eid, 'fail', 's2', error_file=err)
    assert errors.errors()[eid]['status'] == 'open' and len(errors.errors()[eid]['attempts']) == 2
    errors.retry(eid, 'ok', 's3')
    assert errors.errors()[eid]['status'] == 'recovered'
    errors.resolve(eid, 'سبب مثبت', 'رانيا')
    x = errors.errors()[eid]
    assert x['status'] == 'resolved' and x['direct_close'] is False


def test_retry_after_resolve_rejected_and_state_never_goes_back(db):
    eid = mk(db)
    errors.resolve(eid, 'مش هيتصلح: سبب', 'رانيا', direct=True)
    with pytest.raises(SystemExit):
        errors.retry(eid, 'ok', 's9')
    assert errors.errors()[eid]['status'] == 'resolved'
    with pytest.raises(SystemExit):
        errors.resolve(eid, 'تاني', 'رانيا', direct=True)


def test_resolve_from_open_needs_direct_and_is_recorded(db):
    eid = mk(db)
    with pytest.raises(SystemExit):
        errors.resolve(eid, 'سبب', 'رانيا')
    errors.resolve(eid, 'مش هيتصلح: سبب', 'رانيا', direct=True)
    assert errors.errors()[eid]['direct_close'] is True


def test_failed_retry_needs_error_text_and_resolve_needs_cause(db):
    eid = mk(db)
    with pytest.raises(SystemExit):
        errors.retry(eid, 'fail', 's2')
    with pytest.raises(SystemExit):
        errors.resolve(eid, ' ', 'رانيا', direct=True)


def test_retry_unknown_id_is_friendly_not_keyerror(db):
    with pytest.raises(SystemExit) as ei:
        errors.retry('E-9999', 'ok', 's')
    assert 'مفيش خطأ' in str(ei.value)


def test_torn_last_line_skipped_and_kept_aside(db):
    eid = mk(db)
    with open(errors.ERRORS_FILE, 'ab') as f:
        f.write(b'{"schema": 2, "event": "retry", "id": "E-00')
    assert errors.errors()[eid]['status'] == 'open'   # القراءة ما بتتكسرش
    eid2 = mk(db)                                     # والكتابة بعدها بتنضّف الذيل
    assert eid2 == 'E-0002'
    assert open(errors.ERRORS_FILE + '.torn', 'rb').read().startswith(b'{"schema": 2, "event": "retry"')
    assert len(errors.errors()) == 2


def test_corrupt_middle_line_refuses(db):
    mk(db)
    with open(errors.ERRORS_FILE, 'ab') as f:
        f.write(b'not json\n')
    with pytest.raises(SystemExit):
        errors.errors()


def test_duplicate_id_in_file_refused_not_overwritten(db):
    mk(db)
    line = open(errors.ERRORS_FILE, encoding='utf-8').read()
    open(errors.ERRORS_FILE, 'a', encoding='utf-8').write(line)
    with pytest.raises(SystemExit):
        errors.errors()


def test_parallel_logs_get_unique_ids(db):
    err, f, tp = db
    path = errors.ERRORS_FILE
    code = ("import sys; sys.path.insert(0, %r); import errors; errors.ERRORS_FILE = %r; "
            "errors.log('w'+sys.argv[1], %r, %r, 's'+sys.argv[1])") % (HERE, path, err, f)
    ps = [subprocess.Popen([sys.executable, '-c', code, str(i)]) for i in range(24)]
    assert all(p.wait() == 0 for p in ps)
    lines = [json.loads(l) for l in open(path, encoding='utf-8')]
    ids = [l['id'] for l in lines]
    assert len(ids) == 24 and len(set(ids)) == 24
    assert len(errors.errors()) == 24


def test_orphan_events_are_reported_not_ignored(db):
    mk(db)
    with open(errors.ERRORS_FILE, 'a', encoding='utf-8') as f:
        f.write(json.dumps({'schema': 2, 'ts': 't', 'event': 'retry', 'id': 'E-0099', 'result': 'ok', 'session': 's'}) + '\n')
    errors.errors()
    assert [o['id'] for o in errors.orphans()] == ['E-0099']


@pytest.mark.parametrize('bad', [{'id': 'E-0001'}, {'event': 'log'}, {'event': 'zzz', 'id': 'E-0001'}, {'event': 'log', 'id': 'x'}, []])
def test_read_validates_id_and_event(db, bad):
    open(errors.ERRORS_FILE, 'w', encoding='utf-8').write(json.dumps(bad) + '\n')
    with pytest.raises(SystemExit):
        errors._read()


def test_migrate_renumbers_duplicates_dry_run_then_apply(db):
    mk(db)
    line = open(errors.ERRORS_FILE, encoding='utf-8').read()
    open(errors.ERRORS_FILE, 'a', encoding='utf-8').write(line)
    assert errors.migrate() == 1 and line * 2 == open(errors.ERRORS_FILE, encoding='utf-8').read()  # dry-run ما بيغيّرش
    assert errors.migrate(apply=True) == 1
    ids = [json.loads(l)['id'] for l in open(errors.ERRORS_FILE, encoding='utf-8')]
    assert ids == ['E-0001', 'E-0002']
    rec = json.loads(open(errors.ERRORS_FILE, encoding='utf-8').read().splitlines()[1])
    assert rec['renumbered_from'] == 'E-0001' and rec['migrated_at']
    assert len(errors.errors()) == 2
    assert any('.bak-' in n for n in os.listdir(os.path.dirname(errors.ERRORS_FILE)))
    assert errors.migrate(apply=True) == 0


def test_migrate_crash_midway_leaves_original_untouched(db, monkeypatch):
    mk(db)
    line = open(errors.ERRORS_FILE, encoding='utf-8').read()
    open(errors.ERRORS_FILE, 'a', encoding='utf-8').write(line)
    before = open(errors.ERRORS_FILE, 'rb').read()
    real = json.dumps
    calls = {'n': 0}

    def boom(*a, **k):
        calls['n'] += 1
        if calls['n'] == 2:
            raise RuntimeError('crash')
        return real(*a, **k)
    monkeypatch.setattr(errors.json, 'dumps', boom)
    with pytest.raises(RuntimeError):
        errors.migrate(apply=True)
    monkeypatch.setattr(errors.json, 'dumps', real)
    assert open(errors.ERRORS_FILE, 'rb').read() == before          # الأصل سليم ومكانه
    names = os.listdir(os.path.dirname(errors.ERRORS_FILE))
    assert any('.bak-' in n for n in names)                          # النسخة اتعملت (copy مش move)
    assert not any(n.endswith('.tmp') for n in names)               # .tmp اتشال


def test_migrate_keeps_original_file_mode(db):
    mk(db)
    line = open(errors.ERRORS_FILE, encoding='utf-8').read()
    open(errors.ERRORS_FILE, 'a', encoding='utf-8').write(line)
    os.chmod(errors.ERRORS_FILE, 0o640)
    errors.migrate(apply=True)
    assert (os.stat(errors.ERRORS_FILE).st_mode & 0o777) == 0o640
