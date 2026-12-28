#!/usr/bin/env python3
"""Post the affiliate comment when a video actually goes public, not at upload.

The render posts its comment a minute after the upload, while the video is still
private and scheduled, and YouTube answers 403 "forbidden" to that - with the
channel's own correct token. aw-009 was refused at 06:32Z with the AW_ grant that
posted fine on a public video at 07:40Z (main, 2026-12-28: "صلّح البارسر نفسه" was
about the number matcher; this is the comment path).

So: a video's comment goes up after its slot, from a run that checks the video is
public first. This tool does one pass:

  python3 tools/comment_after_publish.py --within-minutes 120
  python3 tools/comment_after_publish.py --episode aw-009 --dry-run

It reads state/<ep>.json (ids and slot), asks the API for each id's privacy, and
posts the episode's comment on the ids that are public and carry no comment of our
own yet. It never posts on a private video, and it never retries a refused one.
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import yt_comment  # noqa: E402


def state_files():
    for f in sorted((ROOT / "state").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("ids") and d.get("slot"):
            yield f, d


def privacy_of(video_id, channel):
    """Read one video's privacy with its channel's grant."""
    prefix = yt_comment.use_channel_secrets(channel)
    tok = yt_comment.access_token()
    if not tok:
        return None, "no token for %s" % prefix
    import urllib.parse
    import urllib.request
    url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(
        {"part": "status", "id": video_id})
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
    except Exception as e:
        return None, str(e)
    for it in body.get("items", []):
        return it["status"]["privacyStatus"], it["status"].get("publishAt")
    return None, "not found"


def own_comment_count(video_id, episode):
    """How many comments our own channel has on the video (0 when it cannot read)."""
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "list_comments.py"),
                        "--episode", episode, "--video", video_id, "--limit", "3"],
                       capture_output=True, text=True)
    out = r.stdout
    if "comment threads returned" not in out:
        return None
    for line in out.splitlines():
        if "comment threads returned" in line:
            try:
                return int(line.split(":")[-1].strip())
            except Exception:
                return None
    return None


def description_only(channel):
    """True when the channel's own record says its grant cannot comment."""
    f = ROOT / "channels" / ("%s.json" % channel)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return False
    return str((d.get("upload") or {}).get("comments") or "") == "description_only"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="", help="one episode; empty = every episode whose slot just passed")
    ap.add_argument("--within-minutes", type=int, default=120)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    done, skipped, failed = [], [], []

    for f, d in state_files():
        ep = d.get("episode") or f.stem
        if a.episode and ep != a.episode:
            continue
        slot = dt.datetime.fromisoformat(d["slot"].replace("Z", "+00:00"))
        if not a.episode:
            age = (now - slot).total_seconds() / 60.0
            if not (-5 <= age <= a.within_minutes):
                continue
        channel = yt_comment.channel_of(ep)
        text = subprocess.run([sys.executable, str(ROOT / "tools" / "first_comment.py"),
                               "--episode", ep], capture_output=True, text=True).stdout.strip()
        if not text:
            failed.append((ep, "no comment text"))
            continue
        for shape, vid in (d.get("ids") or {}).items():
            priv, why = privacy_of(vid, channel)
            if priv != "public":
                skipped.append((ep, shape, vid, "privacy=%s %s" % (priv, why or "")))
                continue
            have = own_comment_count(vid, ep)
            if have:
                skipped.append((ep, shape, vid, "%d comment(s) already" % have))
                continue
            if a.dry_run:
                print("would comment on %s %s %s (%s)" % (ep, shape, vid, channel))
                continue
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "yt_comment.py"),
                                "--video", vid, "--text", text, "--episode", ep],
                               capture_output=True, text=True)
            if r.returncode == 0:
                done.append((ep, shape, vid))
                print("commented on %s %s %s" % (ep, shape, vid))
            elif description_only(channel):
                # gz's grant cannot create comments at all (403 on a public video,
                # 2026-12-28). Its link lives in the description, so a refusal there
                # is the expected answer, not a failure that should redden the cron
                # every half hour.
                skipped.append((ep, shape, vid, "channel is description-only"))
                print("description-only channel, no comment: %s %s %s" % (ep, shape, vid))
            else:
                failed.append((ep, "%s %s: %s" % (shape, vid, (r.stderr or "").strip()[-200:])))
                print("::warning::comment refused on %s %s %s" % (ep, shape, vid))

    print("\nposted %d, skipped %d, refused %d" % (len(done), len(skipped), len(failed)))
    for s in skipped:
        print("   skip %s %s %s (%s)" % s)
    for s in failed:
        print("   FAIL %s %s" % s)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
