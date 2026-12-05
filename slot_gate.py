#!/usr/bin/env python3
"""Pre-upload slot gate.
Usage: python3 slot_gate.py manifest.json approvals.json
approvals.json is written by the reviewer (Reem), never by the producer:
 {"_banned_disclosure": ["old phrase", ...],
  "<video sha256>": {"approved_by": "...", "approved_at": "...",
                     "desc_sha256": "...", "cover_sha256": "..."}}
manifest.json describes the slot: video, description, cover (paths relative to it),
 duration, width, height, fps, vcodec, pix_fmt, acodec, lufs_min, lufs_max, tp_max,
 disclosure_line, cover_width, cover_height.
The video hash must be a key in approvals.json. Exit 0 = PASS, 1 = FAIL."""
import hashlib, json, os, re, subprocess, sys

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def main(mp, ap):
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
    if os.access(ap, os.W_OK):
        print("WARN approvals file is writable here; keep it read-only for the producer")
    try:
        vp = os.path.join(base, m["video"])
        ck("video exists, non-empty", os.path.isfile(vp) and os.path.getsize(vp) > 0)
        ck("ASCII simple name", re.fullmatch(r"[A-Za-z0-9_.-]+", m["video"]) is not None, m["video"])
        if not os.path.isfile(vp):
            return report(res)
        h = sha(vp); ap_e = ap_data.get(h)
        ck("video sha256 is in reviewer approvals", ap_e is not None, h)
        if ap_e:
            ck("approval has approver and time", bool(ap_e.get("approved_by") and ap_e.get("approved_at")),
               f'{ap_e.get("approved_by")} {ap_e.get("approved_at")}')
        d = sh("ffmpeg", "-v", "error", "-i", vp, "-f", "null", "-")
        ck("full decode clean (no decode errors)", d.returncode == 0 and d.stderr.strip() == "",
           ("DECODE ERRORS IN THE FILE ITSELF: " + d.stderr.strip()[:200]) if d.stderr.strip() or d.returncode else "")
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
            ck("duration", abs(dur - m["duration"]) < 0.05, f"{dur:.3f}")
            ck("size", (v.get("width"), v.get("height")) == (m["width"], m["height"]), f'{v.get("width")}x{v.get("height")}')
            ck("fps", fps > 0 and abs(fps - m["fps"]) < 0.01, f"{fps:.2f}")
            ck("video codec/pix_fmt", (v.get("codec_name"), v.get("pix_fmt")) == (m["vcodec"], m["pix_fmt"]), f'{v.get("codec_name")}/{v.get("pix_fmt")}')
            ck("audio codec", a.get("codec_name") == m["acodec"], a.get("codec_name", "none"))
        e = sh("ffmpeg", "-nostats", "-i", vp, "-af", "ebur128=peak=true", "-f", "null", "-")
        I = re.findall(r"I:\s+(-?[\d.]+) LUFS", e.stderr); P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e.stderr)
        if I and P:
            ck("loudness range", m["lufs_min"] <= float(I[-1]) <= m["lufs_max"], f"{I[-1]} LUFS")
            ck("true peak", float(P[-1]) <= m["tp_max"], f"{P[-1]} dBTP")
        else:
            ck("loudness measured", False, "ebur128 gave no summary")
        dp = os.path.join(base, m["description"])
        ck("description exists", os.path.isfile(dp))
        if os.path.isfile(dp):
            ck("description sha256 equals approved", ap_e is not None and sha(dp) == ap_e.get("desc_sha256"), sha(dp))
            t = open(dp, encoding="utf-8").read(); lines = t.splitlines()
            ck("disclosure is first line", bool(lines) and lines[0].strip() == m["disclosure_line"])
            bad = [b for b in ap_data.get("_banned_disclosure", []) if b in t]
            ck("no old disclosure wording anywhere", not bad, ("found: " + ", ".join(bad)) if bad else "")
        cp = os.path.join(base, m["cover"])
        ck("cover exists", os.path.isfile(cp))
        if os.path.isfile(cp):
            ck("cover sha256 equals approved", ap_e is not None and sha(cp) == ap_e.get("cover_sha256"), sha(cp))
            try:
                from PIL import Image
                sz = Image.open(cp).size
                ck("cover dimensions", sz == (m["cover_width"], m["cover_height"]), f"{sz[0]}x{sz[1]}")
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
    if len(sys.argv) != 3:
        print("usage: slot_gate.py manifest.json approvals.json"); sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
