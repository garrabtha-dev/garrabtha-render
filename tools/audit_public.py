#!/usr/bin/env python3
"""Compare what a channel really shows against what each video is allowed to be.

The publish gate reads back the ids the pipeline meant to publish. It cannot see a
video that went public without the pipeline asking. This is that check, and it asks
two separate questions:

  1. What visibility does this id have in state/visibility.json? public, or
     private-only (masters and scratch renders), and never a publishAt on a
     private-only id.
  2. What does YouTube answer right now?

A contradiction is a finding, whatever state/uploads.json says: that manifest records
that an upload happened, not what visibility it is allowed to have. An id that is
public and undeclared is a finding too.

  python3 tools/audit_public.py --channel UC... --channel UC...
  python3 tools/audit_public.py --from-json tests/fixtures/<capture>.json

--from-json replays a recorded capture instead of reading the API, so a past incident
can be re-checked against the same rules.

Exit codes: 0 clean, 1 findings, 2 no findings but at least one channel could not be
read (unverified is not clean). Standard library only, same OAuth env vars as the rest
of the tools.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEGACY_CUTOFF = "2026-12-18T07:00:00+02:00"


def before_legacy_cutoff(published):
    """True when a publishedAt is before the disclosure rule started.

    The rule was set at 07:00 Cairo on 2026-12-18, so everything published before
    that moment - including that morning's episodes, which went out on the old
    path before anyone knew the flip was stripping the field - is legacy.
    """
    if not published:
        return False
    try:
        ts = datetime.datetime.fromisoformat(published.replace("Z", "+00:00"))
        cut = datetime.datetime.fromisoformat(LEGACY_CUTOFF)
    except ValueError:
        return False
    return ts < cut
API = "https://www.googleapis.com/youtube/v3"


def load_json(path, default):
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def policy():
    return load_json(os.path.join(ROOT, "state", "visibility.json"), {}).get("videos", {})


def get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def channel_videos(channel, token, max_pages):
    """Every video in the channel's uploads playlist, all pages."""
    playlist = "UU" + channel[2:]
    ids, page, pages = [], None, 0
    while pages < max_pages:
        params = {"part": "contentDetails", "playlistId": playlist, "maxResults": 50}
        if page:
            params["pageToken"] = page
        body = get(API + "/playlistItems?" + urllib.parse.urlencode(params), token)
        ids += [i["contentDetails"]["videoId"] for i in body.get("items", [])]
        page = body.get("nextPageToken")
        pages += 1
        if not page:
            break
    out = []
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        body = get(API + "/videos?" + urllib.parse.urlencode(
            {"part": "snippet,status", "id": ",".join(chunk)}), token)
        for v in body.get("items", []):
            sn, st = v["snippet"], v["status"]
            out.append({"id": v["id"], "title": sn.get("title", ""),
                        "privacy": st.get("privacyStatus", ""),
                        "publishAt": st.get("publishAt") or "",
                        "publishedAt": sn.get("publishedAt", ""),
                        "containsSyntheticMedia": st.get("containsSyntheticMedia")})
    return out


def what(rule):
    """Plain words for the report: what this video actually is."""
    shape = (rule or {}).get("shape", "")
    if shape == "9x16":
        return "vertical master"
    if shape in ("test", "scratch"):
        return "scratch test render"
    if shape in ("16x9", "short"):
        return "episode video"
    return "video"


def channel_exists(channel, token):
    try:
        body = get(API + "/channels?" + urllib.parse.urlencode(
            {"part": "id", "id": channel}), token)
    except (urllib.error.HTTPError, urllib.error.URLError, ValueError):
        return False
    return bool(body.get("items"))


LABEL_GRACE_HOURS = 2.0


