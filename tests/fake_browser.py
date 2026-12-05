#!/usr/bin/env python3
"""Stand-in for the browser CLI, for tests only. Never used against a real account.

Reads a scenario JSON from $STUB_SCENARIO and appends every call to $STUB_CALLS.
Each action's value is a list; calls take the next item and the last item repeats.
A string item is printed as raw text (read-page). A dict is printed as JSON.
{"__fail__": "text"} makes the call exit 1 with that text on stderr.
"""
import json, os, sys


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    scen = json.load(open(os.environ["STUB_SCENARIO"], encoding="utf-8"))
    calls = os.environ["STUB_CALLS"]
    idx_path = calls + ".idx.json"
    idx = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {}
    with open(calls, "a", encoding="utf-8") as f:
        f.write(json.dumps({"action": action, "argv": sys.argv[2:]}, ensure_ascii=False) + "\n")
    seq = scen.get(action) or []
    n = idx.get(action, 0)
    resp = seq[min(n, len(seq) - 1)] if seq else {}
    idx[action] = n + 1
    json.dump(idx, open(idx_path, "w", encoding="utf-8"))
    if isinstance(resp, dict) and "__fail__" in resp:
        sys.stderr.write(str(resp["__fail__"]))
        return 1
    if isinstance(resp, str):
        sys.stdout.write(resp if resp.endswith("\n") else resp + "\n")
    else:
        sys.stdout.write(json.dumps(resp))
    return 0


if __name__ == "__main__":
    sys.exit(main())
