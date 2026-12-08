#!/usr/bin/env python3
"""List what is actually public on a channel, so a leak cannot stay silent.

Reads each channel's uploads playlist and every video's status, and prints what is
public with its publish time. A public video published within --since-hours whose id
is not in state/uploads.json is flagged LEAK.

state/uploads.json is only a partial manifest (it lists the recent episodes), so a
flagged video still needs a look at its title and description: a test-looking title
or a duplicate master is a leak, while an Arabic episode title from a past slot is a
real video the manifest simply predates.

  python3 tools/audit_public.py --channel UC... --channel UC...

Standard library only, same OAuth env vars as the rest of the tools.
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def known_ids():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "uploads.json")
    try:
        d = json.load(open(path))
    except (OSError, ValueError):
        return set()
    return {v.get("video_id") for v in d.values() if isinstance(v, dict) and v.get("video_id")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--channel", action="append", required=True)
    p.add_argument("--limit", type=int, default=50)
    p.add_argument("--since-hours", type=int, default=24,
                   help="only videos published within this window can be flagged as a leak")
    a = p.parse_args()
    token = access_token()
    known = known_ids()
    import datetime
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=a.since_hours)
    leaks = 0
    for ch in a.channel:
        print("== channel", ch)
        playlist = "UU" + ch[2:]
        url = API + "/playlistItems?" + urllib.parse.urlencode(
            {"part": "contentDetails", "playlistId": playlist, "maxResults": a.limit})
        try:
            items = get(url, token).get("items", [])
        except Exception as exc:  # noqa: BLE001
            print("   playlist read failed:", exc)
            continue
        ids = [i["contentDetails"]["videoId"] for i in items]
        for i in range(0, len(ids), 50):
            chunk = ids[i:i + 50]
            vurl = API + "/videos?" + urllib.parse.urlencode(
                {"part": "snippet,status,contentDetails", "id": ",".join(chunk)})
            for v in get(vurl, token).get("items", []):
                sn, st = v["snippet"], v["status"]
                if st.get("privacyStatus") != "public":
                    continue
                stamp = sn.get("publishedAt") or ""
                try:
                    fresh = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00")) >= cutoff
                except ValueError:
                    fresh = False
                flag = "ok" if (v["id"] in known or not fresh) else "LEAK"
                if flag == "LEAK":
                    leaks += 1
                print("  %-4s %s %s %s %s" % (flag, v["id"], st.get("privacyStatus"),
                                              sn.get("publishedAt"), sn.get("title")[:70]))
    print("leaks (public, published in the last %dh, not in state/uploads.json): %d" % (a.since_hours, leaks))
    return 1 if leaks else 0


if __name__ == "__main__":
    sys.exit(main())
