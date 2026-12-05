import pytest

import errors


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(errors, 'ERRORS_FILE', str(tmp_path / 'e.jsonl'))
    p = tmp_path / 'err.txt'
    p.write_text('الملف غير قابل للقراءة.\n', encoding='utf-8')
    return str(p), tmp_path


def test_log_keeps_error_verbatim_and_file_hash(db):
    err, tp = db
    f = tp / 'v.mp4'; f.write_bytes(b'abc')
    eid = errors.log('youtube-upload', err, file=str(f), session='s1')
    e = errors.errors()[eid]
    assert e['error'] == 'الملف غير قابل للقراءة.\n'
    assert e['hash'].startswith('sha256:') and e['status'] == 'open' and len(e['attempts']) == 1


def test_empty_error_text_refused(db):
    _, tp = db
    z = tp / 'z.txt'; z.write_text('  \n')
    with pytest.raises(SystemExit):
        errors.log('x', str(z))


def test_retry_attempts_and_recovery(db):
    err, _ = db
    eid = errors.log('x', err)
    errors.retry(eid, 'fail', error_file=err, session='s2')
    assert errors.errors()[eid]['status'] == 'open' and len(errors.errors()[eid]['attempts']) == 2
    errors.retry(eid, 'ok', session='s3')
    assert errors.errors()[eid]['status'] == 'recovered' and len(errors.errors()[eid]['attempts']) == 3


def test_failed_retry_needs_error_text(db):
    err, _ = db
    eid = errors.log('x', err)
    with pytest.raises(SystemExit):
        errors.retry(eid, 'fail')


def test_resolve_needs_cause_and_unknown_id_refused(db):
    err, _ = db
    eid = errors.log('x', err)
    with pytest.raises(SystemExit):
        errors.resolve(eid, ' ', 'رانيا')
    with pytest.raises(SystemExit):
        errors.retry('E-9999', 'ok')
    errors.resolve(eid, 'سبب مثبت', 'رانيا')
    assert errors.errors()[eid]['status'] == 'resolved'


def test_append_only_history_kept(db):
    err, _ = db
    eid = errors.log('x', err); errors.retry(eid, 'ok')
    import json
    lines = open(errors.ERRORS_FILE, encoding='utf-8').read().splitlines()
    assert len(lines) == 2 and json.loads(lines[0])['event'] == 'log'
