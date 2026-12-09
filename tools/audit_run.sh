#!/bin/sh
# One hourly audit run: pull, check, log the result, commit. Prints a one-line summary.
# Usage: sh tools/audit_run.sh
set -u
cd "$(dirname "$0")/.." || exit 1
git pull -q --rebase origin main || echo "note: pull failed, running on the local tree"
set -a; . /downloads/.keys/wc.env; set +a
YT_CLIENT_ID="$WID"; YT_CLIENT_SECRET="$WSEC"
YT_REFRESH_TOKEN=$(python3 -c "import json;d=json.load(open('/downloads/.keys/tokw_yt.json'));print(d.get('refresh_token') or d.get('refreshToken') or '')")
export YT_CLIENT_ID YT_CLIENT_SECRET YT_REFRESH_TOKEN
python3 tools/audit_public.py \
  --channel UCXm8vdv9eljhySa9HjHPaOQ --channel UCdu9fVNfhWCRkqsBrBGvefg \
  --channel UCUyFKrHzfTXHlo7dj-HFqjw --channel UCxC-3g835bzMyIvTZ5Ba-Ag > /tmp/audit_last.txt 2>&1
code=$?
python3 - <<'PY'
import json, re, datetime
txt = open('/tmp/audit_last.txt', encoding='utf-8').read()
bad = [l.strip() for l in txt.splitlines() if re.match(r'\s*(LEAK|FINDING|UNDECLARED-PUBLIC)\b', l)]
unv = [l.split('channel')[-1].strip() for l in txt.splitlines() if 'UNVERIFIED' in l]
rec = {"at": datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
       "findings": len(bad), "unverified": unv, "detail": " | ".join(bad)}
with open('state/audit-log.jsonl', 'a', encoding='utf-8') as fh:
    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
print("logged:", json.dumps(rec, ensure_ascii=False))
PY
if git diff --quiet -- state/audit-log.jsonl; then
  echo "log unchanged"
else
  git add state/audit-log.jsonl
  git commit -q -m "audit: hourly visibility run, findings $(tail -1 state/audit-log.jsonl | python3 -c 'import json,sys;print(json.load(sys.stdin)["findings"])')"
  git push -q origin HEAD:main
fi
echo "audit exit=$code | runs logged=$(wc -l < state/audit-log.jsonl) | findings=$(tail -1 state/audit-log.jsonl | python3 -c 'import json,sys;print(json.load(sys.stdin)["findings"])')"
