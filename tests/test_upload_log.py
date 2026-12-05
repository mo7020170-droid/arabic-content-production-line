import hashlib, json, os, subprocess, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(args):
    return subprocess.run([sys.executable, os.path.join(ROOT, 'upload_log.py')] + args, capture_output=True, text=True)


@pytest.fixture
def vid(tmp_path):
    f = tmp_path / 'f.mp4'; f.write_bytes(os.urandom(1000))
    return f, hashlib.sha256(f.read_bytes()).hexdigest(), hashlib.md5(f.read_bytes()).hexdigest()


def last(log):
    return json.loads(log.read_text(encoding='utf-8').splitlines()[-1])


def base(log, f, *extra):
    return [str(log), '--file', str(f), '--session', 's', '--step', 'st'] + list(extra)


def test_unwritable_log_stops_first_exit_2_and_no_line(tmp_path, vid):
    f, _, _ = vid
    r = run(['/nonexistent_dir/x.jsonl', '--file', str(f), '--session', 's', '--step', 'st', '--result', 'ok', '--loaded-size', '1000'])
    assert r.returncode == 2 and 'not writable' in r.stderr


def test_error_verbatim_is_only_the_error_file_and_gate_note_separate(tmp_path, vid):
    f, h, _ = vid
    e = tmp_path / 'e.txt'; e.write_text('الملف غير قابل للقراءة\n', encoding='utf-8')
    log = tmp_path / 'l.jsonl'
    r = run(base(log, f, '--result', 'fail', '--loaded-size', '0', '--error-file', str(e), '--approved-hash', h))
    assert r.returncode == 0
    rec = last(log)
    assert rec['error_verbatim'] == 'الملف غير قابل للقراءة\n'
    assert 'legacy untyped 64-hex' in rec['gate_note'] and 'legacy' not in rec['error_verbatim']


def test_fail_without_error_file_is_refused(tmp_path, vid):
    f, _, _ = vid
    r = run(base(tmp_path / 'l.jsonl', f, '--result', 'fail', '--loaded-size', '0'))
    assert r.returncode != 0


def test_bare_64hex_is_normalised_not_rejected(tmp_path, vid):
    f, h, _ = vid
    log = tmp_path / 'l.jsonl'
    assert run(base(log, f, '--result', 'ok', '--loaded-size', '1000', '--approved-hash', h)).returncode == 0
    rec = last(log)
    assert rec['approved_hash_match'] is True and rec['result'] == 'ok'
    assert last(log)['gate_note'] and 'sha256' in rec['gate_note']


def test_typed_forms_match(tmp_path, vid):
    f, h, m = vid
    for ah in ('sha256:' + h, 'md5:' + m):
        log = tmp_path / ('l_%d.jsonl' % len(ah))
        assert run(base(log, f, '--result', 'ok', '--loaded-size', '1000', '--approved-hash', ah)).returncode == 0
        assert last(log)['approved_hash_match'] is True


def test_bare_32hex_is_mismatch_and_ok_becomes_fail(tmp_path, vid):
    f, _, m = vid
    log = tmp_path / 'l.jsonl'
    run(base(log, f, '--result', 'ok', '--loaded-size', '1000', '--approved-hash', m))
    rec = last(log)
    assert rec['result'] == 'fail' and rec['approved_hash_match'] is None and 'hash type mismatch' in rec['gate_note']


def test_size_mismatch_ok_is_refused_and_logged_as_fail(tmp_path, vid):
    f, _, _ = vid
    log = tmp_path / 'l.jsonl'
    r = run(base(log, f, '--result', 'ok', '--loaded-size', '999'))
    assert r.returncode == 3 and last(log)['result'] == 'fail' and last(log)['size_match'] is False


def test_started_row_needs_no_size_and_no_error_file(tmp_path, vid):
    f, _, _ = vid
    log = tmp_path / 'l.jsonl'
    r = run(base(log, f, '--result', 'started'))
    assert r.returncode == 0
    rec = last(log)
    assert rec['result'] == 'started'
    assert rec['loaded_size'] is None and rec['size_match'] is None and rec['error_verbatim'] is None


def test_started_row_is_not_judged_by_size(tmp_path, vid):
    f, _, _ = vid
    log = tmp_path / 'l.jsonl'
    r = run(base(log, f, '--result', 'started', '--approved-bytes', '999999'))
    assert r.returncode == 0
    assert last(log)['result'] == 'started', 'a started row is a fact, not a claim about the size'
