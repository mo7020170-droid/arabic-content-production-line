import os

import pytest

import approve


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    path = str(tmp_path / 'approvals.jsonl')
    monkeypatch.setattr(approve, 'LEDGER', path)
    return path


def make_file(tmp_path, name='card.png', content=b'first'):
    p = tmp_path / name
    p.write_bytes(content)
    return str(p)


def test_record_then_verify_passes(tmp_path, ledger):
    f = make_file(tmp_path)
    approve.record([f], 'ريم', 'مراجعة المحتوى', 'شكل سليم')
    ok, problems = approve.verify([f])
    assert ok and problems == []


def test_changed_file_fails_with_the_difference(tmp_path, ledger):
    f = make_file(tmp_path)
    approve.record([f], 'ريم', 'مراجعة المحتوى')
    with open(f, 'wb') as fh:
        fh.write(b'second')
    ok, problems = approve.verify([f])
    assert not ok
    assert 'اتغير بعد اعتماد' in problems[0]
    assert 'ريم' in problems[0]


def test_unapproved_file_fails(tmp_path, ledger):
    f = make_file(tmp_path)
    ok, problems = approve.verify([f])
    assert not ok and 'مفيش اعتماد مسجّل' in problems[0]


def test_name_and_role_are_both_required(tmp_path, ledger):
    f = make_file(tmp_path)
    with pytest.raises(ValueError):
        approve.record([f], '', 'مراجعة المحتوى')
    with pytest.raises(ValueError):
        approve.record([f], 'ريم', '')


def test_missing_file_is_rejected(tmp_path, ledger):
    with pytest.raises(FileNotFoundError):
        approve.record([str(tmp_path / 'nope.png')], 'ريم', 'مراجعة المحتوى')


def test_latest_returns_last_approval(tmp_path, ledger):
    f = make_file(tmp_path)
    approve.record([f], 'ريم', 'مراجعة المحتوى', 'أول')
    with open(f, 'wb') as fh:
        fh.write(b'second')
    approve.record([f], 'مريم', 'اعتماد نهائي', 'تاني')
    entry = approve.latest(f)
    assert entry['by'] == 'مريم' and entry['role'] == 'اعتماد نهائي'
    assert approve.verify([f])[0] is True


def test_ledger_is_append_only_json_lines(tmp_path, ledger):
    f = make_file(tmp_path)
    approve.record([f], 'ريم', 'مراجعة المحتوى')
    approve.record([f], 'ريم', 'مراجعة المحتوى')
    with open(ledger, encoding='utf-8') as fh:
        lines = [l for l in fh if l.strip()]
    assert len(lines) == 2
    assert os.path.getsize(ledger) > 0
