#!/usr/bin/env python3
"""Every public video's description carries the affiliate link, or the report says which.

Main, 2026-12-24: the comment needs a scope that two channels do not have, and a
held comment can vanish. The description does not: it is written by the upload
itself, it shows on every surface, and it is the one commission path that works
on all four channels. So the description is audited the same way the comment is.

  * list the channel's public uploads in the window,
  * read each video's snippet (no comment scope needed),
  * look for tag=1234560c6b-21 in the description,
  * missing: append the affiliate block once (--fix) and re-read,
  * unreadable: record it, never guess.

  python3 tools/description_audit.py --channel ganyahziyada --days 30
  python3 tools/description_audit.py --channel ganyahziyada --days 30 --fix
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
TAG = "tag=1234560c6b-21"
BLOCK = (
    "\n\nلينك أمازون:\nhttps://www.amazon.eg/?%s\n\n"
    "اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، "
    "والسعر اللي بتدفعه مش بيتغير بسببها." % TAG
)


def use_channel_secrets(channel):
    path = ROOT / "channels" / ("%s.json" % channel)
    prefix = "YT_"
    if path.exists():
        prefix = json.loads(path.read_text(encoding="utf-8")).get("upload", {}).get(
            "secret_prefix", "YT_")
    for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        v = os.environ.get(prefix + k, "").strip()
        if v:
            os.environ["YT_" + k] = v
    return prefix


def token():
    body = urllib.parse.urlencode({
        "client_id": os.environ.get("YT_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get("YT_REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("access_token") or ""


def call(path, tok, method="GET", body=None, **params):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()

    prefix = use_channel_secrets(a.channel)
    tok = token()
    if not tok:
        raise SystemExit("no token for %s" % a.channel)
    me = call("/channels", tok, part="contentDetails", mine="true")
    items = me.get("items") or []
    if not items:
        raise SystemExit("no channel for %s" % a.channel)
    playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    print("channel %s (prefix %s)" % (a.channel, prefix))

    # Page through the whole uploads playlist. The first version read only the
    # newest 50 uploads, so on the bigger channels most of the window was never
    # looked at (main, 2026-12-24: cover every video in the window).
    vids, page = [], None
    while True:
        params = dict(part="snippet", playlistId=playlist, maxResults=50)
        if page:
            params["pageToken"] = page
        pl = call("/playlistItems", tok, **params)
        for it in pl.get("items") or []:
            s = it.get("snippet") or {}
            vids.append({"id": (s.get("resourceId") or {}).get("videoId"),
                         "published": s.get("publishedAt", "")})
        page = pl.get("nextPageToken")
        if not page or len(vids) >= a.limit:
            break
    vids = [v for v in vids if v["id"]][: a.limit]

    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)
    rows, missing, fixed = [], [], []
    for i in range(0, len(vids), 50):
        chunk = [v["id"] for v in vids[i:i + 50]]
        d = call("/videos", tok, part="snippet,status", id=",".join(chunk))
        for v in d.get("items") or []:
            st = v.get("status") or {}
            if st.get("privacyStatus") != "public":
                continue
            sn = v.get("snippet") or {}
            pub = sn.get("publishedAt", "")
            try:
                when = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
            except ValueError:
                when = dt.datetime.now(dt.timezone.utc)
            if when < cutoff:
                continue
            desc = sn.get("description") or ""
            has = TAG in desc.replace(" ", "")
            # A link without the tag is not something to append to: the video would
            # end up with two Amazon blocks. It is reported for a human instead.
            link_without_tag = (not has) and ("amazon.eg" in desc)
            rec = {"id": v["id"], "title": sn.get("title", ""), "published": pub,
                   "has_tag": has}
            if not has and a.fix and not link_without_tag:
                new_desc = (desc.rstrip() + BLOCK).strip()
                # Send back every snippet field we were given, with only the
                # description changed: a partial snippet clears tags, language and
                # localisation on a published video.
                keep = ("title", "tags", "categoryId", "defaultLanguage",
                        "defaultAudioLanguage", "localized")
                snip = {k: sn[k] for k in keep if k in sn}
                snip.setdefault("title", sn.get("title", ""))
                snip.setdefault("categoryId", "27")
                snip["description"] = new_desc
                body = {"id": v["id"], "snippet": snip}
                try:
                    call("/videos", tok, method="PUT", body=body, part="snippet")
                    chk = call("/videos", tok, part="snippet", id=v["id"])
                    got = ((chk.get("items") or [{}])[0].get("snippet") or {}).get("description", "")
                    has = TAG in got.replace(" ", "")
                    fixed.append({"id": v["id"], "title": rec["title"], "now_has_tag": has})
                    # The read right after a write can still return the old
                    # description. Say what the write was, and what the read showed,
                    # rather than claiming a fix that was not seen.
                    print("  WROTE %s %s - read back: %s"
                          % (v["id"], rec["title"][:40],
                             "tag present" if has else "tag not visible yet"))
                    rec["has_tag"] = has
                except urllib.error.HTTPError as e:
                    print("  FIX FAILED %s HTTP %s %s" % (v["id"], e.code,
                                                          e.read().decode("utf-8", "replace")[:160]))
            if link_without_tag:
                rec["link_without_tag"] = True
                print("  LINK WITHOUT TAG %s %s - not rewritten, needs a human" % (v["id"], rec["title"][:40]))
            rows.append(rec)
            if not rec["has_tag"]:
                missing.append({"id": v["id"], "title": rec["title"], "published": pub})
                print("  NO TAG %s %s" % (v["id"], rec["title"][:52]))

    summary = {"channel": a.channel,
               "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "checked": len(rows), "with_tag": sum(1 for r in rows if r["has_tag"]),
               "missing": missing, "fixed": fixed}
    print("SUMMARY %s: checked %d public videos in %d days, with tag %d, missing %d, fixed %d"
          % (a.channel, summary["checked"], a.days, summary["with_tag"], len(missing), len(fixed)))

    path = ROOT / "state" / "description_audit.json"
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data[a.channel] = summary
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    sys.exit(main())
