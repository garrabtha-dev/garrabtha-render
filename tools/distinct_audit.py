#!/usr/bin/env python3
"""Would the distinct gate have refused the videos the channel already published?

Owner request 2026-12-22: after a format word (عبوة، كبيرة، سعر، لتر) made the gate
refuse a genuinely new subject, the question is how much real work the rule would
have thrown away. This replays the gate's own subject rule over the channel's
published videos: each one is compared with every other, exactly as
check_subject() compares a new episode with the history.

  python3 tools/distinct_audit.py --channel ganyahziyada
  python3 tools/distinct_audit.py --channel ganyahziyada --show
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_distinct as cd  # noqa: E402


def rows_for(channel):
    p = ROOT / "state" / "public_videos.json"
    if not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    return [r for r in ((d.get("channels") or {}).get(channel) or [])
            if (r.get("privacy") or "") == "public"]


def verdict(mine_title, mine_body, their_title, their_desc):
    """The same two rules check_subject() applies, without the printing."""
    mine = set(cd.ar_tokens(mine_title))
    my_title = set(mine)
    their = set(cd.ar_tokens(their_title))
    their_title = set(their)
    shared = sorted(mine & their)
    in_both = [w for w in shared if w in my_title and w in their_title and w not in cd.AR_BRAND]
    specific = [w for w in shared if w not in cd.AR_GENERIC]
    specific_in_both = [w for w in in_both if w not in cd.AR_GENERIC]
    my_nb = my_title - cd.AR_BRAND - cd.AR_GENERIC
    their_nb = their_title - cd.AR_BRAND - cd.AR_GENERIC
    t_ov = 0.0
    if my_nb and their_nb:
        t_ov = len(my_nb & their_nb) / max(len(my_nb), len(their_nb))
    if t_ov >= cd.TITLE_OVERLAP and len(my_nb & their_nb) >= 2:
        return True, sorted(my_nb & their_nb)
    if len(specific_in_both) >= cd.FAIL_SHARED:
        return True, specific_in_both
    return False, specific


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    rows = rows_for(a.channel)
    if not rows:
        print("no snapshot rows for %s" % a.channel)
        return 1
    def when(r):
        try:
            return dt.datetime.fromisoformat(str(r.get("published") or "").replace("Z", "+00:00"))
        except Exception:
            return None

    # A long episode and its Short share a title, so they always "repeat" each
    # other. Compare distinct titles only, or the audit counts every Short as a
    # refusal of its own long video.
    seen, uniq = set(), []
    for r in rows:
        key = " ".join(cd.ar_tokens(r.get("title") or ""))
        if key and key not in seen:
            seen.add(key)
            uniq.append(r)
    rows = uniq

    refused = []
    for i, r in enumerate(rows):
        tr = when(r)
        for j, o in enumerate(rows):
            if i == j:
                continue
            # the real gate only compares against the last SUBJECT_DAYS, so a pair
            # further apart than that could never have met.
            to = when(o)
            if tr and to and abs((tr - to).days) > cd.SUBJECT_DAYS:
                continue
            bad, words = verdict(r.get("title") or "", r.get("description") or "",
                                 o.get("title") or "", o.get("description") or "")
            if bad:
                # Count the pair once, against the LATER video: the earlier one was
                # published before the repeat existed, so it cannot be the refusal.
                if tr and to and tr >= to:
                    refused.append((r.get("title") or "", o.get("title") or "", words))
                    break
    print("%s: %d public video(s), %d would be refused as a repeat (%.0f%%)"
          % (a.channel, len(rows), len(refused), 100.0 * len(refused) / max(1, len(rows))))
    if a.show:
        for mine, theirs, words in refused[:40]:
            print("  %r  ~  %r  %s" % (mine[:52], theirs[:52], "/".join(words)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
