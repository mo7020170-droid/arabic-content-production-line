#!/usr/bin/env python3
"""Append one upload attempt to a JSONL log, error text verbatim.
Usage: upload_log.py LOG.jsonl --file F.mp4 --session ID --step STEP --result ok|fail
          --loaded-size N [--approved-bytes N] [--approved-hash sha256:<hex>]
          [--error-file ERR.txt] [--tool-output-file OUT.txt]
Rules enforced here, not by the person uploading:
 - result=fail requires --error-file (non-empty): no failed line without the verbatim reason.
 - result=ok requires --loaded-size.
 - The line records bytes, loaded_size and size_match (loaded_size == bytes, and == approved_bytes when given).
   result=ok with size_match=false is refused (exit 3) and still logged as a fail line.
 - Records the full path and the typed hash sha256:<hex>; approved_hash_match when --approved-hash is given.
 - Written with flush + fsync."""
import argparse, hashlib, json, os, sys, time

def main():
    p = argparse.ArgumentParser()
    p.add_argument("log"); p.add_argument("--file", required=True); p.add_argument("--session", required=True)
    p.add_argument("--step", required=True); p.add_argument("--result", required=True, choices=["ok", "fail"])
    p.add_argument("--loaded-size", type=int); p.add_argument("--approved-bytes", type=int)
    p.add_argument("--approved-hash"); p.add_argument("--error-file"); p.add_argument("--tool-output-file")
    a = p.parse_args()
    rd = lambda x: open(x, encoding="utf-8", errors="replace").read() if x else None
    err = rd(a.error_file)
    if a.result == "fail" and not (err and err.strip()):
        print("REFUSED: result=fail needs --error-file with the verbatim error text", file=sys.stderr); return 2
    if a.result == "ok" and a.loaded_size is None:
        print("REFUSED: result=ok needs --loaded-size", file=sys.stderr); return 2
    h = hashlib.sha256()
    with open(a.file, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    size = os.path.getsize(a.file); got = "sha256:" + h.hexdigest()
    match = a.loaded_size is not None and a.loaded_size == size and (a.approved_bytes is None or a.approved_bytes == size)
    ahm = None if a.approved_hash is None else (a.approved_hash.strip().lower() == got)
    result = a.result; rc = 0
    if result == "ok" and (not match or ahm is False):
        result = "fail"; rc = 3
        err = (err or "") + "GATE-CHECK: ok was claimed but size_match=%s approved_hash_match=%s" % (match, ahm)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "path": os.path.abspath(a.file), "file": os.path.basename(a.file),
           "bytes": size, "loaded_size": a.loaded_size, "approved_bytes": a.approved_bytes, "size_match": match,
           "hash": got, "approved_hash": a.approved_hash, "approved_hash_match": ahm,
           "session": a.session, "step": a.step, "result": result, "claimed_result": a.result,
           "error_verbatim": err, "tool_output": rd(a.tool_output_file)}
    with open(a.log, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush(); os.fsync(f.fileno())
    print(json.dumps({k: rec[k] for k in ("result", "bytes", "loaded_size", "size_match", "approved_hash_match")}))
    return rc

if __name__ == "__main__":
    sys.exit(main())
