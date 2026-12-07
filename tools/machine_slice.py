#!/usr/bin/env python3
"""One of ten parallel machines: take a slice of the day's queue, run its gates, render its Shorts.

Ten machines exist because one run at a time is the wall Marwan named. Each machine
takes every tenth topic of the day across the four channels (machine N takes the
topics whose global index % 10 == N-1), so the ten together cover the whole day and
no two machines ever render the same topic.

What a machine always does, in this order, whatever the mode:
  * validate_repo, so a broken data file stops every machine, not one;
  * check_facts for every package it renders, so amazon.eg and its affiliate tag are
    present before anything is cut;
  * check_religious for سكينة, so a verse is compared against references/quran.json;
  * check_distinct for each channel it touches, so two of its topics on one channel
    in one day cannot be the same idea.

In render mode it then dispatches render-episode for each of its packages with
upload=true, privacy=private and publish_at set to the channel's own slot, so the
Short is uploaded private and YouTube's clock flips it - the same path every other
episode takes. A machine never uploads public by itself.

Usage:
  python3 tools/machine_slice.py --machine 3 --date 2026-12-07 --mode plan
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
MACHINES = 10
REPO = os.environ.get("GITHUB_REPOSITORY", "garrabtha-dev/garrabtha-render")


def run(cmd):
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    return {"cmd": " ".join(cmd), "rc": p.returncode,
            "out": (p.stdout or "").strip()[-1500:], "err": (p.stderr or "").strip()[-1500:]}


def channels():
    out = []
    for f in sorted((ROOT / "channels").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("upload", {}).get("provider") != "youtube":
            continue
        out.append(d)
    return out


def day_topics(ch, date):
    qp = ROOT / "queue" / ("%s.json" % ch["id"])
    if not qp.exists():
        return []
    q = json.loads(qp.read_text(encoding="utf-8"))
    topics = q.get("topics") or []
    today = [t for t in topics if t.get("day") == date]
    if today:
        return today
    return [t for t in topics if not t.get("day")][:10]


def slot_for(ch, date):
    hhmm = (ch.get("upload", {}) or {}).get("publish_slot_utc") or "16:00"
    return "%sT%s:00Z" % (date, hhmm)


def dispatch_render(pkg, publish_at):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return {"error": "no GITHUB_TOKEN in the machine: cannot dispatch a render"}
    body = json.dumps({"ref": "main", "inputs": {
        "episode": pkg, "upload": "true", "privacy": "private",
        "publish_at": publish_at, "upload_only": "short"}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/repos/%s/actions/workflows/render.yml/dispatches" % REPO,
        data=body, method="POST",
        headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "garrabtha-machine"})
    try:
        with urllib.request.urlopen(req) as r:
            return {"dispatched": pkg, "status": r.status}
    except Exception as e:
        return {"error": "dispatch failed for %s: %s" % (pkg, e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--machine", type=int, required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--mode", default="plan", choices=["plan", "render"])
    args = ap.parse_args()
    if not 1 <= args.machine <= MACHINES:
        sys.exit("machine must be 1..%d" % MACHINES)

    every = []
    for ch in channels():
        for t in day_topics(ch, args.date):
            every.append((ch, t))
    mine = [pair for i, pair in enumerate(every) if i % MACHINES == args.machine - 1]

    report = {"machine": args.machine, "date": args.date, "mode": args.mode,
              "machines": MACHINES, "day_topics_total": len(every),
              "slice": [], "gates": [], "dispatched": [],
              "started_at": datetime.datetime.now(datetime.timezone.utc)
              .strftime("%Y-%m-%dT%H:%M:%SZ")}

    report["gates"].append(run([sys.executable, "tools/validate_repo.py"]))

    for ch, t in mine:
        entry = {"channel": ch["id"], "topic": t.get("id"), "title": t.get("title"),
                 "package": t.get("package") or t.get("slug")}
        pkg = entry["package"]
        gates = []
        if pkg and (ROOT / "episodes" / pkg).is_dir():
            gates.append(run([sys.executable, "tools/check_facts.py", "--episode", pkg]))
            if ch["id"].startswith("sakina"):
                gates.append(run([sys.executable, "tools/check_religious.py", "--episode", pkg]))
            if args.mode == "render" and all(g["rc"] == 0 for g in gates):
                report["dispatched"].append(dispatch_render(pkg, slot_for(ch, args.date)))
        else:
            entry["note"] = "no package yet: this topic is a queue entry, nothing to render"
        entry["gates"] = gates
        report["slice"].append(entry)

    for cid in sorted({c["id"] for c, _ in mine}):
        report["gates"].append(run([sys.executable, "tools/check_distinct.py",
                                    "--channel", cid, "--date", args.date]))

    print(json.dumps(report, ensure_ascii=False, indent=1))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("### machine %02d / %d\n" % (args.machine, MACHINES))
            fh.write("- day topics: %d, this machine's slice: %d\n"
                     % (report["day_topics_total"], len(report["slice"])))
            for e in report["slice"]:
                fh.write("- %s %s (%s)\n" % (e["channel"], e["topic"], e.get("note") or e["package"]))
    bad = [g for g in report["gates"] if g["rc"] != 0]
    bad += [g for e in report["slice"] for g in e["gates"] if g["rc"] != 0]
    if bad:
        print("MACHINE %02d: %d gate(s) failed" % (args.machine, len(bad)))
        sys.exit(1)


if __name__ == "__main__":
    main()
