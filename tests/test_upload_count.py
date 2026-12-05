import json, re, shutil, subprocess, os
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC = open(os.path.join(ROOT, 'docs', 'YOUTUBE-UPLOAD.md'), encoding='utf-8').read()
_m = re.search(r"`(jq -s '.*?' upload-attempts\.jsonl)`", DOC)
CMD = _m.group(1) if _m else ''


def test_jq_is_installed_and_doc_has_the_command():
    assert shutil.which('jq'), 'jq مش موجود، الفحص مش ممكن'
    assert CMD, 'مفيش أمر jq في docs/YOUTUBE-UPLOAD.md'


def row(result, **kw):
    d = {'session': 'L-1', 'step': 'attempt-1', 'result': result}
    d.update(kw)
    return d


CASES = [
    ('started_ok', [row('started'), row('ok', size_match=True)], dict(started=1, open=0, ok=1, ok_size_match=1)),
    ('started_only', [row('started')], dict(started=1, open=1, ok=0, ok_size_match=0)),
    ('started_fail', [row('started'), row('fail')], dict(started=1, open=0, ok=0, ok_size_match=0)),
    ('started_fail_started', [row('started'), row('fail'), row('started')], dict(started=2, open=1, ok=0, ok_size_match=0)),
    ('started_fail_started_ok', [row('started'), row('fail'), row('started'), row('ok', size_match=True)], dict(started=2, open=0, ok=1, ok_size_match=1)),
]


@pytest.mark.parametrize('name,rows,want', CASES, ids=[c[0] for c in CASES])
def test_count_command_on_five_cases(tmp_path, name, rows, want):
    assert shutil.which('jq') and CMD, 'jq مش موجود أو الأمر مش في الدوكس، الفحص مش ممكن'
    f = tmp_path / 'upload-attempts.jsonl'
    f.write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
    r = subprocess.run(CMD.replace('upload-attempts.jsonl', str(f)), shell=True, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == want
