#!/usr/bin/env python3
"""Pre-upload slot gate.
Usage: python3 slot_gate.py manifest.json approvals.json [--allow-writable-approvals]
approvals.json is written by the reviewer only. Criteria live there, not in the manifest:
 {"_banned_disclosure": ["old phrase", ...],            (must be a non-empty list)
  "<video sha256>": {
     "approved_by": "...", "approved_at": "...",
     "desc_sha256": "...", "cover_sha256": "..." or null (cover-less short; then no cover in the manifest),
     "disclosure_line": "exact first line of the description",
     "duration": 18.7, "width": 1080, "height": 1920, "fps": 30,
     "vcodec": "h264", "pix_fmt": "yuv420p", "acodec": "aac",
     "lufs_min": -15.5, "lufs_max": -13.0, "tp_max": -2.0,
     "cover_width": 1280, "cover_height": 720}}
manifest.json: {"video": "...", "description": "...", "cover": "..."} (paths relative to it).
A manifest key that also exists in the approval entry must be equal, else FAIL.
Exit 0 = PASS, 1 = FAIL."""
import hashlib, json, os, re, subprocess, sys

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def main(mp, ap, allow_w=False):
    res = []
    def ck(n, ok, d=""): res.append((n, bool(ok), d))
    try:
        m = json.load(open(mp, encoding="utf-8")); base = os.path.dirname(os.path.abspath(mp))
    except Exception as e:
        ck("manifest readable", False, str(e)[:120]); return report(res)
    try:
        ap_data = json.load(open(ap, encoding="utf-8"))
    except Exception as e:
        ck("approvals file readable", False, str(e)[:120]); return report(res)
    ck("not running as root", os.geteuid() != 0, "run as an unprivileged user")
    ck("approvals file read-only (or --allow-writable-approvals)", allow_w or not os.access(ap, os.W_OK))
    bl = ap_data.get("_banned_disclosure")
    ck("banned-disclosure list present and non-empty", isinstance(bl, list) and len(bl) > 0 and all(isinstance(x, str) and x.strip() for x in bl))
    try:
        vp = os.path.join(base, m["video"])
        ck("video exists, non-empty", os.path.isfile(vp) and os.path.getsize(vp) > 0)
        ck("ASCII simple name", re.fullmatch(r"[A-Za-z0-9_.-]+", m["video"]) is not None, m["video"])
        if not os.path.isfile(vp):
            return report(res)
        h = sha(vp); ap_e = ap_data.get(h)
        ck("video sha256 is in reviewer approvals", ap_e is not None, h)
        if ap_e:
            req = ["approved_by","approved_at","desc_sha256","cover_sha256","disclosure_line","duration","width","height","fps","vcodec","pix_fmt","acodec","lufs_min","lufs_max","tp_max","cover_width","cover_height"]
            if ap_e.get("cover_sha256", 0) is None:
                req = [k for k in req if k not in ("cover_width", "cover_height")]
            miss = [k for k in req if k not in ap_e]
            ck("approval entry has all required fields", not miss, ", ".join(miss))
            conf = [k for k in ap_e if k in m and m[k] != ap_e[k]]
            ck("manifest does not conflict with approval", not conf, ", ".join(conf))
            if miss:
                return report(res)
            ck("approval has approver and time", bool(ap_e.get("approved_by") and ap_e.get("approved_at")),
               f'{ap_e.get("approved_by")} {ap_e.get("approved_at")}')
        if ap_e is None:
            return report(res)
        d = sh("ffmpeg", "-v", "error", "-xerror", "-i", vp, "-f", "null", "-")
        pat = re.search(r"Invalid data|corrupt|moov atom not found|[Ee]rror while decoding", d.stderr)
        ck("full decode clean (no decode errors)", d.returncode == 0 and not pat,
           ("DECODE ERRORS IN THE FILE ITSELF: " + d.stderr.strip()[:200]) if d.returncode or pat else "")
        r = sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", vp)
        ck("ffprobe opens file", r.returncode == 0, r.stderr.strip()[:120])
        if r.returncode == 0:
            j = json.loads(r.stdout)
            v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
            a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
            try:
                n, dn = v.get("r_frame_rate", "0/1").split("/"); fps = float(n) / float(dn) if float(dn) else 0.0
            except Exception:
                fps = 0.0
            dur = float(j["format"].get("duration", 0))
            ck("duration", abs(dur - ap_e["duration"]) < 0.05, f"{dur:.3f}")
            ck("size", (v.get("width"), v.get("height")) == (ap_e["width"], ap_e["height"]), f'{v.get("width")}x{v.get("height")}')
            ck("fps", fps > 0 and abs(fps - ap_e["fps"]) < 0.01, f"{fps:.2f}")
            ck("video codec/pix_fmt", (v.get("codec_name"), v.get("pix_fmt")) == (ap_e["vcodec"], ap_e["pix_fmt"]), f'{v.get("codec_name")}/{v.get("pix_fmt")}')
            ck("audio codec", a.get("codec_name") == ap_e["acodec"], a.get("codec_name", "none"))
        e = sh("ffmpeg", "-nostats", "-i", vp, "-af", "ebur128=peak=true", "-f", "null", "-")
        I = re.findall(r"I:\s+(-?[\d.]+) LUFS", e.stderr); P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e.stderr)
        if I and P:
            ck("integrated loudness", ap_e["lufs_min"] <= float(I[-1]) <= ap_e["lufs_max"], f"{I[-1]} LUFS")
            ck("true peak", float(P[-1]) <= ap_e["tp_max"], f"{P[-1]} dBTP")
        else:
            ck("loudness measured", False, "ebur128 gave no summary")
        dp = os.path.join(base, m["description"])
        ck("description exists", os.path.isfile(dp))
        if os.path.isfile(dp):
            ck("description sha256 equals approved", ap_e is not None and sha(dp) == ap_e.get("desc_sha256"), sha(dp))
            t = open(dp, encoding="utf-8").read(); lines = t.splitlines()
            ck("disclosure is first line", bool(lines) and lines[0].strip() == ap_e["disclosure_line"])
            bad = [b for b in (bl if isinstance(bl, list) else []) if b in t]
            ck("no old disclosure wording anywhere", not bad, ("found: " + ", ".join(bad)) if bad else "")
        if ap_e["cover_sha256"] is None:
            ck("no cover (approved as cover-less)", "cover" not in m or not m["cover"], "manifest lists a cover but approval has none")
        else:
            cp = os.path.join(base, m.get("cover", ""))
            ck("cover exists", os.path.isfile(cp))
            if os.path.isfile(cp):
                ck("cover sha256 equals approved", sha(cp) == ap_e["cover_sha256"], sha(cp))
                try:
                    from PIL import Image
                    sz = Image.open(cp).size
                    ck("cover dimensions", sz == (ap_e["cover_width"], ap_e["cover_height"]), f"{sz[0]}x{sz[1]}")
                except Exception as ex:
                    ck("cover dimensions", False, str(ex)[:100])
    except KeyError as ex:
        ck("manifest has required field", False, str(ex))
    return report(res)

def report(res):
    for n, ok, d in res:
        print(("PASS " if ok else "FAIL ") + n + (f"  [{d}]" if d else ""))
    ok = all(x[1] for x in res); print("GATE:", "PASS" if ok else "FAIL"); return 0 if ok else 1

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print("usage: slot_gate.py manifest.json approvals.json [--allow-writable-approvals]"); sys.exit(2)
    sys.exit(main(args[0], args[1], "--allow-writable-approvals" in sys.argv))
