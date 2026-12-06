#!/usr/bin/env python3
"""Generate script_draft.md from the lines and the data - never by hand.

The draft is a view, not a source. It is built from narration.json (the words,
with numbers as field references), listings.json (every price and where it came
from), cards.json (the chart cards) and notes.md (the prose research that has no
numbers in it). The file says at the top that it is generated and from what,
because a file that looks editable is a file that gets edited.

  python3 tools/gen_script.py --episode ep11          # write the draft
  python3 tools/gen_script.py --episode ep11 --check   # fail if it is out of date
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expand_lines import expand, load as load_lines  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def build(slug, pkg):
    narration, listings = load_lines(pkg)
    content = json.loads((pkg / "content.json").read_text(encoding="utf-8")) if (pkg / "content.json").exists() else {}
    cards = {}
    if (pkg / "cards.json").exists():
        cards = json.loads((pkg / "cards.json").read_text(encoding="utf-8"))
    listing_meta = {}
    if (pkg / "listings.json").exists():
        listing_meta = json.loads((pkg / "listings.json").read_text(encoding="utf-8"))
    card_by_id = {c["id"]: c for c in listing_meta.get("cards", [])}

    L = []
    L.append("# %s — السكريبت المنطوق" % slug.upper())
    L.append("")
    L.append("> **الملف ده متولّد، مش مكتوب بإيد. أي تعديل فيه بيتمسح وأي اختلاف فيه بيفشل البناء.**")
    L.append(">")
    L.append("> المصدر: `episodes/%s/narration.json` (السطور + facts)، و`listings.json` (الأسعار)، "
             "و`cards.json` (شرائح البيان)، و`notes.md` (الملاحظات اللي مفيهاش أرقام)." % slug)
    L.append(">")
    L.append("> الأرقام مش مكتوبة في السطور: كل سعر أو وات أو موديل مرجع لحقل، وبيتوسع بالكلمة اللي "
             "الناطق بيقولها عبر `tools/arabic_numbers.py`. عشان كده السطر والرقم مش ممكن يختلفوا.")
    L.append(">")
    L.append("> للتحديث: `python3 tools/gen_script.py --episode %s`" % slug)
    L.append("")
    stamp = cards.get("read_at") or listing_meta.get("read_at")
    footer = cards.get("footer") or listing_meta.get("footer")
    if stamp:
        L.append("وقت القراءة: %s" % stamp)
    if footer:
        L.append("")
        L.append("الطابع على الشرائح: %s" % footer)
    L.append("")

    groups = listing_meta.get("groups")
    if groups:
        for g in groups:
            L.append("## %s" % g.get("title", ""))
            L.append("")
            rows = []
            for i, cid in enumerate(g.get("cards", []), 1):
                c = card_by_id.get(cid, {})
                was = c.get("was")
                rows.append([i, c.get("store", cid), c.get("price", ""),
                             ("كان %s" % was) if was else "", c.get("note", ""), c.get("url", "")])
            L.append(table(rows, ["#", "المتجر", "السعر", "اللي على الصفحة", "ملاحظة", "الرابط"]))
            L.append("")
    elif card_by_id:
        L.append("## الأسعار")
        L.append("")
        rows = []
        for cid, c in card_by_id.items():
            if c.get("price") is None:
                continue
            rows.append([c.get("store", cid), c.get("price"),
                         ("كان %s" % c["was"]) if c.get("was") else "", c.get("note", ""), c.get("url", "")])
        L.append(table(rows, ["المتجر", "السعر", "اللي على الصفحة", "ملاحظة", "الرابط"]))
        L.append("")

    chart_cards = [c for c in cards.get("cards", []) if c.get("series")]
    if chart_cards:
        L.append("## شرائح البيان")
        L.append("")
        for c in chart_cards:
            L.append("**%s**" % c.get("title", c.get("id", "")))
            L.append("")
            rows = [[r.get("label", ""), r.get("value", ""),
                     "" if r.get("display") is None else (r.get("display") or "من غير رقم مطبوع")]
                    for r in c["series"]]
            L.append(table(rows, ["العرض", "القيمة", "المطبوع على الشريحة"]))
            L.append("")

    notes = pkg / "notes.md"
    if notes.exists():
        L.append("## ملاحظات")
        L.append("")
        L.append(notes.read_text(encoding="utf-8").strip())
        L.append("")

    lines = narration["lines"]
    skip = set(str(s) for s in listing_meta.get("skip_clips", []))
    clip_cards = listing_meta.get("clip_cards", {})
    charts = listing_meta.get("charts", {})
    default_card = listing_meta.get("default_card")
    L.append("## السكريبت")
    L.append("")
    rows = []
    for clip in sorted(lines, key=lambda k: int(k) if k.isdigit() else 0):
        words = expand(lines[clip], narration, listings)
        card = charts.get(clip) or clip_cards.get(clip) or default_card or ""
        note = "مش مستخدم" if clip in skip else ""
        rows.append([clip, words, card, note])
    L.append(table(rows, ["#", "اللي بيتقال", "الشريحة", "ملاحظة"]))
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode
    if not (pkg / "narration.json").exists():
        print("%s has no narration.json: no script to generate" % args.episode)
        return 0
    text = build(args.episode, pkg)
    out = pkg / "script_draft.md"
    if args.check:
        old = out.read_text(encoding="utf-8") if out.exists() else ""
        if old.strip() != text.strip():
            print("FAIL %s does not match what narration.json generates" % out.relative_to(ROOT))
            print("run: python3 tools/gen_script.py --episode %s" % args.episode)
            return 1
        print("%s is exactly what the lines generate" % out.name)
        return 0
    out.write_text(text + "\n", encoding="utf-8")
    print("wrote %s (%d lines)" % (out.relative_to(ROOT), text.count("\n") + 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
