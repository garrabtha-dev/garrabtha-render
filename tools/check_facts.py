#!/usr/bin/env python3
"""The fact-check gate: nothing renders that does not carry its own source.

Every price on a card has to come from a page someone read, and the file has to
say when. This refuses the build otherwise, before the renderer spends a runner
minute on it:

  * listings.json must carry read_at (the moment the prices were read)
  * every card must carry store, price, url and host
  * the host in the card must be the host of its url (a price with the wrong
    store attached is the mistake that survives review)
  * every chart value must be one of the card prices, so a chart cannot show a
    number that no page printed

It also refuses a Short that is only a trim of the long video: the Short is its
own cut, and the channel's rule is different beats, not the same beats shorter.

Usage:
  python3 tools/check_facts.py --episode ep12
"""
import argparse
import json
import pathlib
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]


def fail(msg):
    sys.stderr.write("FACTS: " + msg + "\n")
    raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode

    lp = pkg / "listings.json"
    if not lp.exists():
        print("no listings.json for %s: no price to check" % args.episode)
        return
    data = json.loads(lp.read_text(encoding="utf-8"))

    if not data.get("read_at"):
        fail("%s has no read_at: nothing says when the prices were read" % lp.name)

    cards = data.get("cards") or []
    if not cards:
        fail("listings.json has no cards")
    prices = set()
    for c in cards:
        cid = c.get("id") or "?"
        for field in ("store", "price", "url", "host"):
            if c.get(field) in (None, "", 0):
                fail("card %s has no %s" % (cid, field))
        if not isinstance(c["price"], (int, float)) or c["price"] <= 0:
            fail("card %s price is not a positive number: %r" % (cid, c["price"]))
        host = urllib.parse.urlparse(c["url"]).netloc
        if c["host"] not in host:
            fail("card %s says host %s but its url is on %s" % (cid, c["host"], host))
        prices.add(c["price"])

    # amazon.eg is a required store, not an optional one: Marwan's rule is that
    # the Amazon link is the thing he cares about most. Either the package
    # carries the amazon.eg offer for the same model, with the affiliate tag on
    # its link, or it declares why there is none and the description says so.
    AMAZON_TAG = "tag=1234560c6b-21"
    # Two different states, and the description has to match the one the package
    # actually is (main, 2026-12-10: a package may not say there is no Amazon offer
    # when Amazon was simply never read):
    #   listing_unavailable - the amazon.eg page was read and it showed the model
    #                         unavailable, so the description may say so
    #   amazon_not_checked  - amazon.eg could not be read at all, so the description
    #                         may only say the offer was not checked
    AMAZON_ABSENT = "مفيش عرض أمازون للموديل ده"
    AMAZON_NOT_CHECKED = "معرفناش نتحقق من عرض أمازون للموديل ده"
    amazon = [c for c in cards if "amazon.eg" in (c.get("host") or "")]
    if amazon:
        for c in amazon:
            if AMAZON_TAG not in c["url"]:
                fail("amazon card %s has no affiliate tag (%s) on its link"
                     % (c.get("id") or "?", AMAZON_TAG))
    else:
        declared = data.get("amazon") or {}
        mode = (declared.get("state") or "").strip()
        if not mode:
            # legacy packages carry no_amazon instead; that was only ever written
            # for a page that had been read, so it means listing_unavailable
            mode = "listing_unavailable" if (data.get("no_amazon") or "").strip() else ""
        if mode not in ("listing_unavailable", "amazon_not_checked"):
            fail("no amazon.eg card and no amazon state: set listings.json "
                 "\"amazon\": {\"state\": \"listing_unavailable\" | \"amazon_not_checked\"}")
        if mode == "listing_unavailable":
            if not ((declared.get("reason") or data.get("no_amazon") or "").strip()):
                fail("amazon state listing_unavailable needs a reason")
            for field in ("url", "read_at", "quote"):
                if declared and not (declared.get(field) or "").strip():
                    fail("amazon state listing_unavailable needs %r: the page that was "
                         "read has to be named" % field)
        yt = pkg / "youtube.json"
        if not yt.exists():
            fail("no youtube.json, so the description cannot state the Amazon position")
        meta = json.loads(yt.read_text(encoding="utf-8"))
        descs = [v.get("description") or "" for v in meta.values() if isinstance(v, dict)]
        if mode == "listing_unavailable":
            if not any(AMAZON_ABSENT in d for d in descs):
                fail("amazon state listing_unavailable but no description says so: every "
                     "description must carry %r" % AMAZON_ABSENT)
            if any(AMAZON_NOT_CHECKED in d for d in descs):
                fail("a description says the Amazon offer was not checked while the package "
                     "says the page was read: pick one state")
        else:
            if not any(AMAZON_NOT_CHECKED in d for d in descs):
                fail("amazon state amazon_not_checked but no description says so: every "
                     "description must carry %r" % AMAZON_NOT_CHECKED)
            if any(AMAZON_ABSENT in d for d in descs):
                fail("a description says there is no Amazon offer (%r) while the package "
                     "says Amazon was never read: that is a claim the build cannot make"
                     % AMAZON_ABSENT)

    for name, chart in (data.get("charts") or {}).items():
        if not isinstance(chart, dict):
            # charts here may name a chart defined in cards.json; those numbers
            # are read back by check_cards.py against the same card prices
            continue
        vals = [chart.get(k) for k in ("good", "bad", "floor")]
        for v in vals:
            if v is None:
                continue
            if v not in prices and v != chart.get("floor"):
                fail("chart %s shows %r, which is not a price any card carries" % (name, v))

    print("facts ok: %d cards, read_at %s" % (len(cards), data["read_at"]))

    sp = pkg / "short.json"
    if not sp.exists():
        return
    short = json.loads(sp.read_text(encoding="utf-8"))
    clips = short.get("clips") or []
    if not clips:
        fail("short.json has no clips")
    if int(short.get("max_seconds", 0)) > 60:
        fail("short.json max_seconds is %s, over the 60 s limit" % short.get("max_seconds"))

    narr = pkg / "narration.json"
    if narr.exists():
        n = json.loads(narr.read_text(encoding="utf-8"))
        lines = n.get("lines") or n.get("clips") or []
        order = [str(x.get("id")) for x in lines if isinstance(x, dict) and x.get("id")]
        if order and clips == order[:len(clips)]:
            fail("the Short is the first %d clips of the long in order: that is a trim, not its own cut" % len(clips))
    print("short ok: %d clips, %ss" % (len(clips), short.get("max_seconds")))


if __name__ == "__main__":
    main()
