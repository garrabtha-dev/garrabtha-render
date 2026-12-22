#!/usr/bin/env python3
"""One snapshot a day of every channel's videos, so nothing else has to ask.

Owner ruling 2026-12-22: the project has 10,000 general quota units a day and the
upload path kept spending them on listing a channel it could have read from a file.
So the listing happens once here and lands in state/public_videos.json (id, title,
published date, privacy). The distinct gate and the uploader read that file.

  python3 tools/channel_snapshot.py            # print what it would write
  python3 tools/channel_snapshot.py --write    # write state/public_videos.json

A channel with no credential is recorded as unreadable and the previous rows for it
are kept: a snapshot that silently drops a channel would make the gate blind.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_distinct as cd          # noqa: E402  (token + channel ids live there)
import channel_state as cs           # noqa: E402

OUT = ROOT / "state" / "public_videos.json"
PREFIX = {"ezaytekhtar": "YT_", "awelmarra-eg": "AW_",
          "ganyahziyada": "GZ_", "sakina-egypt": "SK_"}


def rows_for(channel, token):
    cid = cd.CHANNEL_ID[channel]
    playlist = "UU" + cid[2:]
    ids, page, pages = [], None, 0
    while pages < 10:
        q = ("/playlistItems?part=contentDetails&maxResults=50&playlistId=" + playlist)
        if page:
            q += "&pageToken=" + page
        data = cd._get(cd.API + q, token)
        batch = [i["contentDetails"]["videoId"] for i in data.get("items", [])]
        ids.extend(batch)
        page = data.get("nextPageToken")
        pages += 1
        if not page or len(batch) < 50:
            break
    out = []
    for k in range(0, len(ids), 50):
        part = cd._get(cd.API + "/videos?part=snippet,status&id=" + ",".join(ids[k:k + 50]), token)
        for it in part.get("items", []):
            sn = it.get("snippet") or {}
            out.append({"id": it["id"],
                        "title": sn.get("title") or "",
                        "published": sn.get("publishedAt") or "",
                        "description": (sn.get("description") or "")[:1500],
                        "privacy": (it.get("status") or {}).get("privacyStatus") or ""})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--channel", default=None, help="only this channel")
    a = ap.parse_args()

    old = {}
    if OUT.exists():
        try:
            old = (json.loads(OUT.read_text(encoding="utf-8")).get("channels") or {})
        except Exception:
            old = {}

    data = {"read_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": "لقطة يومية لفيديوهات كل قناة. البوابات والرفع بيقروا من هنا، مش من الـAPI.",
            "channels": {}}
    failed = []
    for ch in cs.CHANNELS:
        if a.channel and ch != a.channel:
            data["channels"][ch] = old.get(ch) or []
            continue
        token = cd._token(PREFIX.get(ch, "YT_"))
        if not token:
            failed.append(ch)
            data["channels"][ch] = old.get(ch) or []
            print("%s: no credential, kept %d old row(s)" % (ch, len(data["channels"][ch])))
            continue
        try:
            rows = rows_for(ch, token)
        except Exception as e:
            failed.append(ch)
            data["channels"][ch] = old.get(ch) or []
            print("%s: read failed (%s), kept %d old row(s)" % (ch, e, len(data["channels"][ch])))
            continue
        data["channels"][ch] = rows
        # Say public and total separately: the playlist also holds private and
        # unlisted videos, and quoting its length as "public" is how the report grew
        # bigger than the channel twice (owner correction 2026-12-22: 121/66/60/7).
        pub = sum(1 for r in rows if r.get("privacy") == "public")
        print("%s: %d public of %d in the playlist" % (ch, pub, len(rows)))

    if failed:
        data["failed"] = failed
    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("wrote %s" % OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
