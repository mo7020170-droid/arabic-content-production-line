#!/usr/bin/env python3
"""Pre-upload slot gate. Usage: python3 slot_gate.py manifest.json
Manifest: {"video": "file.mp4", "sha256": "...", "approved_by": "...", "approved_at": "...",
 "duration": 18.7, "width": 1080, "height": 1920, "fps": 30, "vcodec": "h264",
 "pix_fmt": "yuv420p", "acodec": "aac", "lufs_min": -15.5, "lufs_max": -13, "tp_max": -2.0,
 "description": "desc.txt", "disclosure_line": "exact first line"}
Exit 0 = PASS, 1 = FAIL. Any failed check blocks the upload."""
import hashlib, json, os, re, subprocess, sys

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

def main(mp):
    m = json.load(open(mp, encoding="utf-8")); base = os.path.dirname(os.path.abspath(mp))
    p = os.path.join(base, m["video"]); res = []
    def ck(n, ok, d=""): res.append((n, bool(ok), d))
    ck("file exists, non-empty", os.path.isfile(p) and os.path.getsize(p) > 0)
    ck("ASCII simple name", re.fullmatch(r"[A-Za-z0-9_.-]+", m["video"]) is not None, m["video"])
    if not os.path.isfile(p):
        return report(res)
    h = hashlib.sha256(open(p, "rb").read()).hexdigest()
    ck("sha256 equals approved", h == m.get("sha256"), h)
    r = sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", p)
    ck("ffprobe opens file", r.returncode == 0, r.stderr.strip()[:120])
    if r.returncode == 0:
        j = json.loads(r.stdout); v = next((s for s in j["streams"] if s["codec_type"] == "video"), {})
        a = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
        fr = v.get("r_frame_rate", "0/1").split("/"); fps = float(fr[0]) / float(fr[1] or 1)
        d = float(j["format"]["duration"])
        ck("duration", abs(d - m["duration"]) < 0.05, f"{d:.3f}")
        ck("size", (v.get("width"), v.get("height")) == (m["width"], m["height"]), f'{v.get("width")}x{v.get("height")}')
        ck("fps", abs(fps - m["fps"]) < 0.01, f"{fps:.2f}")
        ck("video codec/pix_fmt", (v.get("codec_name"), v.get("pix_fmt")) == (m["vcodec"], m["pix_fmt"]), f'{v.get("codec_name")}/{v.get("pix_fmt")}')
        ck("audio codec", a.get("codec_name") == m["acodec"], a.get("codec_name", "none"))
    e = sh("ffmpeg", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-")
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", e.stderr); P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e.stderr)
    if I and P:
        ck("loudness range", m["lufs_min"] <= float(I[-1]) <= m["lufs_max"], f"{I[-1]} LUFS")
        ck("true peak", float(P[-1]) <= m["tp_max"], f"{P[-1]} dBTP")
    else:
        ck("loudness measured", False, "ebur128 gave no summary")
    if m.get("description"):
        t = open(os.path.join(base, m["description"]), encoding="utf-8").read()
        ck("description non-empty", t.strip() != "")
        ck("disclosure is first line", t.splitlines()[0].strip() == m["disclosure_line"] if t.strip() else False)
    return report(res)

def report(res):
    for n, ok, d in res:
        print(("PASS " if ok else "FAIL ") + n + (f"  [{d}]" if d else ""))
    ok = all(x[1] for x in res); print("GATE:", "PASS" if ok else "FAIL"); return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
