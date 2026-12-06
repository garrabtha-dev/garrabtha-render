#!/usr/bin/env python3
"""Publish a rendered master as a GitHub Release asset on a public repo.

A private repo's release assets need a token to download (an anonymous GET
returns 404), so masters go to a public repo's release to give the publisher a
plain https link any browser can fetch. Standard library only.

  python3 tools/publish_master.py --file out/ep10_16x9.mp4 --tag ep10 \
      --repo garrabtha-dev/garrabtha-site --name ep10_16x9.mp4

Prints the browser_download_url on success. Credentials: MEDIA_TOKEN, or
GITHUB_TOKEN / GH_TOKEN.
"""
import argparse
import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"


def token():
    for k in ("MEDIA_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        v = os.environ.get(k, "").strip()
        if v:
            return v
    raise SystemExit("no token in MEDIA_TOKEN / GITHUB_TOKEN / GH_TOKEN")


def call(method, path, tok, payload=None, raw=None, ctype="application/json"):
    url = path if path.startswith("http") else API + path
    data = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "token " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", ctype)
    req.add_header("User-Agent", "garrabtha-publish")
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"raw": body[:400]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--repo", default="garrabtha-dev/garrabtha-site")
    ap.add_argument("--name", default="")
    args = ap.parse_args()

    path = os.path.abspath(args.file)
    if not os.path.exists(path):
        raise SystemExit("missing file: %s" % path)
    name = args.name or os.path.basename(path)
    size = os.path.getsize(path)
    tok = token()

    st, rel = call("GET", "/repos/%s/releases/tags/%s" % (args.repo, args.tag), tok)
    if st != 200:
        st, rel = call("POST", "/repos/%s/releases" % args.repo, tok,
                       {"tag_name": args.tag, "name": args.tag, "prerelease": True})
        if st not in (200, 201):
            raise SystemExit("release create failed: %s %s" % (st, rel))
    release_id = rel["id"]
    upload = "https://uploads.github.com/repos/%s/releases/%d/assets" % (args.repo, release_id)

    for a in rel.get("assets", []):
        if a.get("name") == name:
            call("DELETE", "/repos/%s/releases/assets/%d" % (args.repo, a["id"]), tok)

    with open(path, "rb") as fh:
        blob = fh.read()
    st, asset = call("POST", upload + "?name=" + urllib.parse.quote(name), tok,
                     raw=blob, ctype="application/octet-stream")
    if st not in (200, 201):
        raise SystemExit("asset upload failed: %s %s" % (st, asset))
    print("asset %s %.1f MB" % (name, size / 1e6))
    print(asset["browser_download_url"])


if __name__ == "__main__":
    main()
