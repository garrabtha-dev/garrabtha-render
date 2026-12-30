#!/usr/bin/env python3
"""Put a staged episode live at the channel's slot with videos.update.

Why this exists. The slot run uploads private and normally lets YouTube's own
publishAt do the flip: that is exact to the second and does not depend on
GitHub's cron, which has started this repository's scheduled runs up to 15
minutes late. Two cases publishAt does not cover, and this script does:

  * a slot that started late. The slot workflow refuses to ask YouTube for a
    publish time that is already in the past, so that video sits private with
    no flip scheduled. This flips it.
  * a correction. Title and description can be rewritten with videos.update
    right up to the slot, because the video is already on the channel and only
    its privacy is waiting.

The upload step writes state/<episode>.json:

  {"episode": "ep13", "slot": "2026-12-07T14:00:00Z",
   "ids": {"16x9": "abc", "9x16": "def", "short": "ghi"}, "published_at": null}

Every call prints the state the API answers with. Nothing is reported as live
that was not read back.

Usage:
  python3 tools/go_live.py                     # every entry whose slot has passed
  python3 tools/go_live.py --episode ep13      # that entry now, whatever its slot
  python3 tools/go_live.py --dry-run           # print the plan, call nothing
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "state"


def die(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def channel_of(ep):
    """The channel an episode belongs to, and the secret prefix it uploads with.

    One flip used to mean one grant. With more than one channel in the repo the
    state file alone is not enough: flipping a ganyahziyada id with the main
    channel's token answers "not on this channel".
    """
    for name in ("content.json", "episode.json"):
        p = ROOT / "episodes" / ep / name
        if not p.exists():
            continue
        try:
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel")
        except ValueError:
            continue
        if not ch:
            continue
        cfg = ROOT / "channels" / ("%s.json" % ch)
        prefix = "YT_"
        if cfg.exists():
            prefix = json.loads(cfg.read_text(encoding="utf-8")).get("upload", {}).get("secret_prefix", "YT_")
        return ch, prefix
    return "", "YT_"


def access_token(prefix="YT_"):
    cid = os.environ.get(prefix + "CLIENT_ID")
    secret = os.environ.get(prefix + "CLIENT_SECRET")
    refresh = os.environ.get(prefix + "REFRESH_TOKEN")
    if not (cid and secret and refresh):
        die("missing %sCLIENT_ID / %sCLIENT_SECRET / %sREFRESH_TOKEN" % (prefix, prefix, prefix))
    data = urllib.parse.urlencode({
        "client_id": cid, "client_secret": secret,
        "refresh_token": refresh, "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data)
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.load(r)
    if "access_token" not in payload:
        die("token refresh returned no access_token: %s" % json.dumps(payload)[:400])
    return payload["access_token"]


def read_video(token, vid):
    url = ("https://www.googleapis.com/youtube/v3/videos"
           "?part=snippet,status&id=" + urllib.parse.quote(vid))
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        # A token that can write but not read is a known grant (403
        # insufficientPermissions). It used to raise here and kill the whole slot
        # run: on 2026-12-21 publish-video #71 and #72 both went red on aw-093,
        # which had been public since the day before. Say it and return nothing.
        print("   read refused for %s: HTTP %s %s"
              % (vid, e.code, e.read().decode("utf-8", "replace")[:160]))
        return None
    items = payload.get("items") or []
    if not items:
        return None
    it = items[0]
    st = it.get("status", {})
    return {
        "title": it.get("snippet", {}).get("title"),
        "privacy": st.get("privacyStatus"),
        "uploadStatus": st.get("uploadStatus"),
        "publishAt": st.get("publishAt"),
        "containsSyntheticMedia": st.get("containsSyntheticMedia"),
        "embeddable": st.get("embeddable"),
        "publicStatsViewable": st.get("publicStatsViewable"),
        "license": st.get("license"),
    }


def full_status(privacy, made_for_kids, synthetic=True):
    """The whole status object, not three fields of it.

    videos.update with part=status replaces the status object: anything left
    out comes back at its default. Sending only privacyStatus flipped ep14 and
    gz1 public with embeddable and publicStatsViewable quietly false, which is
    why every flip now resends the lot.
    """
    return {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": bool(made_for_kids),
        "containsSyntheticMedia": bool(synthetic),
        "embeddable": True,
        "publicStatsViewable": True,
        "license": "youtube",
    }


def wait_public(token, vid, timeout=60, interval=3):
    """Read the video back until it answers public, or the timeout runs out.

    videos.update answers 200 before videos.list shows the new state: the first
    read after a successful flip still says private for a few seconds. Treating
    that first read as the verdict is what left two of ep14's three ids private
    on 2026-12-07, so the read is retried instead.
    """
    deadline = time.time() + timeout
    last = None
    while True:
        last = read_video(token, vid)
        if last and last.get("privacy") == "public":
            return last
        if time.time() >= deadline:
            return last
        time.sleep(interval)


def put_video(token, vid, snippet, status):
    body = {"id": vid, "snippet": snippet, "status": status}
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/videos?part=snippet,status",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json; charset=UTF-8"},
        method="PUT")
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)



def declare_synthetic(token, vid, after):
    """Set containsSyntheticMedia on a video that is already live.

    The upload asks for the disclosure and videos.update resends the whole status
    object, but YouTube has answered with containsSyntheticMedia null on videos
    that flipped through publishAt. Marwan's rule (2026-12-18) is that the field
    is true on every published video, so the flip verifies it and re-sets it here
    when it came back null. Returns the value read back, or None.
    """
    status = {
        "privacyStatus": (after or {}).get("privacy") or "public",
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
        "embeddable": (after or {}).get("embeddable", True),
        "publicStatsViewable": (after or {}).get("publicStatsViewable", True),
        "license": (after or {}).get("license") or "youtube",
    }
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/videos?part=status",
        data=json.dumps({"id": vid, "status": status}).encode("utf-8"),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json; charset=UTF-8"},
        method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            json.load(r)
    except urllib.error.HTTPError as e:
        print("   synthetic: update refused HTTP %s %s"
              % (e.code, e.read().decode("utf-8", "replace")[:200]))
        return None
    back = read_video(token, vid)
    return (back or {}).get("containsSyntheticMedia")


def comments_disabled(channel):
    """True when the channel's own record says its grant cannot comment.

    gz and sakina both answer 403 to commentThreads.insert with their own correct
    token, and their channels files say so. Posting anyway only writes a red
    line in the log every slot (main, 2026-12-30: description_only).
    """
    p = ROOT / "channels" / ("%s.json" % channel)
    if not p.exists():
        return False
    d = json.loads(p.read_text(encoding="utf-8"))
    return str((d.get("upload") or {}).get("comments") or "") == "description_only"


def own_comment_count(vid, ep):
    """How many comments our channel already has on this video (None if unreadable)."""
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "list_comments.py"),
                        "--episode", ep, "--video", vid, "--limit", "3"],
                       capture_output=True, text=True)
    for line in (r.stdout or "").splitlines():
        if "comment threads returned" in line:
            try:
                return int(line.split(":")[-1].strip())
            except Exception:
                return None
    return None


def post_comment(token, vid, text):
    """Post the first comment on a video that has just gone public.

    A comment on a private video is refused with 403 forbidden (measured
    2026-12-07 on awelmarra), so this must run after the flip. Returns the
    comment id, or None with the reason printed.
    """
    body = json.dumps({"snippet": {"videoId": vid,
                                   "topLevelComment": {"snippet": {"textOriginal": text}}}}).encode()
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
        data=body, method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r).get("id")
    except urllib.error.HTTPError as e:
        print("   comment refused HTTP %s: %s" % (e.code, e.read().decode("utf-8", "replace")[:200]))
        return None


def comment_text(ep):
    """The comment built from the episode's own data, never typed by hand."""
    import subprocess
    out = subprocess.run([sys.executable, "tools/first_comment.py", "--episode", ep],
                         capture_output=True, text=True)
    return (out.stdout or "").strip()

