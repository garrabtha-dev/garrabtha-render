#!/usr/bin/env python3
"""Make the queue tell the truth about what is already out.

state/<episode>.json carries published_at, written from an API read-back. A
queue row whose episode has that row is published, whatever the queue still
says. Nothing wrote this back before, so the queue kept counting published
episodes as approved: on 2026-12-15 ez showed ten approved while two of them
(ez-133, ez-135) were already public, which is the "queue that lies about its
own depth" that lets a channel go quiet unnoticed.

  python3 tools/sync_queue_status.py --dry-run
  python3 tools/sync_queue_status.py
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    changed = []
    for qp in sorted((ROOT / "queue").glob("*.json")):
        q = json.loads(qp.read_text(encoding="utf-8"))
        touched = False
        for t in q.get("topics") or []:
            if t.get("status") == "published":
                continue
            sp = ROOT / "state" / ("%s.json" % t["id"])
            if not sp.exists():
                continue
            try:
                st = json.loads(sp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if st.get("published_at"):
                t["status"] = "published"
                t.setdefault("published_at", st["published_at"])
                changed.append("%s (%s)" % (t["id"], qp.stem))
                touched = True
        if touched and not args.dry_run:
            qp.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if changed:
        print("marked published: " + ", ".join(changed))
    else:
        print("queue already agrees with state/")
    for qp in sorted((ROOT / "queue").glob("*.json")):
        q = json.loads(qp.read_text(encoding="utf-8"))
        ap_ = [t["id"] for t in q.get("topics") or [] if t.get("status") == "approved"]
        print("%-22s approved=%d %s" % (qp.stem, len(ap_), ap_))


if __name__ == "__main__":
    main()
