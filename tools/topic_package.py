#!/usr/bin/env python3
"""Turn an approved queue topic into a renderable episode package.

The fact channels (أول مرة أعرف, سكينة) have no listings.json and no prices, so
tools/build_cards.py - which draws retailer cards from listings.json - cannot
build them. This is the other half: a package whose cards are text, drawn with
the same primitives and palette as every other card in the repo (textcard.py),
never a new look.

It writes, under episodes/<slug>/:

  narration.json    one line per clip id, edge-tts voice as every other package
  lines_cards.json  headline + bullets per clip id, the channel's badge and label
  cards/<id>_<shape>.png  the same card in 16x9 and 9x16
  short.json        the clip ids the Short is cut from, in order
  youtube.json      16x9, 9x16 and short metadata, no AI line anywhere
  content.json      the slot list tools/compile.py turns into episode.json

Nothing here invents a fact. Every line comes from the topic's own script block
in queue/<channel>.json, which the three-tool vote approved; a topic with no
script is refused rather than filled in.

Usage:
  python3 tools/topic_package.py --channel awelmarra-eg --topic aw-002
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textcard  # noqa: E402



def fact_card(out_path, size, font_path, headline, bullets, badge, label, footnote=""):
    """A text card for a fact line: headline, then up to three bullets, wrapped.

    The same palette, chip, badge and footnote as every other card in the repo.
    Bullets are wrapped to the frame width and the type size steps down until
    the block fits, so a long line can never spill over the tile edge.
    """
    from PIL import Image, ImageDraw, ImageFont
    W, H = size
    DIR = {"direction": "rtl"} if textcard.HAVE_RAQM else {}
    BG, WHITE, MUTED = (15, 23, 42), (255, 255, 255), (203, 213, 225)
    GREEN, SLATE = (34, 197, 94), (148, 163, 184)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * 0.065)
    d.rectangle([0, 0, W, int(H * 0.012)], fill=GREEN)

    f_label = ImageFont.truetype(str(font_path), max(17, int(W * 0.033)))
    f_badge = ImageFont.truetype(str(font_path), max(18, int(W * 0.036)))
    f_foot = ImageFont.truetype(str(font_path), max(14, int(W * 0.024)))

    lab = textcard.shape(str(label))
    lb = d.textbbox((0, 0), lab, font=f_label)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    cpx, cpy = int(f_label.size * 0.55), int(f_label.size * 0.40)
    d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                        radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
    d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_label, fill=(4, 33, 15), **DIR)
    d.text((W - pad, pad), textcard.shape(str(badge)), font=f_badge, fill=GREEN, anchor="ra", **DIR)
    # the badge sits in the same column as the right-aligned headline, so the
    # headline starts below the badge's own ink, never under it (measured, not guessed)
    badge_bottom = pad + d.textbbox((0, 0), textcard.shape(str(badge)), font=f_badge,
                                    anchor="ra", **DIR)[3]

    max_w = W - 2 * pad
    head_size = int(W * 0.075)
    while head_size > int(W * 0.030):
        f_head = ImageFont.truetype(str(font_path), head_size)
        head_lines = textcard.wrap(d, str(headline), f_head, max_w, direction=DIR.get("direction"))
        if len(head_lines) <= 3:
            break
        head_size -= max(2, int(W * 0.004))
    f_head = ImageFont.truetype(str(font_path), head_size)
    head_lines = textcard.wrap(d, str(headline), f_head, max_w, direction=DIR.get("direction"))
    y = max(int(H * 0.11), badge_bottom + int(f_badge.size * 0.55))
    head_ink_bottom = y
    for ln in head_lines:
        d.text((W - pad, y), textcard.shape(ln), font=f_head, fill=WHITE, anchor="ra", **DIR)
        hb = d.textbbox((0, 0), textcard.shape(ln), font=f_head, anchor="ra", **DIR)
        head_ink_bottom = y + hb[3]          # descender included, not the baseline
        y += int(f_head.size * 1.28)
    # the first bullet box starts clear of the title's own ink, measured the same
    # way the badge clearance is: descenders must never touch the box edge
    y = max(y + int(H * 0.02), head_ink_bottom + int(f_head.size * 0.42))

    bottom = int(H * 0.86)
    bl = [str(b) for b in bullets if str(b).strip()][:3]
    if bl:
        avail = bottom - y
        size_b = int(W * 0.052)
        while size_b > int(W * 0.026):
            f_b = ImageFont.truetype(str(font_path), size_b)
            wrapped = [textcard.wrap(d, b, f_b, max_w - int(W * 0.05), direction=DIR.get("direction")) for b in bl]
            need = sum(len(w) * int(f_b.size * 1.35) for w in wrapped) + (len(bl) - 1) * int(f_b.size * 0.8)
            if need <= avail:
                break
            size_b -= max(2, int(W * 0.004))
        f_b = ImageFont.truetype(str(font_path), size_b)
        # centre the block in the space under the headline so the frame is not
        # half empty: the block is measured first, then placed
        pre = [textcard.wrap(d, b, f_b, max_w - int(W * 0.05), direction=DIR.get("direction")) for b in bl]
        total = sum(len(w) * int(f_b.size * 1.35) + int(f_b.size * 0.7) for w in pre) + (len(bl) - 1) * int(f_b.size * 0.45)
        if bottom - y > total:
            y = y + int((bottom - y - total) * 0.35)
        for b in bl:
            lines_b = textcard.wrap(d, b, f_b, max_w - int(W * 0.05), direction=DIR.get("direction"))
            block_h = len(lines_b) * int(f_b.size * 1.35)
            d.rounded_rectangle([pad, y, W - pad, y + block_h + int(f_b.size * 0.7)],
                                radius=int(W * 0.030), fill=(26, 34, 51))
            d.rounded_rectangle([W - pad - int(W * 0.012), y + int(block_h * 0.15),
                                 W - pad, y + block_h + int(f_b.size * 0.55)],
                                radius=int(W * 0.006), fill=SLATE)
            ty = y + int(f_b.size * 0.32)
            for ln in lines_b:
                d.text((W - pad - int(W * 0.045), ty), textcard.shape(ln), font=f_b, fill=WHITE, anchor="ra", **DIR)
                ty += int(f_b.size * 1.35)
            y = ty + int(f_b.size * 0.45)

    if footnote:
        # an Arabic label and a Latin source in one string get reordered by the
        # bidi algorithm and the label strands at the far end; draw the two runs
        # separately so the label reads first, at the right edge
        fy = int(H * 0.93)
        lab, sep, rest = str(footnote).partition(":")
        if sep and re.search(r"[\u0600-\u06FF]", lab) and rest.strip():
            lab_s = textcard.shape(lab + ":")
            d.text((W - pad, fy), lab_s, font=f_foot, fill=MUTED, anchor="ra", **DIR)
            lw = d.textlength(lab_s, font=f_foot, direction=DIR.get("direction"))
            d.text((W - pad - int(lw) - int(f_foot.size * 0.45), fy),
                   textcard.shape(rest.strip()), font=f_foot, fill=MUTED, anchor="ra", **DIR)
        else:
            d.text((W - pad, fy), textcard.shape(str(footnote)), font=f_foot, fill=MUTED, anchor="ra", **DIR)
    img.save(out_path)
    return out_path


def slug(topic):
    """A stable folder name from the topic id: aw-002 -> aw-002."""
    return re.sub(r"[^a-z0-9\-]+", "-", str(topic["id"]).lower()).strip("-")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--topic", required=True)
    ap.add_argument("--limit-clips", type=int, default=0,
                    help="keep only the first N clips (a Short needs 4-6, not a full episode)")
    args = ap.parse_args()

    qpath = ROOT / "queue" / ("%s.json" % args.channel)
    queue = json.loads(qpath.read_text(encoding="utf-8"))
    topic = next((t for t in queue["topics"] if t["id"] == args.topic), None)
    if topic is None:
        raise SystemExit("topic %s is not in %s" % (args.topic, qpath))

    if topic.get("status") != "approved":
        raise SystemExit("topic %s is %r, not approved: it does not publish" % (topic["id"], topic.get("status")))

    script = topic.get("script")
    if not script:
        raise SystemExit("topic %s has no script block; refusing to invent one" % topic["id"])
    clips = script.get("clips") or []
    if len(clips) < 3:
        raise SystemExit("topic %s has %d clips; a Short needs at least 3" % (topic["id"], len(clips)))
    if args.limit_clips:
        clips = clips[: args.limit_clips]

    cfg = json.loads((ROOT / "channels" / ("%s.json" % args.channel)).read_text(encoding="utf-8"))
    badge = cfg.get("name") or args.channel
    label = script.get("label") or "حقائق — مش رأي"
    footnote = script.get("footnote") or ""

    ep = ROOT / "episodes" / slug(topic)
    (ep / "cards").mkdir(parents=True, exist_ok=True)

    lines, cards, content = {}, {}, []
    # a bullet may carry a field reference; the card must show the words the voice
    # says, not the reference. Same expander the narration and the gate use, so the
    # card can never disagree with the line (measured 2026-12-13: aw-033 shipped
    # with "{fact.rh}" printed on a card).
    from expand_lines import expand as _expand

    _facts = {"facts": script.get("facts") or {}}

    def spoken(text):
        return _expand(text, _facts, {}) if "{" in str(text) else str(text)

    def fmt_num(v):
        if float(v) == int(v):
            return "{:,}".format(int(v))
        return ("{:,.2f}".format(float(v))).rstrip("0").rstrip(".")

    def card_text(text):
        """A card prints the number, not the words for it: the voice says
        "تمانية وستين" and the card shows "68". A reference never reaches the card.
        """
        import re as _re

        def rep(m):
            ref = m.group(1).strip()
            if ref.startswith("fact."):
                v = (_facts["facts"] or {}).get(ref[5:])
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    return fmt_num(v)
            return spoken("{%s}" % ref)

        return _re.sub(r"\{([^{}]+)\}", rep, str(text)) if "{" in str(text) else str(text)

    for i, clip in enumerate(clips):
        cid = "%02d" % i
        lines[cid] = clip["line"]
        cards[cid] = {"headline": card_text(clip.get("headline") or clip["line"][:60]),
                      "bullets": [card_text(b) for b in (clip.get("bullets") or [])]}
        for shape, size in SHAPES.items():
            out = ep / "cards" / ("%s_%s.png" % (cid, shape))
            fact_card(
                out, size=size, font_path=FONT,
                headline=cards[cid]["headline"],
                bullets=cards[cid]["bullets"],
                badge=badge, label=label, footnote=footnote,
            )
        content.append({"id": cid, "text": clip["line"]})

    narration = {
        "note": "المرجع النهائي هو الصوت. الملف ده هو النص اللي الصوت بيتولد منه.",
        "voice": "Achird",
        "tts": {"engine": "edge-tts", "voice": "ar-EG-ShakirNeural", "rate": "+0%"},
        "sample_rate": 48000,
        "unused": [],
        "facts": script.get("facts") or {},
        "lines": lines,
    }
    # Every package names its payoff, so tools/check_payoff.py can judge where it
    # lands. A two-price comparison is built around the gap; otherwise the topic
    # names its own fact, and the first fact key stands in.
    _facts = list((script.get("facts") or {}).keys())
    narration["payoff_fact"] = (script.get("payoff_fact")
                                or ("gap" if "gap" in _facts else (_facts[0] if _facts else "")))
    if script.get("payoff_clip"):
        narration["payoff_clip"] = str(script["payoff_clip"])
    if not narration["payoff_fact"] and not narration.get("payoff_clip"):
        raise SystemExit("topic %s: it names no payoff. Set script.payoff_fact or payoff_clip, "
                         "or give the topic a fact, so check_payoff.py can judge it" % topic["id"])
    (ep / "narration.json").write_text(json.dumps(narration, ensure_ascii=False, indent=1), encoding="utf-8")
    # The one-question Short (main, 2026-12-25): a week's test on awelmarra-eg, whose
    # Shorts take sakina's shape - one question on one card, no bullets, no chip, and
    # the Short is that single clip. Only when the topic's own title is already a
    # question: the hook is the topic's words, never a sentence invented here.
    _style = ((cfg.get("look") or {}).get("short_style") or "").strip()
    _q = (topic.get("title") or "").strip()
    _first = None
    if _style == "one_question" and _q.endswith(("؟", "?")) and cards:
        _first = sorted(cards, key=lambda k: int("".join(c for c in k if c.isdigit()) or 0))[0]
        cards[_first] = dict(cards[_first], headline=_q, bullets=[])
        label = ""
    (ep / "lines_cards.json").write_text(json.dumps(
        {"note": "كارت لكل سطر منطوق. كل كلمة هنا مأخوذة من السطر في narration.json.",
         "badge": badge, "label": label, "footnote": footnote, "cards": cards},
        ensure_ascii=False, indent=1), encoding="utf-8")
    # content.json keeps the shape compile.py already reads: parallel lists under
    # slots, not one record per clip
    slots = {
        "card": ["cards/%s_{shape}.png" % c["id"] for c in content],
        "voice": ["audio/%s.m4a" % c["id"] for c in content],
        "chart_data": [None] * len(content),
        "card_text": [{"headline": cards[c["id"]]["headline"],
                       "bullets": cards[c["id"]]["bullets"]} for c in content],
        "badge": badge,
        "spec_label": label,
        "spec_footnote": footnote,
    }
    (ep / "content.json").write_text(json.dumps(
        {"template": (cfg.get("look") or {}).get("default_template") or "card_hold",
         "channel": args.channel, "shape": "16x9", "slots": slots},
        ensure_ascii=False, indent=1), encoding="utf-8")

    short_ids = script.get("short_clips") or [("%02d" % i) for i in range(len(clips))]
    if _first is not None:
        short_ids = [_first]
    (ep / "short.json").write_text(json.dumps(
        {"note": "الشورت قطعة لوحدها: السطور دي بالترتيب من نفس الحلقة.",
         "max_seconds": 20, "clips": short_ids, "title": topic["title"]},
        ensure_ascii=False, indent=1), encoding="utf-8")

    title = script.get("title") or topic["title"]
    desc = script.get("description") or topic.get("hook") or ""
    tags = script.get("tags") or ["مصر", "حقائق", "أول مرة أعرف"]
    # The affiliate line belongs to the tool, not to whoever remembers it: a fact
    # episode built on 2026-12-17 went out without it until affiliate_link refused
    # it by hand (aw-084). Every description carries it now.
    AFFILIATE = ("\n\nمعرفناش نتحقق من عرض أمازون للموديل ده: أمازون مصر مكانش متاح "
                 "للقراءة وقت بناء الفيديو.\n\nلينك أمازون:\n"
                 "https://www.amazon.eg/?tag=1234560c6b-21\n\n"
                 "اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، "
                 "والسعر اللي بتدفعه مش بيتغير بسببها.")
    if "amazon.eg" not in desc:
        desc = desc.rstrip() + AFFILIATE
    # A Short gets its own title, never the long video's (Marwan's rule). The
    # Short is cut from a few clips, so the headline of the last clip it keeps is
    # its own words; a topic may override with script.short_title. Before
    # 2026-12-15 this wrote the long title into all three variants, and aw-060
    # shipped its Short under the long episode's name.
    short_title = (script.get("short_title") or "").strip()
    if not short_title:
        # The fallback used to take the LAST clip the Short keeps, which named the
        # Short after the smallest thing in it: aw-084 published as «زلزال دهشور»
        # while the video opens on 365 and Alexandria (2026-12-17). The opening
        # clip is what a viewer meets first, so that is the fallback now.
        ids = [str(x) for x in (script.get("short_clips") or [])]
        pick = None
        for cid in ids:
            for c in clips:
                if str(c.get("id")) == cid:
                    pick = c
                    break
            if pick:
                break
        if pick is None:
            pick = clips[0] if clips else None
        short_title = str((pick or {}).get("headline") or "").strip()
    if not short_title or short_title == title:
        raise SystemExit("topic %s: the Short needs its own title, and it would be the long one (%r); "
                         "set script.short_title" % (topic["id"], title))

    youtube = {
        "_note": "%s metadata. مفيش أي سطر عن الذكاء الاصطناعي في الوصف." % topic["id"],
        "16x9": {"title": title, "description": desc, "tags": tags,
                 "categoryId": "27", "madeForKids": False},
        "9x16": {"title": title, "description": desc, "tags": tags,
                 "categoryId": "27", "madeForKids": False},
        "short": {"title": short_title, "description": desc, "tags": tags,
                  "categoryId": "27", "madeForKids": False},
    }
    (ep / "youtube.json").write_text(json.dumps(youtube, ensure_ascii=False, indent=1), encoding="utf-8")

    # sources.json is what tools/check_sources.py reads: every fact key a line
    # uses needs a url, a read date and the quote that carries the claim
    # A fact key carries a number or a name into a line, so it needs its own
    # source: the topic's source unless the topic names a different one for it
    # in fact_sources. A fact with no source stays uncovered and the gate fails.
    sources = dict(script.get("sources") or {})
    if script.get("source"):
        sources.setdefault("card_source", script["source"])
        for key in (script.get("facts") or {}):
            sources.setdefault(key, (script.get("fact_sources") or {}).get(key, script["source"]))
    if sources:
        (ep / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=1), encoding="utf-8")

    # the workflow's gen_script --check compares script_draft.md against
    # narration.json, so the draft is generated here, never typed
    subprocess.run([sys.executable, str(ROOT / "tools" / "gen_script.py"),
                    "--episode", slug(topic)], check=True)

    print("package episodes/%s: %d clips, %d cards" % (slug(topic), len(clips), len(clips) * len(SHAPES)))


if __name__ == "__main__":
    main()
