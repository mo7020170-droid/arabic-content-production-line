#!/usr/bin/env python3
"""Upload runner: one approved file, at most two attempts, the second in a new session.

Usage:
  upload_runner.py --manifest M.json --approvals A.json --log L.jsonl --approved-bytes N
                   [--file F.mp4] [--approved-hash sha256:...]
                   [--configs config-h,config-b] [--privacy private]
                   [--browser-cmd "tools cloud_browser"]
                   [--scheduler-cmd "tools cloud_browser_scheduler"]
                   [--studio-url https://studio.youtube.com/]
                   [--settle-seconds 30] [--poll-seconds 5]
                   [--report-out R.json] [--allow-writable-approvals]

What it does, in order: run slot_gate (must PASS) -> open a healthy session (a session whose page is not
asking to verify or sign in) -> open the upload dialog -> find the file input -> write a "started" line ->
upload-file -> compare the size the page measured (loaded_size) with the approved bytes -> wait for the
page to show a preview/processing state or a refusal -> write the attempt's outcome line -> on a retryable
failure open a new session on the other config and repeat ONCE.

Rules enforced here (Reem, 5 Dec 2026, and Main's three decisions of 12:38):
 1. ATTEMPTS is a fixed tuple of two. There is no loop that can grow.
 2. Only two failure classes are retried: the page refusing the file as unreadable, and loaded_size not
    matching the approved bytes. Permission, token, account and verification failures stop at once.
    Anything the script cannot classify also stops: the retry list is an allow-list.
 3. loaded_size is the number the browser tool measured in the page after the upload. It is never taken
    from the local file. A missing loaded_size is a failure, not a pass.
 4. upload_log.py is called after every attempt, the failed first one included, and a "started" line is
    written before the file is handed to the page, so a run that dies mid-upload still leaves a row.
 5. The second attempt gets a new lease on the other config; the first lease is released before that.
 6. On the second failure the script stops, logs, exits non-zero, and never marks anything as uploaded.
 7. Privacy is private. Anything else is refused before the browser is touched.
 8. A session that is not healthy before any upload (verify/sign-in page) is replaced automatically and is
    logged as its own event. It does not consume an upload attempt: no upload failed, the session was bad.

It never clicks Next, never sets visibility, never publishes, and never writes to the sheet or the ledger.
"""
import argparse, json, os, shlex, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ATTEMPTS = (1, 2)          # rule 1: fixed, two, and nothing that can grow it
LOG_TOOL = os.path.join(HERE, "upload_log.py")
GATE_TOOL = os.path.join(HERE, "slot_gate.py")

# rule 2: the only two failures worth a second session
RETRY_UNREADABLE = "unreadable"
RETRY_SIZE = "size_mismatch"
STOP_AUTH = "auth"
STOP_UNKNOWN = "unknown"

UNREADABLE_MARKERS = (
    "unreadable", "can't read", "cannot read", "couldn't read", "could not read",
    "couldn't find the file", "could not find the file", "unable to read",
    "غير قابل للقراءة", "تعذّر العثور على الملف", "تعذر العثور على الملف", "لا يمكن قراءة الملف",
)
AUTH_MARKERS = (
    "verify it's you", "verify it’s you", "sign in to continue", "confirm you're not a robot",
    "تأكيد أنك لست روبوت", "تسجيل الدخول للمتابعة", "تحقق من أنك",
)
PROGRESS_MARKERS = (
    "processing", "checks complete", "checks in progress", "video details", "copyright",
    "معالجة", "جارٍ الفحص", "تفاصيل الفيديو",
)

EXIT_OK, EXIT_PREFLIGHT, EXIT_USAGE, EXIT_STOP, EXIT_TWO_FAILED = 0, 1, 2, 3, 4


class Fail(Exception):
    """One failure, with the class that decides retry-or-stop."""

    def __init__(self, cls, text):
        super().__init__(text)
        self.cls = cls
        self.text = text or ""


class BrowserError(Exception):
    def __init__(self, rc, text):
        super().__init__("browser command failed (rc=%s): %s" % (rc, (text or "").strip()[:400]))
        self.rc = rc
        self.text = text or ""


def classify(text):
    """rule 2. Unreadable -> retry, auth -> stop, everything else -> stop."""
    t = (text or "").lower()
    if any(m.lower() in t for m in UNREADABLE_MARKERS):
        return RETRY_UNREADABLE
    if any(m.lower() in t for m in AUTH_MARKERS):
        return STOP_AUTH
    return STOP_UNKNOWN


def browser_marked(text, markers):
    t = (text or "").lower()
    return any(m.lower() in t for m in markers)


