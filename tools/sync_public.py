#!/usr/bin/env python3
"""Refresh state/public_titles.json: every video this channel has, with its title.

The ledger is what tools/check_released.py reads offline. It exists because a
published episode can be missing from state/ (published before the state rows
existed, or under a generic channel label), and a package folder being present
says nothing about whether its video is already live.

  python3 tools/sync_public.py --channel awelmarra --token /tmp/tok_aw.json
  python3 tools/sync_public.py --channel ezaytekhtar --token /downloads/.keys/tokw_yt.json

Needs WID/WSEC in the environment (source /downloads/.keys/wc.env).
"""
import argparse, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "state" / "public_titles.json"


def token(refresh):
    data = urllib.parse.urlencode({
        "client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
        "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(at, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + at})
    return json.load(urllib.request.urlopen(req))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--token", required=True)
    a = ap.parse_args()
    tok = json.load(open(a.token, encoding="utf-8"))
    at = token(tok["refresh_token"])
    ch = api(at, "channels", {"part": "contentDetails", "mine": "true"})
    uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    entries, page = [], None
    while True:
        p = {"part": "snippet,status", "playlistId": uploads, "maxResults": "50"}
        if page:
            p["pageToken"] = page
        d = api(at, "playlistItems", p)
        for it in d.get("items", []):
            s = it["snippet"]
            entries.append({"id": s["resourceId"]["videoId"], "title": s["title"],
                            "published_at": s.get("publishedAt"),
                            "privacy": None})
        page = d.get("nextPageToken")
        if not page:
            break
    # privacy per id, in batches of 50
    ids = [e["id"] for e in entries]
    priv = {}
    for i in range(0, len(ids), 50):
        d = api(at, "videos", {"part": "status", "id": ",".join(ids[i:i + 50])})
        for it in d.get("items", []):
            priv[it["id"]] = it["status"].get("privacyStatus")
    for e in entries:
        e["privacy"] = priv.get(e["id"])
    led = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {"channels": {}}
    led.setdefault("channels", {})[a.channel] = entries
    led["_note"] = ("Every video the channel has, read from its uploads playlist. Written by "
                    "tools/sync_public.py; read offline by tools/check_released.py so a build or "
                    "an upload cannot re-release something that is already out.")
    LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("%s: %d videos in the ledger (%d public)" % (
        a.channel, len(entries), sum(1 for e in entries if e["privacy"] == "public")))


if __name__ == "__main__":
    main()
