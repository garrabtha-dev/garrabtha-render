#!/usr/bin/env python3
"""Top and bottom videos by views, across the four channels, with their covers.

Marawan asked (2026-12-23) to see the covers of the four most-watched and four
least-watched videos with their view counts, to judge whether the cover is what
decides everything. This tool only collects: no ranking opinion, no analysis.

Views are the per-video statistics.viewCount read in the same pass as the list,
never a cached channel aggregate.

  python3 tools/cover_board.py                 # writes state/cover_board.json
  python3 tools/cover_board.py --top 4 --bottom 4 --out state/cover_board.json
"""
import argparse, datetime as dt, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token  # noqa: E402
from channel_numbers import CHANNELS, channel_token, get  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def uploads_playlist(channel_id, token):
    url = "%s/channels?part=contentDetails&id=%s" % (API, channel_id)
    d = get(url, token)
    items = d.get("items") or []
    if not items:
        return None
    return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def playlist_ids(playlist, token, limit=500):
    ids, page = [], None
    while len(ids) < limit:
        url = "%s/playlistItems?part=contentDetails&maxResults=50&playlistId=%s" % (API, playlist)
        if page:
            url += "&pageToken=" + urllib.parse.quote(page)
        d = get(url, token)
        for it in d.get("items", []):
            ids.append(it["contentDetails"]["videoId"])
        page = d.get("nextPageToken")
        if not page:
            break
    return ids


def video_stats(ids, token):
    out = []
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        url = "%s/videos?part=snippet,statistics,status&id=%s" % (API, ",".join(chunk))
        d = get(url, token)
        for v in d.get("items", []):
            st = v.get("statistics") or {}
            out.append({
                "id": v["id"],
                "title": (v.get("snippet") or {}).get("title", ""),
                "published": (v.get("snippet") or {}).get("publishedAt", ""),
                "privacy": (v.get("status") or {}).get("privacyStatus", ""),
                "views": int(st.get("viewCount", 0)),
                "likes": int(st.get("likeCount", 0)) if st.get("likeCount") else 0,
                "comments": int(st.get("commentCount", 0)) if st.get("commentCount") else 0,
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=4)
    ap.add_argument("--bottom", type=int, default=4)
    ap.add_argument("--out", default="state/cover_board.json")
    a = ap.parse_args()

    rows, gaps = [], []
    for name, channel_id, prefix in CHANNELS:
        token, why = channel_token(prefix)
        if not token:
            gaps.append({name: why})
            continue
        pl = uploads_playlist(channel_id, token)
        if not pl:
            gaps.append({name: "no uploads playlist"})
            continue
        ids = playlist_ids(pl, token)
        for v in video_stats(ids, token):
            v["channel"] = name
            rows.append(v)

    public = [r for r in rows if r.get("privacy") == "public"]
    by_views = sorted(public, key=lambda r: r["views"], reverse=True)
    board = {
        "read_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "counts": {"videos": len(rows), "public": len(public)},
        "gaps": gaps,
        "top": by_views[:a.top],
        "bottom": by_views[-a.bottom:][::-1] if by_views else [],
    }
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(board, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("videos %d (public %d), gaps %d" % (len(rows), len(public), len(gaps)))
    for label in ("top", "bottom"):
        for r in board[label]:
            print("%-5s %-13s %7d views  %s  %s" % (label, r["channel"], r["views"], r["id"], r["title"][:60]))


if __name__ == "__main__":
    main()
