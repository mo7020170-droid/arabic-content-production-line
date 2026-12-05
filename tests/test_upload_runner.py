import json, os, sys
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import upload_runner  # noqa: E402

STUB = os.path.join(ROOT, 'tests', 'fake_browser.py')
SIZE = 1000


@pytest.fixture
def env(tmp_path, monkeypatch):
    """A tiny approved file, a fake gate, and the stub browser in place of the real CLI."""
    vid = tmp_path / 'f.mp4'
    vid.write_bytes(b'A' * SIZE)
    man = tmp_path / 'manifest.json'
    man.write_text(json.dumps({'video': 'f.mp4'}), encoding='utf-8')
    appr = tmp_path / 'approvals.json'
    appr.write_text(json.dumps({}), encoding='utf-8')
    gate = tmp_path / 'gate.py'
    gate.write_text('import sys\nsys.exit(0)\n', encoding='utf-8')

    def set_gate(rc):
        gate.write_text('import sys\nprint("GATE: %s")\nsys.exit(%d)\n' % ('PASS' if rc == 0 else 'FAIL', rc), encoding='utf-8')

    set_gate(0)
    monkeypatch.setattr(upload_runner, 'GATE_TOOL', str(gate))
    monkeypatch.setenv('STUB_CALLS', str(tmp_path / 'calls.jsonl'))
    scenario = {'acquire': [{'lease_id': 'L-1', 'tab_id': 7}, {'lease_id': 'L-2', 'tab_id': 8},
                            {'lease_id': 'L-3', 'tab_id': 9}],
                'release': [{'released': True}], 'navigate': [{'navigated': 'u', 'tab_id': 7}],
                'read-page': ['YouTube Studio'], 'find': [[{'ref': 'n5', 'role': 'input'}]],
                'upload-file': [{'uploaded': True, 'file_name': 'f.mp4', 'bytes': SIZE, 'loaded_size': SIZE}]}

    def run(scen=None, args=None, approved=SIZE):
        s = dict(scenario)
        s.update(scen or {})
        p = tmp_path / 'scenario.json'
        p.write_text(json.dumps(s), encoding='utf-8')
        monkeypatch.setenv('STUB_SCENARIO', str(p))
        argv = ['--manifest', str(man), '--approvals', str(appr), '--log', str(tmp_path / 'attempts.jsonl'),
                '--approved-bytes', str(approved), '--browser-cmd', '%s %s' % (sys.executable, STUB),
                '--scheduler-cmd', '%s %s' % (sys.executable, STUB),
                '--settle-seconds', '0', '--poll-seconds', '1']
        return upload_runner.main(argv + (args or []))

    def calls(action=None):
        p = tmp_path / 'calls.jsonl'
        rows = [json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()] if p.exists() else []
        return [r for r in rows if action is None or r['action'] == action]

    def log():
        p = tmp_path / 'attempts.jsonl'
        return [json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()] if p.exists() else []

    def results():
        return [r['result'] for r in log()]

    run.set_gate = set_gate
    run.calls = calls
    run.log = log
    run.results = results
    return run


def unreadable_scen():
    return {'read-page': ['YouTube Studio', 'الملف غير قابل للقراءة. حاول تاني.',
                          'YouTube Studio', 'الملف غير قابل للقراءة. حاول تاني.']}


def test_two_failures_stop_exit_4_with_one_log_line_each_and_no_third_attempt(env):
    assert env(unreadable_scen()) == upload_runner.EXIT_TWO_FAILED
    log = env.log()
    assert env.results() == ['started', 'fail', 'started', 'fail'], 'a started row before each upload'
    assert all('غير قابل للقراءة' in (r['error_verbatim'] or '') for r in log if r['result'] == 'fail')
    assert len(env.calls('acquire')) == 2, 'exactly two sessions, no third'
    assert len(env.calls('upload-file')) == 2, 'exactly two uploads, no third'


