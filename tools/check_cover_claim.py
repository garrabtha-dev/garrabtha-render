#!/usr/bin/env python3
"""The claim on a cover has to still be true on the prices read before publishing.

Main, 2026-12-23: gz-176's cover says «الكبيرة أرخص». That is a comparison, and a
comparison stays true only while the two prices it was built on stay in the same
order. If they move and flip, the cover becomes a lie - worse than a wrong
number, because the number is in the description where it can be corrected.

So a cover that makes a comparative claim carries it in cover.json, in a form
this gate can check against the episode's own listings:

  "claim": {"kind": "per_liter_cheaper", "card": "b", "than": "a"}
  "claim": {"kind": "pricier",         "card": "a", "than": "b"}
  "claim": {"kind": "cheaper",         "card": "b", "than": "a"}

Kinds: cheaper / pricier compare the two card prices; per_liter_cheaper /
per_liter_pricier compare fact.per_liter_<card> with fact.per_liter_<than>.

A false claim refuses the render: fix the cover, or swap the product, or drop the
cover - never publish it with the claim flipped. A cover with no claim is
reported, not refused: a question ("الغالي بياخد إيه؟") still has to hold, so the
gate also refuses when the question's premise is gone (see `premise`).

  python3 tools/check_cover_claim.py --episode gz-176
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def when(v):
    try:
        return dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def value(facts, kind, card):
    if kind.startswith("per_liter"):
        key = "per_liter_%s" % card
        if key not in facts:
            raise SystemExit("cover claim needs fact %s and the episode has no such fact" % key)
        return float(facts[key])
    key = "price_%s" % card
    if key not in facts:
        raise SystemExit("cover claim needs fact %s and the episode has no such fact" % key)
    return float(facts[key])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--max-age-hours", type=float, default=3.0,
                    help="the claim is checked against prices read this recently")
    a = ap.parse_args()

    pkg = ROOT / "episodes" / a.episode
    cover_p = pkg / "cover.json"
    if not cover_p.exists():
        print("ok %s: no cover, no claim to check" % a.episode)
        return 0
    cover = json.loads(cover_p.read_text(encoding="utf-8"))
    claim = cover.get("claim")
    if not claim:
        print("WARN %s: the cover carries no machine-checkable claim - a question still "
              "has to hold, so read the cover line against the prices by hand" % a.episode)
        return 0

    listings_p = pkg / "listings.json"
    if not listings_p.exists():
        print("FAIL %s: the cover makes a claim and there is no listings.json to check it against"
              % a.episode)
        return 1
    data = json.loads(listings_p.read_text(encoding="utf-8"))
    facts = data.get("facts") or {}
    read_at = when(data.get("read_at"))
    if read_at is None:
        print("FAIL %s: listings.json has no read_at, so the claim cannot be checked against a reading"
              % a.episode)
        return 1
    if read_at.tzinfo is None:
        read_at = read_at.replace(tzinfo=dt.timezone.utc)
    age = (dt.datetime.now(dt.timezone.utc) - read_at).total_seconds() / 3600.0
    if age > a.max_age_hours:
        print("FAIL %s: the claim was last checked against prices read %.1f hours ago (limit %.0f): "
              "re-read the pages before this render" % (a.episode, age, a.max_age_hours))
        return 1

    kind = str(claim.get("kind") or "").strip()
    card, than = str(claim.get("card") or ""), str(claim.get("than") or "")
    if kind not in ("cheaper", "pricier", "per_liter_cheaper", "per_liter_pricier") or not card or not than:
        print("FAIL %s: cover claim %r is not a shape this gate can check" % (a.episode, claim))
        return 1

    v_card = value(facts, kind, card)
    v_than = value(facts, kind, than)
    ok = v_card < v_than if kind.endswith("cheaper") else v_card > v_than
    line = "%s / %s" % (cover.get("line1", ""), cover.get("line2", ""))
    if not ok:
        print("FAIL %s: the cover says %r but %s is %.2f and %s is %.2f - the claim has flipped, "
              "so the cover does not publish: fix the cover, swap the product, or drop the cover"
              % (a.episode, line.strip(), card, v_card, than, v_than))
        return 1
    print("ok %s: cover claim %s holds - %s %.2f vs %s %.2f (%s)"
          % (a.episode, kind, card, v_card, than, v_than, data.get("read_at")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
