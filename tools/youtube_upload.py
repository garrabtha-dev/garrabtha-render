#!/usr/bin/env python3
"""Upload one rendered video to YouTube with the channel's own OAuth token.

Standard library only. Credentials come from the environment, never from the repo:

  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN

Usage:
  python3 tools/youtube_upload.py --file out/ep2_9x16.mp4 --metadata episodes/ep2/youtube.json

The metadata file holds the title/description/tags per variant, for example:

  {
    "16x9": {"title": "...", "description": "...", "tags": ["..."], "categoryId": "22"},
    "9x16": {"title": "...", "description": "...", "tags": ["..."], "categoryId": "22", "short": true}
  }

Privacy defaults to "private". A scheduled publish needs --publish-at (RFC3339, UTC).
If the credentials are missing the script prints a skip line and exits 0, so the
workflow can run without the upload secret.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "state" / "uploads.json"
VIS_PATH = ROOT / "state" / "visibility.json"
API = "https://www.googleapis.com/youtube/v3"

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = (
    "https://www.googleapis.com/upload/youtube/v3/videos"
    "?uploadType=resumable&part=snippet,status"
)


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def access_token():
    cid = os.environ.get("YT_CLIENT_ID", "").strip()
    secret = os.environ.get("YT_CLIENT_SECRET", "").strip()
    refresh = os.environ.get("YT_REFRESH_TOKEN", "").strip()
    if not (cid and secret and refresh):
        return None
    body = urllib.parse.urlencode(
        {
            "client_id": cid,
            "client_secret": secret,
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        }
    ).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        die("token refresh failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))
    if "access_token" not in payload:
        die("token refresh returned no access_token: %s" % json.dumps(payload)[:400])
    # Google shortens this to ~7 days while the OAuth app stays in Testing.
    if "refresh_token_expires_in" in payload:
        days = payload["refresh_token_expires_in"] / 86400.0
        print("note: refresh token expires in %.1f days (app is in Testing mode)" % days)
    return payload["access_token"]


def variant_key(path):
    name = os.path.basename(path)
    if "short" in name:
        return "short"
    return "9x16" if "9x16" in name else "16x9"


def build_body(meta, args):
    snippet = {
        "title": (meta["title"] + getattr(args, "title_suffix", ""))[:100],
        "description": meta.get("description", "")[:4900],
        "categoryId": str(meta.get("categoryId", "22")),
    }
    if meta.get("tags"):
        snippet["tags"] = meta["tags"]
    if meta.get("defaultLanguage"):
        snippet["defaultLanguage"] = meta["defaultLanguage"]
    status = {
        "privacyStatus": args.privacy,
        "selfDeclaredMadeForKids": bool(meta.get("madeForKids", False)),
        # the narration is synthetic, so the platform's own disclosure field is
        # answered yes here, at upload. This is not the on-screen AI label the
        # channel refused; it is YouTube's status field.
        "containsSyntheticMedia": True,
    }
    if args.publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = args.publish_at
    return {"snippet": snippet, "status": status}


def upload(token, path, body):
    size = os.path.getsize(path)
    start = urllib.request.Request(
        UPLOAD_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(start, timeout=120) as r:
            session = r.headers.get("Location")
    except urllib.error.HTTPError as e:
        die("upload start failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))
    if not session:
        die("upload start returned no resumable session URL")

    with open(path, "rb") as fh:
        data = fh.read()
    put = urllib.request.Request(
        session,
        data=data,
        headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(put, timeout=1800) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        die("upload failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))


def set_thumbnail(token, video_id, path):
    """Attach the episode cover. Needs the channel verified for custom thumbnails."""
    if not os.path.exists(path):
        print("thumbnail skipped: no such file %s" % path)
        return False
    with open(path, "rb") as fh:
        data = fh.read()
    url = ("https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
           "?videoId=%s&uploadType=media" % urllib.parse.quote(video_id))
    req = urllib.request.Request(
        url, data=data,
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "image/png",
                 "Content-Length": str(len(data))},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return bool(json.load(r))
    except urllib.error.HTTPError as e:
        print("thumbnail failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:400]),
              file=sys.stderr)
        return False


# ---------------------------------------------------------------------------
# one episode, one video
#
# The rule this enforces: an upload for an episode that already exists on the
# channel updates the existing video instead of creating a second one. Two
# sources of truth, in order: state/uploads.json (written after every upload
# this tool makes) and a title scan of the channel's own uploads playlist.
# A title match has to survive normalization, and the variant has to match, so
# a Short never overwrites the long video of the same episode.
# ---------------------------------------------------------------------------


def norm_title(text):
    """Title as compared, not as published: drop a trailing (v2)/(re-upload 2)
    suffix that this tool itself adds, and collapse whitespace."""
    t = (text or "").strip()
    t = re.sub(r"\s*\((?:v|ver|re-?upload)\s*\d*\)\s*$", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip().casefold()


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, OSError) as e:
        print("note: state file unreadable (%s); starting a fresh one" % e)
        return {}


def declare_visibility(episode, shape, vid, publish_at):
    """Record what this id is allowed to be seen as, for tools/audit_public.py.

    A video scheduled with a publishAt is meant to go public at its slot; anything
    uploaded private with no publishAt is private-only (a master, a scratch render).
    An id that is missing from state/visibility.json and reads public is a finding, so
    every upload declares itself here.
    """
    try:
        data = json.loads(VIS_PATH.read_text(encoding="utf-8")) if VIS_PATH.exists() else {}
    except (OSError, ValueError):
        data = {}
    videos = data.setdefault("videos", {})
    videos[vid] = {
        "episode": episode,
        "shape": shape,
        "allowed": "public" if publish_at else "private",
        "note": "declared at upload %s UTC: %s" % (
            dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M"),
            ("scheduled with publishAt " + publish_at) if publish_at else "private, no publishAt"),
    }
    data.setdefault("_note", (
        "What each uploaded video is allowed to be seen as. An id missing here is "
        "undeclared: if it reads public that is a finding, not a pass. Masters and "
        "scratch renders are private-only and must never carry a publishAt."))
    VIS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = VIS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(VIS_PATH)


def read_status(token, vid):
    body = api_get(token, "/videos", {"part": "status", "id": vid})
    items = body.get("items") or []
    return items[0].get("status", {}) if items else {}


def save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    tmp.replace(STATE_PATH)


def _meter(path, method="list"):
    """Record the call so the general bucket can be attributed (tools/api_meter.py)."""
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        import api_meter
        api_meter.record(path.strip("/").split("/")[0], method, source="youtube_upload")
    except Exception:
        pass


def api_get(token, path, params):
    _meter(path)
    url = API + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # The reason, never the token: a bare "HTTP Error 403" cost two render runs
        # on 2026-12-22 (aw-083 and aw-069) because the body says quotaExceeded or
        # insufficientPermissions and the traceback did not.
        try:
            detail = e.read().decode("utf-8", "replace")[:500]
        except Exception:
            detail = ""
        sys.stderr.write("API %s %s -> HTTP %d: %s\n" % (path, params, e.code, detail))
        raise


def _known_channel_id(episode):
    """The channel's own id from its package, so the uploads playlist does not
    need /channels?mine=true (403 on the awelmarra-eg grant, 2026-12-22)."""
    try:
        d = json.loads((ROOT / "episodes" / episode / "content.json").read_text(encoding="utf-8"))
        ch = str(d.get("channel") or "")
    except Exception:
        return ""
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        from channel_state import CHANNELS
        return CHANNELS.get(ch, "")
    except Exception:
        return ""


def uploads_playlist_id(token, episode=""):
    cid = _known_channel_id(episode) if episode else ""
    if len(cid) > 2:
        # A channel's uploads playlist is its id with UC replaced by UU. Computing
        # it costs nothing and skips a call the channel grant refuses.
        return "UU" + cid[2:]
    data = api_get(token, "/channels", {"part": "contentDetails", "mine": "true"})
    items = data.get("items") or []
    if not items:
        die("channels.list mine=true returned no channel for this token")
    return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def _episode_channel(episode):
    try:
        d = json.loads((ROOT / "episodes" / episode / "content.json").read_text(encoding="utf-8"))
        return str(d.get("channel") or "")
    except Exception:
        return ""


def snapshot_rows(episode):
    """(id, title, privacy) from the day's snapshot, or None.

    The general quota is a hard ceiling (owner ruling 2026-12-22): when listing the
    channel fails on quota, the upload still goes out using the file the morning
    snapshot wrote, instead of dying before the insert.
    """
    ch = _episode_channel(episode)
    p = ROOT / "state" / "public_videos.json"
    if not ch or not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    rows = (d.get("channels") or {}).get(ch)
    if not rows:
        return None
    return [(r.get("id") or "", r.get("title") or "", r.get("privacy") or "") for r in rows]


def channel_videos(token, episode=""):
    try:
        return _channel_videos_api(token, episode)
    except urllib.error.HTTPError as e:
        rows = snapshot_rows(episode)
        if rows is not None:
            sys.stderr.write("channel list failed (%s); using state/public_videos.json "
                             "(%d row(s))\n" % (e, len(rows)))
            return rows
        raise


def _channel_videos_api(token, episode=""):
    """Every video on the channel as (id, title, privacyStatus). Costs one unit
    per fifty items for the playlist and one per fifty for the video details."""
    playlist = uploads_playlist_id(token, episode)
    ids, page = [], None
    while True:
        params = {"part": "contentDetails", "maxResults": "50", "playlistId": playlist}
        if page:
            params["pageToken"] = page
        data = api_get(token, "/playlistItems", params)
        ids.extend(i["contentDetails"]["videoId"] for i in data.get("items", []))
        page = data.get("nextPageToken")
        if not page:
            break
    out = []
    for k in range(0, len(ids), 50):
        data = api_get(token, "/videos",
                       {"part": "snippet,status", "id": ",".join(ids[k:k + 50])})
        for it in data.get("items", []):
            out.append((it["id"],
                        (it.get("snippet") or {}).get("title", ""),
                        (it.get("status") or {}).get("privacyStatus", "")))
    return out


def find_existing(token, episode, variant, title):
    """Return (video_id, how) for a video that already carries this episode's
    variant, or (None, "")."""
    state = load_state()
    key = "%s:%s" % (episode, variant)
    ent = state.get(key) or {}
    if ent.get("video_id"):
        return ent["video_id"], "state/%s" % key
    want = norm_title(title)
    if not want:
        return None, ""
    taken = {v.get("video_id") for k, v in state.items()
             if k.startswith(episode + ":") and k != key and isinstance(v, dict)}
    for vid, t, privacy in channel_videos(token, episode):
        if norm_title(t) == want and vid not in taken:
            return vid, "title match on %s (%s)" % (vid, privacy or "unknown")
    return None, ""


def update_existing(token, vid, body, publish_at):
    """Rewrite snippet and status of a video that is already on the channel.
    part=status replaces the whole status object, so every field this tool cares
    about is resent rather than left to a default."""
    status = dict(body["status"])
    status.setdefault("embeddable", True)
    status.setdefault("publicStatsViewable", True)
    status.setdefault("license", "youtube")
    # part=status replaces the whole object: a field this call leaves out comes
    # back false/null. The narration is synthetic, so the disclosure is resent on
    # every metadata update instead of depending on what the caller passed
    # (main, 2026-12-30: every video read back containsSyntheticMedia=None).
    status["containsSyntheticMedia"] = True
    if publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    payload = {"id": vid, "snippet": body["snippet"], "status": status}
    req = urllib.request.Request(
        API + "/videos?part=snippet,status",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json; charset=UTF-8"},
        method="PUT",
    )
    _meter("videos", "update")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        die("update of existing video %s failed: HTTP %s %s"
            % (vid, e.code, e.read().decode("utf-8", "replace")[:600]))



def retire_existing(token, vid, why=""):
    """Take an older cut of this episode off the schedule, without deleting it."""
    payload = {"id": vid, "status": {"privacyStatus": "private"}}
    req = urllib.request.Request(
        API + "/videos?part=status",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json; charset=UTF-8"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            st = (json.load(r).get("status") or {})
        print("retired %s: privacy=%s publishAt=%r%s"
              % (vid, st.get("privacyStatus"), st.get("publishAt") or "", (" - " + why) if why else ""))
        # visibility.json said this id was allowed to be public. It is private now,
        # and leaving the old line made the nightly audit report a leak that was
        # really a re-cut: seven such lines by 2026-12-21, and a review that cries
        # wolf every night stops being read.
        try:
            if VIS_PATH.exists():
                data = json.loads(VIS_PATH.read_text(encoding="utf-8"))
                rec = (data.get("videos") or {}).get(vid)
                if rec and rec.get("allowed") != "private":
                    rec["allowed"] = "private"
                    rec["note"] = "retired %s%s" % (
                        datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
                        (" - " + why) if why else "")
                    VIS_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")
                    print("visibility.json: %s now allowed private" % vid)
        except Exception as e:  # noqa: BLE001 - bookkeeping must not break a retire
            print("::warning::could not update visibility.json for %s: %s" % (vid, e))
        return True
    except urllib.error.HTTPError as e:
        print("::warning title=old cut not retired::%s could not be set private: HTTP %s %s"
              % (vid, e.code, e.read().decode("utf-8", "replace")[:300]))
        return False

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    p.add_argument("--metadata", required=True)
    p.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    p.add_argument("--publish-at", default="")
    p.add_argument("--thumbnail", default="", help="image to set as the video thumbnail")
    p.add_argument("--title-suffix", default="",
                   help="appended to the title at upload time only, e.g. ' (v2)' for a re-upload; "
                        "the metadata file stays clean so the suffix cannot leak into a publish")
    p.add_argument("--episode", default="",
                   help="episode id; defaults to the parent folder of --metadata")
    p.add_argument("--on-exists", default="update", choices=["update", "skip", "insert"],
                   help="what to do when this episode's video is already on the channel: "
                        "update it in place (default), skip, or insert a second one anyway")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    # A publishAt in the past is not a schedule: YouTube accepts it and publishes
    # the video immediately (aw-093, 2026-12-18 02:15Z: the slot was written as
    # 01:25Z, one hour behind because Cairo is UTC+2, and both videos went public
    # at once). Refuse it here, where the mistake is still cheap.
    if args.publish_at:
        import datetime as _dt
        try:
            _want = _dt.datetime.fromisoformat(args.publish_at.replace("Z", "+00:00"))
            if _want.tzinfo is None:
                _want = _want.replace(tzinfo=_dt.timezone.utc)
        except ValueError:
            raise SystemExit("publish_at %r is not an RFC3339 instant" % args.publish_at)
        if _want <= _dt.datetime.now(_dt.timezone.utc):
            raise SystemExit(
                "publish_at %s is in the past (now %s) - YouTube would publish at once"
                % (args.publish_at, _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))

    if not os.path.exists(args.file):
        die("no such file: " + args.file)
    with open(args.metadata, encoding="utf-8") as fh:
        meta_all = json.load(fh)
    key = variant_key(args.file)
    if key not in meta_all:
        die("metadata has no '%s' entry for %s" % (key, os.path.basename(args.file)))
    body = build_body(meta_all[key], args)
    print("variant: %s" % key)
    print("title: %s" % body["snippet"]["title"])
    print("privacy: %s publishAt: %s" % (body["status"]["privacyStatus"], body["status"].get("publishAt", "-")))
    if args.dry_run:
        print("dry run, nothing uploaded")
        return

    token = access_token()
    if token is None:
        print("skipped: YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN not set")
        return
    episode = args.episode or os.path.basename(os.path.dirname(os.path.abspath(args.metadata)))
    if args.on_exists == "insert":
        # still look the old cut up: it is not reused, but it has to be retired
        # after the new upload lands so a scheduled bad file cannot go out
        old_vid, old_how = find_existing(token, episode, key, body["snippet"]["title"])
        vid, how = None, ""
    else:
        vid, how = find_existing(token, episode, key, body["snippet"]["title"])
    if vid:
        print("episode %s variant %s already on the channel: %s" % (episode, key, vid))
        print("found by: %s" % how)
        if args.on_exists == "skip":
            print("skipped: --on-exists skip")
            return
        res = update_existing(token, vid, body, args.publish_at)
        print("updated id: %s" % vid)
        print("no new upload: the existing video was updated in place")
    else:
        res = upload(token, args.file, body)
        vid = res.get("id", "")
        print("uploaded id: %s" % vid)
        if vid and args.on_exists == "insert" and old_vid:
            retire_existing(token, old_vid, "superseded by %s (%s)" % (vid, old_how))
    if vid:
        state = load_state()
        state["%s:%s" % (episode, key)] = {
            "video_id": vid,
            "title": body["snippet"]["title"],
            "file": os.path.basename(args.file),
        }
        save_state(state)
        declare_visibility(episode, key, vid, args.publish_at)
    print("url: https://youtu.be/%s" % vid)
    if vid:
        # Assert the publishAt the API actually holds: an empty one excludes YouTube's
        # own scheduler as the reason a video changed visibility later.
        st = read_status(token, vid)
        got_pa = st.get("publishAt") or ""
        if args.publish_at and not got_pa:
            print("::error:: asked for publishAt %s, the API answers none" % args.publish_at)
            sys.exit(1)
        if not args.publish_at and got_pa:
            print("::error:: no publishAt was asked for, the API answers %s" % got_pa)
            sys.exit(1)
        print("publishAt: %s" % (got_pa or "(none)"))
    print("status: %s" % json.dumps(res.get("status", {}), ensure_ascii=False))
    if args.thumbnail and vid:
        if set_thumbnail(token, vid, args.thumbnail):
            print("thumbnail set from %s" % args.thumbnail)


if __name__ == "__main__":
    main()
