#!/usr/bin/env python3
"""Append one upload attempt to a JSONL log, error text verbatim.
Usage: upload_log.py LOG.jsonl --file F.mp4 --session ID --step STEP --result ok|fail [--error-file ERR.txt]
The error text is read from a file (never from the command line) and stored byte for byte as a JSON string.
Hash is recorded typed: sha256:<hex>."""
import argparse, hashlib, json, os, sys, time

def main():
    p = argparse.ArgumentParser()
    p.add_argument("log"); p.add_argument("--file", required=True); p.add_argument("--session", required=True)
    p.add_argument("--step", required=True); p.add_argument("--result", required=True, choices=["ok", "fail"])
    p.add_argument("--error-file"); p.add_argument("--tool-output-file")
    a = p.parse_args()
    h = hashlib.sha256()
    with open(a.file, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    rd = lambda x: open(x, encoding="utf-8", errors="replace").read() if x else None
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "file": os.path.basename(a.file), "bytes": os.path.getsize(a.file),
           "hash": "sha256:" + h.hexdigest(), "session": a.session, "step": a.step, "result": a.result,
           "error_verbatim": rd(a.error_file), "tool_output": rd(a.tool_output_file)}
    with open(a.log, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False)[:300])

if __name__ == "__main__":
    sys.exit(main())