def due(entry, now):
    slot = entry.get("slot")
    if not slot:
        return True
    try:
        when = dt.datetime.strptime(slot, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        die("state file has an unreadable slot: %r" % slot)
    return now >= when


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", help="only this episode, whatever its slot")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--state-dir", default=str(STATE_DIR))
    args = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    files = sorted(Path(args.state_dir).glob("*.json"))
    if not files:
        print("no state files under %s: nothing is waiting to go live" % args.state_dir)
        return
    tokens = {}

    did_any = False
    failed = 0
    for path in files:
        entry = json.loads(path.read_text(encoding="utf-8"))
        # state/uploads.json is the upload manifest, not an episode state file; reading
        # it as one made this step fail on "uploads channel unknown" every run
        if not isinstance(entry, dict) or "ids" not in entry:
            print("== %s is not an episode state file, skipped" % path.name)
            continue
        ep = entry.get("episode") or path.stem
        if args.episode and ep != args.episode:
            continue
        ctext = comment_text(ep)
        if entry.get("published_at"):
            print("== %s already live at %s" % (ep, entry["published_at"]))
            continue
        # A previous run flipped these and then died before writing published_at
        # (the read-back used to raise). last_flip says they are public, so record it
        # instead of flipping them again on every slot.
        last = (entry.get("last_flip") or {}).get("results") or {}
        ids_all = entry.get("ids") or {}
        if last and ids_all and all((last.get(k) or {}).get("privacy") == "public" for k in ids_all):
            if args.dry_run:
                print("== %s was already public at %s (from last_flip): nothing to flip"
                      % (ep, (entry.get("last_flip") or {}).get("at")))
                continue
            entry["published_at"] = (entry.get("last_flip") or {}).get("at")
            path.write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print("== %s was already public at %s (from last_flip): marked published, nothing to flip"
                  % (ep, entry["published_at"]))
            did_any = True
            continue
        if not args.episode and not due(entry, now):
            print("== %s not due yet (slot %s)" % (ep, entry.get("slot")))
            continue
        ch, prefix = channel_of(ep)
        if args.dry_run:
            token = ""
        else:
            if prefix not in tokens:
                tokens[prefix] = access_token(prefix)
            token = tokens[prefix]
        print("== %s channel %s (prefix %s)" % (ep, ch or "unknown", prefix))

        meta_path = ROOT / "episodes" / ep / "youtube.json"
        if not meta_path.exists():
            # A state file whose package is gone is stale bookkeeping, not a reason
            # to fail the whole slot run: on 2026-12-13 state/aw1.json pointed at an
            # episode folder that no longer exists and every scheduled publish run
            # went red because of it, while nothing was waiting to be flipped.
            print("== %s skipped: episodes/%s/youtube.json is missing (stale state file)" % (ep, ep))
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        ids = entry.get("ids") or {}
        if not ids:
            die("state/%s.json carries no ids" % ep)

        failures = []
        results = {}
        for shape, vid in ids.items():
            m = meta.get(shape)
            if not m:
                die("episodes/%s/youtube.json has no %r entry" % (ep, shape))
            snippet = {
                "title": m["title"][:100],
                # the description goes out exactly as the episode wrote it: no AI
                # wording is added here, the channel's own rule is none anywhere
                "description": (m.get("description") or "").rstrip()[:4900],
                "categoryId": str(m.get("categoryId", "22")),
            }
            if m.get("tags"):
                snippet["tags"] = m["tags"]
            status = full_status("public", m.get("madeForKids", False),
                                 m.get("synthetic", True))
            print("== %s %s %s -> public" % (ep, shape, vid))
            print("   title: %s" % snippet["title"])
            if args.dry_run:
                continue
            before = read_video(token, vid)
            if before is None:
                failures.append("%s %s: not on this channel" % (shape, vid))
                results[shape] = {"id": vid, "error": "not on this channel"}
                continue
            print("   before: %s" % json.dumps(before, ensure_ascii=False))
            # A video uploaded public at insert already carries the disclosure, and
            # every videos.update resends the whole status object - which is what
            # stripped containsSyntheticMedia on 2026-12-18. Nothing to rewrite here,
            # so leave it untouched (main's upload path, 2026-12-18).
            if before["privacy"] == "public" and before.get("containsSyntheticMedia") is True:
                print("   already public with the disclosure set, leaving it alone")
                results[shape] = {"id": vid, "privacy": "public", "synthetic": True}
                continue
            if before["privacy"] == "public":
                print("   already public, rewriting the metadata only")
                # drop publishAt so a stale schedule cannot fight the state
            try:
                put_video(token, vid, snippet, status)
            except urllib.error.HTTPError as e:
                failures.append("%s %s: update failed HTTP %s %s"
                                % (shape, vid, e.code,
                                   e.read().decode("utf-8", "replace")[:300]))
                results[shape] = {"id": vid, "error": "HTTP %s" % e.code}
                continue
            after = wait_public(token, vid, 60)
            print("   after:  %s" % json.dumps(after, ensure_ascii=False))
            results[shape] = {"id": vid, "privacy": (after or {}).get("privacy")}
            if not after or after["privacy"] != "public":
                failures.append("%s %s: still %s 60s after the update"
                                % (shape, vid, (after or {}).get("privacy")))
                continue
            if (after or {}).get("containsSyntheticMedia") is not True:
                val = declare_synthetic(token, vid, after)
                print("   synthetic: after the flip it read %r, re-set -> %r"
                      % ((after or {}).get("containsSyntheticMedia"), val))
                after["containsSyntheticMedia"] = val
                if val is not True:
                    failures.append("%s %s: containsSyntheticMedia is not true after a "
                                    "status-only update" % (shape, vid))
                    results[shape]["synthetic"] = val
                    continue
            results[shape]["synthetic"] = True
            print("   url: https://youtu.be/%s" % vid)
            # the comment belongs after the flip, and the tag must never depend on
            # somebody remembering it. Idempotent: a video that already carries our
            # comment is left alone, and a description_only channel is not asked at
            # all (main, 2026-12-30).
            if not args.dry_run and ctext and not comments_disabled(ch):
                have = own_comment_count(vid, ep)
                if have:
                    print("   comment: %s already has %d comment(s), left alone" % (vid, have))
                else:
                    cid = post_comment(token, vid, ctext)
                    if cid:
                        print("   comment: %s" % cid)
                        results[shape]["comment"] = cid
                    else:
                        print("   comment: NOT posted on %s" % vid)
            elif not args.dry_run and ctext and comments_disabled(ch):
                print("   comment: %s is description_only, nothing posted" % ch)

        if args.dry_run:
            print("== %s: dry run, nothing written" % ep)
            continue
        entry["last_flip"] = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "results": results}
        if failures:
            entry.pop("published_at", None)
        else:
            entry["published_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        path.write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if failures:
            print("== %s: NOT marked published, %d id(s) are not public yet" % (ep, len(failures)))
            for f in failures:
                print("   FAIL %s" % f)
            failed += len(failures)
        else:
            print("== %s: marked published at %s" % (ep, entry["published_at"]))
            did_any = True

    if not did_any and not failed and not args.dry_run:
        print("nothing was due")
    if failed:
        sys.stderr.write("%d id(s) did not go public: the state file records what happened\n" % failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