class Runner:
    def __init__(self, a):
        self.a = a
        self.calls = []
        self.attempts = []
        self.sessions = []
        self.file = None
        self.approved_bytes = None

    # ---------- shelling out ----------
    def _run(self, cmd, **kw):
        return subprocess.run(cmd, capture_output=True, text=True, **kw)

    def browser(self, *args, json_out=True):
        cmd = shlex.split(self.a.browser_cmd) + list(args) + (["--json"] if json_out else [])
        self.calls.append(cmd)
        r = self._run(cmd)
        if r.returncode != 0:
            raise BrowserError(r.returncode, r.stderr or r.stdout)
        if not json_out:
            return r.stdout
        try:
            return json.loads(r.stdout)
        except Exception:
            raise BrowserError(r.returncode, "unparseable json: %s" % r.stdout[:300])

    def scheduler(self, *args):
        cmd = shlex.split(self.a.scheduler_cmd) + list(args) + ["--json"]
        self.calls.append(cmd)
        r = self._run(cmd)
        if r.returncode != 0:
            raise BrowserError(r.returncode, r.stderr or r.stdout)
        try:
            return json.loads(r.stdout)
        except Exception:
            raise BrowserError(r.returncode, "unparseable json: %s" % r.stdout[:300])

    # ---------- log ----------
    def log(self, lease, step, result, loaded_size=None, error_text=None, tool_output=None):
        """rule 4: one line per event. The size rule itself lives in upload_log, not here."""
        tmp = self.a._tmp
        args = [sys.executable, LOG_TOOL, self.a.log, "--file", self.file, "--session", lease or "none",
                "--step", step, "--result", result, "--approved-bytes", str(self.approved_bytes)]
        if loaded_size is not None:
            args += ["--loaded-size", str(loaded_size)]
        if self.a.approved_hash:
            args += ["--approved-hash", self.a.approved_hash]
        if error_text is not None:
            p = os.path.join(tmp, "err-%s-%s.txt" % (step, result))
            open(p, "w", encoding="utf-8").write(error_text)
            args += ["--error-file", p]
        if tool_output is not None:
            p = os.path.join(tmp, "out-%s-%s.txt" % (step, result))
            open(p, "w", encoding="utf-8").write(tool_output)
            args += ["--tool-output-file", p]
        r = self._run(args)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    # ---------- sessions ----------
    def open_session(self, candidates):
        """rule 8: at most one session per candidate config. An unhealthy one is logged as its own event,
        released, and replaced. It never counts as an upload attempt, because no upload happened."""
        for cfg in candidates:
            lease, tab = None, None
            got = self.scheduler("acquire", "--task-description",
                                 "upload %s (private)" % os.path.basename(self.file), "--config", cfg)
            lease = got.get("lease_id")
            tab = got.get("tab_id")
            if not lease:
                raise Fail(STOP_UNKNOWN, "acquire returned no lease_id: %s" % json.dumps(got)[:300])
            self.browser("navigate", "--lease-id", lease, "--url", self.a.studio_url,
                         *(["--tab-id", str(tab)] if tab is not None else []))
            page = self.browser("read-page", "--lease-id", lease, "--format", "text", json_out=False)
            healthy = not browser_marked(page, AUTH_MARKERS)
            self.sessions.append({"config": cfg, "lease": lease, "healthy": healthy,
                                  "page": (page or "")[:400]})
            if healthy:
                return lease, tab, cfg
            self.log(lease, "session", "fail", error_text=page[:4000])
            self.scheduler("release", "--lease-id", lease)
        raise Fail(STOP_AUTH, "no healthy session: every config asked to verify or sign in (%d tried)"
                   % len(candidates))

    def other_configs(self, used):
        rest = [c for c in self.configs if c != used]
        return rest or self.configs

    # ---------- page helpers ----------
    def _find_ref(self, lease, query):
        found = self.browser("find", "--lease-id", lease, "--query", query)
        return next((e.get("ref") for e in (found or []) if e.get("ref")), None)

    def _polls(self):
        return max(1, int(round(self.a.settle_seconds / max(self.a.poll_seconds, 1))))

    def _wait_for_ref(self, lease, query, polls=None):
        """Bounded look for an element. A for over a fixed count, never a while."""
        polls = polls or self._polls()
        for i in range(polls):
            ref = self._find_ref(lease, query)
            if ref:
                return ref
            if i + 1 < polls:
                time.sleep(self.a.poll_seconds)
        return None

    def ensure_upload_input(self, lease):
        """Studio hides the file input behind Create -> Upload videos. Two fixed clicks, then look again."""
        ref = self._wait_for_ref(lease, "file input for upload")
        if ref:
            return ref
        for query in ("Create button", "Upload videos menu item"):
            r = self._wait_for_ref(lease, query)
            if not r:
                raise Fail(STOP_UNKNOWN, "upload dialog step not found: %r" % query)
            self.browser("click", "--lease-id", lease, "--ref", r)
        ref = self._wait_for_ref(lease, "file input for upload")
        if not ref:
            raise Fail(STOP_UNKNOWN, "Create and Upload videos were clicked but no file input appeared")
        return ref

    def wait_for_page(self, lease, tab):
        """Bounded look for a refusal or a progress/preview state. A for over a fixed count, never a while."""
        polls = self._polls()
        page = ""
        for i in range(polls):
            page = self.browser("read-page", "--lease-id", lease, "--format", "text", json_out=False)
            if browser_marked(page, UNREADABLE_MARKERS) or browser_marked(page, PROGRESS_MARKERS):
                return page
            if i + 1 < polls:
                time.sleep(self.a.poll_seconds)
        return page

    # ---------- one attempt ----------
    def one_attempt(self, n, lease, tab, cfg):
        rec = {"attempt": n, "config": cfg, "lease": lease, "class": None, "detail": "", "logged": None}
        step = "attempt-%d" % n
        try:
            ref = self.ensure_upload_input(lease)

            # rule 4: a row before the file is handed to the page, so a run that dies here is not silent
            rc, msg = self.log(lease, step, "started")
            if rc != 0:
                # a run that cannot write its own starting row must not hand the file to the page
                raise Fail(STOP_UNKNOWN, "could not write the started row (rc=%s): %s"
                           % (rc, (msg or "").strip()[:300]))

            out = self.browser("upload-file", "--lease-id", lease, "--ref", ref, "--file-path", self.file)
            tool_out = json.dumps(out, ensure_ascii=False)
            loaded = out.get("loaded_size")            # rule 3: measured in the page, never from the local file
            if not out.get("uploaded"):
                raise Fail(classify(out.get("note") or tool_out), tool_out)
            if loaded is None:
                raise Fail(STOP_UNKNOWN, "upload-file returned no loaded_size, so the upload cannot be verified: " + tool_out)

            if loaded != self.approved_bytes:
                # upload_log refuses an "ok" whose size_match is false and logs it as a fail (exit 3)
                rc, msg = self.log(lease, step, "ok", loaded_size=loaded, tool_output=tool_out)
                rec["logged"] = rc
                raise Fail(RETRY_SIZE, "loaded_size %d != approved %d\n%s" % (loaded, self.approved_bytes, msg))

            page = self.wait_for_page(lease, tab)
            if browser_marked(page, UNREADABLE_MARKERS):
                rc, msg = self.log(lease, step, "fail", loaded_size=loaded, error_text=page[:4000], tool_output=tool_out)
                rec["logged"] = rc
                raise Fail(RETRY_UNREADABLE, page[:4000])

            rc, msg = self.log(lease, step, "ok", loaded_size=loaded, tool_output=tool_out)
            rec["logged"] = rc
            if rc != 0:
                raise Fail(RETRY_SIZE, "upload_log refused the ok line (rc=%s): %s" % (rc, msg.strip()[:400]))
            rec["detail"] = "loaded_size %d == approved %d; page shows: %s" % (
                loaded, self.approved_bytes, (page or "")[:200].replace("\n", " "))
            return True, rec
        except Fail as f:
            rec["class"] = f.cls
            rec["detail"] = f.text[:1500]
            if rec["logged"] is None:
                self.log(lease, step, "fail", error_text=f.text or "(no text)")
                rec["logged"] = 0
            return False, rec
        except BrowserError as e:
            rec["class"] = classify(e.text)
            rec["detail"] = str(e)[:1500]
            if rec["logged"] is None:
                self.log(lease, step, "fail", error_text=e.text or str(e))
                rec["logged"] = 0
            return False, rec
        finally:
            try:
                self.scheduler("release", "--lease-id", lease)   # rule 5: every lease is closed
            except BrowserError as e:
                rec["release_error"] = str(e)[:300]

    # ---------- whole run ----------
    def run(self):
        a = self.a
        if a.privacy != "private":
            print("REFUSED: privacy must be private (got %r). Public needs Hamido's approval, never a test." % a.privacy)
            return EXIT_PREFLIGHT
        if not os.path.isfile(a.manifest) or not os.path.isfile(a.approvals):
            print("REFUSED: manifest or approvals file not found")
            return EXIT_PREFLIGHT
        try:
            man = json.load(open(a.manifest, encoding="utf-8"))
        except Exception as e:
            print("REFUSED: manifest unreadable: %s" % e)
            return EXIT_PREFLIGHT
        self.file = a.file or os.path.join(os.path.dirname(os.path.abspath(a.manifest)), man.get("video", ""))
        if not os.path.isfile(self.file):
            print("REFUSED: video file not found: %s" % self.file)
            return EXIT_PREFLIGHT
        local = os.path.getsize(self.file)
        self.approved_bytes = a.approved_bytes
        if local != self.approved_bytes:
            print("REFUSED: local file is %d bytes, approved is %d. A different file is a different approval."
                  % (local, self.approved_bytes))
            return EXIT_PREFLIGHT

        # a run that cannot write its own log must not open a browser session at all
        try:
            with open(a.log, "ab") as lf:
                lf.write(b""); lf.flush(); os.fsync(lf.fileno())
        except Exception as e:
            print("REFUSED: log not writable: %s" % str(e)[:150])
            return EXIT_PREFLIGHT

        gate = self._run([sys.executable, GATE_TOOL, a.manifest, a.approvals]
                         + (["--allow-writable-approvals"] if a.allow_writable_approvals else []))
        gate_txt = (gate.stdout or "") + (gate.stderr or "")
        if gate.returncode != 0:
            self.log("none", "preflight", "fail", error_text=gate_txt or "slot_gate failed with no output")
            print("REFUSED: slot_gate did not pass.\n" + gate_txt)
            return EXIT_PREFLIGHT
        print(gate_txt.strip())

        self.configs = [c.strip() for c in a.configs.split(",") if c.strip()]
        if len(self.configs) < len(ATTEMPTS):
            print("REFUSED: give two configs (%d given). The second attempt must be a different session."
                  % len(self.configs))
            return EXIT_PREFLIGHT

        try:
            lease, tab, cfg = self.open_session(self.configs)
        except Fail as f:
            self.report()
            print("STOPPED: %s. Nothing was uploaded." % f.text)
            return EXIT_STOP

        for n in ATTEMPTS:
            if n > 1:
                try:
                    lease, tab, cfg = self.open_session(self.other_configs(cfg))
                except Fail as f:
                    self.report()
                    print("STOPPED: no healthy session for attempt 2 (%s). Nothing more was uploaded." % f.text)
                    return EXIT_STOP
            ok, rec = self.one_attempt(n, lease, tab, cfg)
            self.attempts.append(rec)
            if ok:
                self.report()
                print("OK: uploaded and verified on attempt %d (loaded_size == approved bytes)." % n)
                return EXIT_OK
            print("attempt %d failed: %s" % (n, rec["class"]))
            if rec["class"] not in (RETRY_UNREADABLE, RETRY_SIZE):
                # rule 2: not a fixable class, so a second session would fail the same way
                self.report()
                print("STOPPED: %s is not retryable. No second attempt." % rec["class"])
                return EXIT_STOP

        # rule 6: stop, log, non-zero exit, nothing marked as uploaded
        self.report()
        print("STOPPED: both attempts failed. Nothing was marked as uploaded. Report this before the slot.")
        return EXIT_TWO_FAILED

    def report(self):
        if not self.a.report_out:
            return
        json.dump({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "file": self.file,
                   "approved_bytes": self.approved_bytes, "privacy": self.a.privacy,
                   "sessions": self.sessions, "attempts": self.attempts, "browser_calls": len(self.calls)},
                  open(self.a.report_out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", required=True)
    p.add_argument("--approvals", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--approved-bytes", type=int, required=True)
    p.add_argument("--approved-hash")
    p.add_argument("--file")
    p.add_argument("--privacy", default="private")
    p.add_argument("--configs", default="config-h,config-b")
    p.add_argument("--browser-cmd", default="tools cloud_browser")
    p.add_argument("--scheduler-cmd", default="tools cloud_browser_scheduler")
    p.add_argument("--studio-url", default="https://studio.youtube.com/")
    p.add_argument("--settle-seconds", type=float, default=30)
    p.add_argument("--poll-seconds", type=float, default=5)
    p.add_argument("--report-out")
    p.add_argument("--allow-writable-approvals", action="store_true")
    a = p.parse_args(argv)
    if a.approved_bytes is None or a.approved_bytes <= 0:
        print("REFUSED: --approved-bytes must be the approved size in bytes")
        return EXIT_USAGE
    with tempfile.TemporaryDirectory() as td:
        a._tmp = td
        return Runner(a).run()


if __name__ == "__main__":
    sys.exit(main())
