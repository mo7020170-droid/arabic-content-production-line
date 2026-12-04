#!/usr/bin/env bash
# Run every automated check in this repo in one go. Exit 0 only when all of them pass.
# Usage: ./check.sh [captions.txt]     (defaults to sample_captions.txt)
set -u
# Needs: pip install -r requirements.txt -r requirements-dev.txt
captions="${1:-sample_captions.txt}"
cards="${2:-}"
approved="${3:-}"
fail=0
echo "== pytest =="
python3 -m pytest -q || fail=1
echo "== contrast =="
python3 contrast_check.py || fail=1
echo "== captions: ${captions} =="
python3 caption_lint.py "${captions}" || fail=1
if [ -n "${cards}" ]; then
  echo "== cards: ${cards} =="
  python3 check_cards.py "${cards}" || fail=1
fi
if [ -n "${approved}" ]; then
  echo "== approvals: ${approved} =="
  python3 approve.py verify ${approved} || fail=1
fi
if [ "${fail}" -ne 0 ]; then
  echo "RESULT: something failed - fix it before review"
else
  echo "RESULT: all checks passed (the manual review still applies)"
fi
exit "${fail}"
