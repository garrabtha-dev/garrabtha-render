#!/bin/sh
# The audit must reproduce the incident it was written for: three private-only ids
# reading public on ezaytekhtar at 17:19 Cairo on 2026-12-08.
out=$(python3 tools/audit_public.py --from-json tests/fixtures/incident-2026-12-08-1719z.json)
code=$?
printf '%s\n' "$out"
if [ "$code" -ne 1 ]; then
  echo "FAIL: expected exit 1 (findings), got $code"
  exit 1
fi
for id in g2g0FBnofOY xfSbEc91yMs 6T2OiyHlfI8; do
  printf '%s\n' "$out" | grep -q "LEAK.*$id" || { echo "FAIL: $id was not flagged"; exit 1; }
done
echo "PASS: all three incident ids are flagged"
