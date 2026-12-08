#!/usr/bin/env python3
"""The religious-accuracy gate for «سكينة». Nothing publishes without passing it.

Marwan's rule (2026-12-06, restated 2026-12-07: "طب فعلها"): the channel stays
empty until a real review exists, and any line we are not sure of is cut, not
guessed. This is that review, as a gate in front of the render.

What it checks, and what it refuses:

  * Quran. Every quote carries `surah`, `ayah` and `text` exactly as written in
    the mushaf, plus `source` naming the text it was copied from. A quote that
    is a paraphrase, or whose text does not match the stored reference, fails.
    The reference file (references/quran.json) holds the verses this package
    actually uses, entered from a written source, never from memory.
  * Hadith. Every hadith carries `source` (collection + number), `grade`
    (sahih/hasan) and `graded_by`. Ungraded, weak, da'if or unattributed hadith
    fails. A hadith quoted without a number fails.
  * Seerah and history. Every date carries `event`, `hijri` or `celebration`,
    and `source`. A date with no source fails.
  * Anything the package marks `unsure: true` fails, because the rule is cut it,
    not guess it.

The package stores its evidence in episodes/<ep>/religious.json; this gate reads
it and writes episodes/<ep>/religious_review.json with the verdict and the exact
lines that were cut, so the record of what was removed travels with the package.

Usage:
  python3 tools/check_religious.py --episode sk1
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REF = ROOT / "references" / "quran.json"
ALLOWED_GRADES = {"sahih", "hasan"}


def fail(msg, cut):
    sys.stderr.write("RELIGIOUS: " + msg + "\n")
    if cut:
        sys.stderr.write("RELIGIOUS: cut lines: %s\n" % json.dumps(cut, ensure_ascii=False))
    raise SystemExit(1)


CREDIT_SOURCE = "tanzil project"
CREDIT_LINK = "tanzil.net"
CREDIT_URL = "https://tanzil.net/docs/Text_License"


def check_credit(pkg, data):
    """Tanzil's text license, as the page states it (read 2026-12-08).

    Two things are required of anything that uses the text: the source (Tanzil
    Project) is clearly indicated, and a link is made to tanzil.net. The text
    itself may not be changed, and the copyright notice is reproduced where a
    substantial portion is carried. A description that says "مصحف Tanzil" with
    no link does not meet it, which is how sk1 shipped.
    """
    if not (data.get("quran") or []):
        return []
    yt = pkg / "youtube.json"
    if not yt.exists():
        return ["the package quotes Quran but has no youtube.json to check"]
    bad = []
    for variant, meta in json.loads(yt.read_text(encoding="utf-8")).items():
        if not isinstance(meta, dict) or "description" not in meta:
            continue
        desc = meta["description"].lower()
        if CREDIT_SOURCE not in desc or CREDIT_LINK not in desc:
            bad.append("%s: the description must name Tanzil Project and link tanzil.net (%s)"
                       % (variant, CREDIT_URL))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode
    rp = pkg / "religious.json"
    if not rp.exists():
        fail("%s has no religious.json: a سكينة package must carry its sources" % args.episode, [])
    data = json.loads(rp.read_text(encoding="utf-8"))

    refs = {}
    if REF.exists():
        for v in json.loads(REF.read_text(encoding="utf-8")).get("verses", []):
            refs["%s:%s" % (v["surah"], v["ayah"])] = v["text"]

    cut = []
    for q in data.get("quran") or []:
        key = "%s:%s" % (q.get("surah"), q.get("ayah"))
        if not q.get("surah") or not q.get("ayah") or not q.get("text"):
            cut.append({"line": q.get("line"), "why": "incomplete Quran reference"})
            continue
        if key not in refs:
            cut.append({"line": q.get("line"), "why": "verse %s is not in references/quran.json" % key})
            continue
        if q["text"].strip() != refs[key].strip():
            cut.append({"line": q.get("line"), "why": "text of %s does not match the stored verse" % key})
        if not q.get("source"):
            cut.append({"line": q.get("line"), "why": "no source recorded for %s" % key})

    for h in data.get("hadith") or []:
        if not h.get("source") or not h.get("number"):
            cut.append({"line": h.get("line"), "why": "hadith without collection and number"})
            continue
        grade = (h.get("grade") or "").lower()
        if grade not in ALLOWED_GRADES:
            cut.append({"line": h.get("line"), "why": "grade %r does not ship" % (h.get("grade") or "none")})
        if not h.get("graded_by"):
            cut.append({"line": h.get("line"), "why": "hadith %s has no grader named" % h.get("source")})

    for d in data.get("dates") or []:
        if not d.get("event") or not d.get("source"):
            cut.append({"line": d.get("line"), "why": "date without a source"})

    for item in data.get("lines") or []:
        if item.get("unsure"):
            cut.append({"line": item.get("line"), "why": "marked unsure: cut, never guessed"})

    cut += [{"line": None, "why": w} for w in check_credit(pkg, data)]

    review = {"episode": args.episode, "passed": not cut, "cut": cut,
              "counts": {"quran": len(data.get("quran") or []),
                         "hadith": len(data.get("hadith") or []),
                         "dates": len(data.get("dates") or [])}}
    (pkg / "religious_review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if cut:
        fail("%d line(s) failed the review: the package does not publish" % len(cut), cut)
    print("religious ok: %d Quran, %d hadith, %d dates, 0 cut"
          % (review["counts"]["quran"], review["counts"]["hadith"], review["counts"]["dates"]))


if __name__ == "__main__":
    main()