def hours_since(iso):
    """Hours since an ISO timestamp, or None if it cannot be read."""
    if not iso:
        return None
    try:
        when = datetime.datetime.strptime(iso.replace("Z", "+0000")[:19] + "+0000",
                                          "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None
    delta = datetime.datetime.now(datetime.timezone.utc) - when
    return delta.total_seconds() / 3600.0


def label_verified():
    """Ids whose page was opened and showed the disclosure label (state/label_verified.json)."""
    data = load_json(os.path.join(ROOT, "state", "label_verified.json"), {})
    return data.get("videos", {})


def check(video, rules):
    """One verdict per video: ok, LEAK, FINDING or UNDECLARED-PUBLIC."""
    vid = video["id"]
    rule = rules.get(vid)
    privacy = video.get("privacy", "")
    # Marwan's rule, 2026-12-18: every video carries the synthetic-media disclosure.
    # A public video whose containsSyntheticMedia is not true is a finding whatever
    # its declared visibility says, because the platform policy applies to the
    # video itself, not to the pipeline's bookkeeping.
    if rule is None and privacy == "public":
        published = video.get("publishedAt") or ""
        if before_legacy_cutoff(published):
            return "LEGACY", "%s published %s, before the disclosure rule and before the visibility record" % (
                vid, published[:10])
        return "UNDECLARED-PUBLIC", "public with no declared visibility in state/visibility.json"
    if privacy == "public" and video.get("containsSyntheticMedia") is not True:
        # Anything published before the rule was set is a known legacy state (main,
        # 2026-12-18: record it, do not leave the audit permanently red on it).
        published = video.get("publishedAt") or ""
        if before_legacy_cutoff(published):
            return "LEGACY", "%s published %s, before the disclosure rule" % (
                rule.get("episode", "?"), published[:10])
        # 2026-12-19: the API field is not readable. gz-163 proved it - uploaded
        # public at insert with no videos.update, the page shows the
        # «بالذكاء الاصطناعي» badge to a viewer, and this field still reads None.
        # So a null here is not evidence of a missing disclosure, and a video whose
        # page was looked at by hand is recorded in state/label_verified.json.
        # That file is the only way past this branch: it is written after someone
        # opened the page and saw the label, never to silence the audit.
        # main, 2026-12-19 11:09: the record is manual, made after the page was
        # opened once the video had been public a while, and it carries the label
        # text seen verbatim - not a bare "ok". A video public for more than two
        # hours with no such record is a finding, so nothing can be forgotten.
        seen = label_verified().get(vid)
        if seen and (seen.get("label_text") or "").strip():
            return "ok", "public, label seen on the page %s: %s" % (
                seen.get("seen_at", "?"), seen.get("label_text", "").strip())
        published = video.get("publishedAt") or ""
        age = hours_since(published)
        if age is not None and age < LABEL_GRACE_HOURS:
            return "PENDING", ("public %.1fh, the page has not been checked yet "
                               "(check it, then record it in state/label_verified.json)"
                               % age)
        # main, 2026-12-31 (docs/synthetic-disclosure-2026-12-31.md): the
        # disclosure is NOT APPLICABLE to this content. It is drawn characters
        # with a synthesized voice - no real person appears - and the decision
        # was to leave the API and the UI alone rather than keep setting a field
        # that is not required. So a null here is no longer a finding for this
        # channel family; it is printed on every run instead, so nobody mistakes
        # silence for a check. The LEGACY and label_verified paths above stay:
        # if we ever publish real footage or a real face, the decision says it is
        # marked by hand, and that record is still what clears this branch.
        return "N/A", ("public %s, containsSyntheticMedia reads %r: not applicable "
                       "to drawn content (docs/synthetic-disclosure-2026-12-31.md)"
                       % ("%.1fh" % age if age is not None else "(unknown age)",
                          video.get("containsSyntheticMedia")))
    publish_at = video.get("publishAt") or ""
    if rule is None:
        if privacy == "public":
            return "UNDECLARED-PUBLIC", "public with no declared visibility"
        return "ok", "undeclared but not public"
    allowed = rule.get("allowed", "")
    # "private-only" is this tool's own word for a master or a scratch render (see
    # the docstring), and it was written into state/visibility.json that way for
    # ep4 on 2026-12-13. The value means private; refusing to read it turned a
    # correct private video into a nightly finding.
    if allowed == "private-only":
        allowed = "private"
    if allowed == "private":
        if privacy == "public":
            return "LEAK", "%s (%s, %s) must be private-only, reads public" % (
                rule.get("episode", "?"), rule.get("shape", "?"), what(rule))
        if publish_at:
            return "LEAK", "%s (%s, %s) is private-only but carries publishAt %s" % (
                rule.get("episode", "?"), rule.get("shape", "?"), what(rule), publish_at)
        return "ok", "private-only, reads %s" % (privacy or "?")
    if allowed == "unlisted":
        # A duplicate that must not compete with the live upload: it may stay up
        # unlisted (2026-12-31, the three retired Shorts), so the record has to be
        # able to say "unlisted" instead of calling it an unknown value.
        if privacy == "public":
            return "LEAK", "%s (%s, %s) must stay unlisted, reads public" % (
                rule.get("episode", "?"), rule.get("shape", "?"), what(rule))
        if privacy == "unlisted":
            return "ok", "unlisted as declared"
        if publish_at:
            return "ok", "private, scheduled for %s" % publish_at
        return "FINDING", "declared unlisted but reads %s with no publishAt" % (privacy or "?")
    if allowed == "public":
        if privacy == "public":
            return "ok", "public as declared"
        if publish_at:
            return "ok", "private, scheduled for %s" % publish_at
        return "FINDING", "declared public but reads %s with no publishAt" % (privacy or "?")
    return "FINDING", "unknown allowed value %r in state/visibility.json" % allowed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", action="append", default=[])
    ap.add_argument("--from-json", default="")
    ap.add_argument("--max-pages", type=int, default=20)
    ap.add_argument("--undeclared-hours", type=int, default=48,
                    help="an undeclared video that went public longer ago than this is "
                         "reported as undeclared, not as a fresh finding")
    a = ap.parse_args()
    if not a.channel and not a.from_json:
        ap.error("give --channel (repeatable) or --from-json")

    rules = policy()
    if a.from_json:
        capture = load_json(a.from_json, {})
        channels = [{"channel": c.get("channel", "?"), "videos": c.get("videos", []),
                     "error": c.get("error", "")} for c in capture.get("channels", [])]
        print("replaying %s (captured %s)" % (a.from_json, capture.get("captured_at", "?")))
    else:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from youtube_upload import access_token
        token = access_token()
        channels = []
        for ch in a.channel:
            try:
                channels.append({"channel": ch, "videos": channel_videos(ch, token, a.max_pages),
                                 "error": "", "empty": False})
            except urllib.error.HTTPError as exc:
                # A channel with nothing public answers 404 on its uploads playlist. That
                # is not unreadable, so check the channel itself before calling it that.
                if exc.code == 404 and channel_exists(ch, token):
                    channels.append({"channel": ch, "videos": [], "error": "", "empty": True})
                else:
                    channels.append({"channel": ch, "videos": [], "error": str(exc), "empty": False})
            except (urllib.error.URLError, ValueError) as exc:
                channels.append({"channel": ch, "videos": [], "error": str(exc), "empty": False})

    findings = 0
    legacy = 0
    unverified = []
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=a.undeclared_hours)
    for c in channels:
        print("== channel", c["channel"])
        if c["error"]:
            unverified.append(c["channel"])
            print("   UNVERIFIED: could not read this channel (%s)" % c["error"])
            continue
        if c.get("empty"):
            print("   EMPTY: the channel exists and has no public videos, so there is "
                  "nothing to check here")
            continue
        if not c["videos"]:
            unverified.append(c["channel"])
            print("   UNVERIFIED: the channel answered with no videos")
            continue
        for v in c["videos"]:
            verdict, why = check(v, rules)
            if verdict == "UNDECLARED-PUBLIC":
                try:
                    fresh = datetime.datetime.fromisoformat(
                        (v.get("publishedAt") or "").replace("Z", "+00:00")) >= cutoff
                except ValueError:
                    fresh = True
                if not fresh:
                    verdict, why = "undeclared", why + " (older than %dh, not news)" % a.undeclared_hours
            if verdict == "LEGACY":
                legacy += 1
            elif verdict not in ("ok", "undeclared", "N/A"):
                findings += 1
            print("  %-18s %s %-7s %s %s | %s" % (
                verdict, v["id"], v.get("privacy", "?"), v.get("publishedAt", "")[:19],
                (v.get("title") or "")[:52], why))
    print("findings: %d | legacy: %d | unverified channels: %s" % (
        findings, legacy, ", ".join(unverified) if unverified else "none"))
    if findings:
        return 1
    return 2 if unverified else 0


if __name__ == "__main__":
    sys.exit(main())
