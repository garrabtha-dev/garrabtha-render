#!/usr/bin/env python3
"""Match the queue against what each channel actually published.

The queue drifted from the channels: gz carried 32 rows marked published while
the channel had 54 public videos (2026-12-19). Every choice made from a stale
queue repeats a subject the channel already did, and the subject gate refuses it
after the work is done. This is the other direction: the channel is the source of
truth, and the queue is corrected to it.

  * every public video is pulled from the API (id, title, publishedAt, shape)
  * a video is attributed to an episode through state/uploads.json, which is
    written from the upload's own read-back, so an id there is a real video
  * a queue row with that episode id is marked published and carries the ids
  * every video the queue does not know about, and every row marked published
    with no video behind it, is printed

  python3 tools/reconcile_queue.py            # report only
  python3 tools/reconcile_queue.py --apply    # write the matches into the queues
"""
import argparse, datetime as dt, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CAIRO = ZoneInfo("Africa/Cairo")
CHANNELS = [
    ("ezaytekhtar", "queue/ezaytekhtar.json", "/downloads/.keys/tokw_yt.json", "UCdu9fVNfhWCRkqsBrBGvefg"),
    ("awelmarra-eg", "queue/awelmarra-eg.json", "/tmp/tok_aw.json", "UCXm8vdv9eljhySa9HjHPaOQ"),
    ("ganyahziyada", "queue/ganyahziyada.json", "/downloads/.keys/tokw_gz.json", "UCUyFKrHzfTXHlo7dj-HFqjw"),
    ("sakina-egypt", "queue/sakina-egypt.json", "/tmp/sk_token.json", "UCxC-3g835bzMyIvTZ5Ba-Ag"),
]


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(t, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + t})))


def norm(s):
    s = re.sub(r"[^\w\s\u0600-\u06FF]", " ", str(s or "").lower())
    return [w for w in s.split() if len(w) > 1]


def same_title(a, b):
    A, B = set(norm(a)), set(norm(b))
    if not A or not B:
        return False
    if " ".join(norm(a)) == " ".join(norm(b)):
        return True
    return len(A & B) / max(len(A), len(B)) >= 0.75


def videos(t, cid):
    ids, nxt = [], None
    while True:
        p = {"part": "contentDetails", "maxResults": 50, "playlistId": "UU" + cid[2:]}
        if nxt:
            p["pageToken"] = nxt
        r = api(t, "playlistItems", p)
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        nxt = r.get("nextPageToken")
        if not nxt:
            break
    out = []
    for i in range(0, len(ids), 50):
        for x in api(t, "videos", {"part": "snippet,status", "id": ",".join(ids[i:i + 50])})["items"]:
            when = dt.datetime.fromisoformat(x["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(CAIRO)
            out.append({"id": x["id"], "title": x["snippet"]["title"], "when": when,
                        "privacy": x["status"]["privacyStatus"]})
    out.sort(key=lambda v: v["when"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    uploads = json.loads((ROOT / "state" / "uploads.json").read_text(encoding="utf-8"))
    ep_ids = {}
    for key, rec in uploads.items():
        ep = str(key).split(":")[0]
        vid = (rec or {}).get("video_id")
        if vid:
            ep_ids.setdefault(ep, set()).add(vid)
    vis_path = ROOT / "state" / "visibility.json"
    if vis_path.exists():
        vis = json.loads(vis_path.read_text(encoding="utf-8"))
        for vid, rec in (vis.get("videos") or vis).items():
            ep = (rec or {}).get("episode")
            if ep and vid:
                ep_ids.setdefault(str(ep), set()).add(vid)
    report = {"at": dt.datetime.now(CAIRO).isoformat(timespec="seconds"), "channels": {}}
    for channel, qpath, tokfile, cid in CHANNELS:
        t = token(json.loads(Path(tokfile).read_text(encoding="utf-8"))["refresh_token"])
        vids = [v for v in videos(t, cid) if v["privacy"] == "public"]
        by_id = {v["id"]: v for v in vids}
        qfile = ROOT / qpath
        q = json.loads(qfile.read_text(encoding="utf-8"))
        topics = q.get("topics") or []
        marked = [x for x in topics if x.get("status") == "published"]
        def ep_of(topic):
            pkg = str(topic.get("package") or "").strip()
            return pkg.rstrip("/").split("/")[-1] if pkg else str(topic.get("id") or "")
        matched_eps, unknown_videos = set(), []
        for v in vids:
            ep = next((e for e, ids in ep_ids.items() if v["id"] in ids), None)
            if ep and any(ep_of(x) == ep for x in topics):
                matched_eps.add(ep)
                continue
            hit = next((x for x in topics if same_title(x.get("title"), v["title"])), None)
            if hit is not None:
                hit["_by_title"] = v["id"]
                matched_eps.add(ep_of(hit))
            else:
                unknown_videos.append(v)
        stale = [x for x in marked if not (ep_ids.get(ep_of(x), set()) & set(by_id))]
        changed = 0
        if a.apply:
            for x in topics:
                ids = sorted(ep_ids.get(ep_of(x), set()) & set(by_id))
                if not ids and x.get("_by_title") in by_id:
                    ids = [x["_by_title"]]
                if ids:
                    x["video_ids"] = ids
                    x.pop("_by_title", None)
                    if x.get("status") != "published":
                        x["status"] = "published"
                        changed += 1
            qfile.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        report["channels"][channel] = {
            "queue_rows": len(topics),
            "queue_marked_published": len(marked),
            "channel_public_videos": len(vids),
            "matched_episodes": len(matched_eps),
            "queue_rows_marked_with_no_video": len(stale),
            "channel_videos_the_queue_does_not_know": len(unknown_videos),
            "marked_now": changed,
            "unknown_sample": [(v["id"], v["when"].strftime("%m-%d %H:%M"), v["title"][:52]) for v in unknown_videos[-8:]],
            "stale_sample": [(x.get("id"), x.get("title", "")[:52]) for x in stale[:8]],
        }
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