def test_started_row_comes_before_the_upload_and_carries_the_same_session(env):
    assert env(unreadable_scen()) == upload_runner.EXIT_TWO_FAILED
    log = env.log()
    first, second = log[0], log[1]
    assert first['result'] == 'started' and second['result'] == 'fail'
    assert first['session'] == second['session'] == 'L-1'
    assert first['size_match'] is None and first['loaded_size'] is None
    assert log[2]['result'] == 'started' and log[2]['session'] == 'L-2'


def test_second_attempt_is_a_new_lease_and_the_same_untouched_file(env):
    assert env(unreadable_scen()) == upload_runner.EXIT_TWO_FAILED
    used = [c['argv'][c['argv'].index('--lease-id') + 1] for c in env.calls('upload-file')]
    assert used == ['L-1', 'L-2'], 'the second attempt ran in a new lease'
    cfgs = [c['argv'][c['argv'].index('--config') + 1] for c in env.calls('acquire')]
    assert cfgs == ['config-h', 'config-b'], 'the second session is a different config, not the same one'
    released = [c['argv'][c['argv'].index('--lease-id') + 1] for c in env.calls('release')]
    assert released == ['L-1', 'L-2'], 'both leases closed'
    files = [c['argv'][c['argv'].index('--file-path') + 1] for c in env.calls('upload-file')]
    assert files[0] == files[1], 'same file, no re-encode, no rename'
    fails = [r for r in env.log() if r['result'] == 'fail']
    assert fails[0]['hash'] == fails[1]['hash'], 'same bytes both attempts'


def test_size_mismatch_is_retried_then_stops(env):
    # the page measured 999 while the local file is 1000: loaded_size is the number that counts
    scen = {'upload-file': [{'uploaded': True, 'bytes': SIZE, 'loaded_size': SIZE - 1}],
            'read-page': ['YouTube Studio', 'Video details']}
    assert env(scen) == upload_runner.EXIT_TWO_FAILED
    fails = [r for r in env.log() if r['result'] == 'fail']
    assert len(fails) == 2 and all(r['size_match'] is False for r in fails)
    assert all(r['loaded_size'] == SIZE - 1 for r in fails)
    assert all(r['bytes'] == SIZE for r in fails), 'the local size is recorded, never used as loaded_size'


def test_missing_loaded_size_is_a_failure_not_a_pass(env):
    scen = {'upload-file': [{'uploaded': True, 'bytes': SIZE}]}
    assert env(scen) == upload_runner.EXIT_STOP
    assert len(env.calls('upload-file')) == 1
    assert env.results() == ['started', 'fail']


def test_unhealthy_session_is_replaced_and_does_not_consume_an_attempt(env):
    scen = {'read-page': ["Verify it's you. Sign in to continue.", 'YouTube Studio',
                          'الملف غير قابل للقراءة.', 'YouTube Studio', 'الملف غير قابل للقراءة.']}
    assert env(scen) == upload_runner.EXIT_TWO_FAILED
    cfgs = [c['argv'][c['argv'].index('--config') + 1] for c in env.calls('acquire')]
    assert cfgs == ['config-h', 'config-b', 'config-h'], 'the unhealthy config-h session was replaced by config-b'
    assert len(env.calls('upload-file')) == 2, 'two upload attempts, the bad session did not count as one'
    log = env.log()
    assert log[0]['result'] == 'fail' and log[0]['step'] == 'session', 'the bad session is its own event'
    assert 'Verify' in log[0]['error_verbatim']
    assert env.results() == ['fail', 'started', 'fail', 'started', 'fail']


def test_no_healthy_session_at_all_stops_without_uploading(env):
    scen = {'read-page': ["Verify it's you. Sign in to continue."]}
    assert env(scen) == upload_runner.EXIT_STOP
    assert len(env.calls('acquire')) == 2, 'one try per config, then stop'
    assert len(env.calls('upload-file')) == 0
    assert env.results() == ['fail', 'fail']
    assert all(r['step'] == 'session' for r in env.log())


def test_unknown_failure_stops_at_once(env):
    scen = {'find': [[]]}  # no file input on the page
    assert env(scen) == upload_runner.EXIT_STOP
    assert len(env.calls('acquire')) == 1
    assert len(env.calls('upload-file')) == 0


def test_success_first_attempt_exit_0_one_ok_line(env):
    scen = {'read-page': ['YouTube Studio', 'Video details. Checks in progress.']}
    assert env(scen) == upload_runner.EXIT_OK
    assert env.results() == ['started', 'ok']
    ok = env.log()[-1]
    assert ok['result'] == 'ok' and ok['size_match'] is True
    assert len(env.calls('acquire')) == 1 and len(env.calls('upload-file')) == 1
    assert len(env.calls('release')) == 1


def test_public_privacy_refused_before_any_browser_call(env):
    assert env(args=['--privacy', 'public']) == upload_runner.EXIT_PREFLIGHT
    assert env.calls() == []
    assert env.log() == []


def test_local_file_that_differs_from_the_approved_size_is_refused(env):
    assert env(approved=SIZE + 1) == upload_runner.EXIT_PREFLIGHT
    assert env.calls() == []
    assert env.log() == []


def test_gate_fail_stops_before_the_browser_and_is_logged(env):
    env.set_gate(1)
    assert env() == upload_runner.EXIT_PREFLIGHT
    assert env.calls() == []
    log = env.log()
    assert len(log) == 1 and log[0]['step'] == 'preflight' and log[0]['result'] == 'fail'


def test_browser_command_failure_is_logged_and_does_not_crash(env):
    scen = {'upload-file': [{'__fail__': 'some tool error'}]}
    assert env(scen) == upload_runner.EXIT_STOP
    assert env.results() == ['started', 'fail']


def test_opens_the_upload_dialog_when_the_input_is_not_on_the_page(env):
    scen = {'find': [[], [{'ref': 'n1', 'role': 'button'}], [{'ref': 'n2', 'role': 'menuitem'}],
                     [{'ref': 'n5', 'role': 'input'}]],
            'read-page': ['YouTube Studio', 'Video details. Checks in progress.'],
            'click': [{'clicked': True}, {'clicked': True}]}
    assert env(scen) == upload_runner.EXIT_OK
    assert len(env.calls('click')) == 2, 'Create then Upload videos'
    refs = [c['argv'][c['argv'].index('--ref') + 1] for c in env.calls('upload-file')]
    assert refs == ['n5'], 'uploaded into the input that appeared after the two clicks'


def test_dialog_that_never_opens_stops_without_uploading(env):
    assert env({'find': [[]]}) == upload_runner.EXIT_STOP
    assert len(env.calls('upload-file')) == 0
    assert len(env.calls('acquire')) == 1
    assert env.results() == ['fail']


def test_no_started_row_is_left_open(env):
    """started is an open row: every one of them is closed by ok or fail before the runner exits."""
    assert env({'read-page': ['YouTube Studio', 'Video details']}) == upload_runner.EXIT_OK
    assert env(unreadable_scen()) == upload_runner.EXIT_TWO_FAILED
    rows = env.log()
    started = [(r['session'], r['step']) for r in rows if r['result'] == 'started']
    closed = [(r['session'], r['step']) for r in rows if r['result'] in ('ok', 'fail')]
    assert len(started) == 3, 'one on the successful run, two on the failing one'
    for key in started:
        assert key in closed, 'a started row left open: %s' % (key,)


def test_unwritable_log_stops_before_any_browser_call(env):
    assert env(args=['--log', '/nonexistent_dir/x.jsonl']) == upload_runner.EXIT_PREFLIGHT
    assert env.calls() == [], 'a run that cannot write its log must not open a session'


def test_refused_started_row_stops_before_the_upload(env, monkeypatch):
    real = upload_runner.Runner.log

    def fake(self, lease, step, result, **kw):
        if result == 'started':
            return 2, 'REFUSED: log not writable'
        return real(self, lease, step, result, **kw)

    monkeypatch.setattr(upload_runner.Runner, 'log', fake)
    assert env() == upload_runner.EXIT_STOP
    assert len(env.calls('upload-file')) == 0, 'no file handed to the page without a starting row'
    assert env.results() == ['fail']
