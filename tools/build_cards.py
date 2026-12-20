#!/usr/bin/env python3
"""Build one episode's cards and its content.json from the episode's own data.

This is the generic version of tools/make_ep11.py: it reads episodes/<ep>/listings.json,
cards.json, lines_cards.json and narration.json and writes

  * cards/<listing id>_<shape>.png   the retailer card: its own product image, its price,
                                     the store and the page host
  * cards/product_<shape>.png        the hero card for lines that have no card of their own
  * content.json                     the slot list tools/compile.py turns into episode.json

Every card comes from data. A price that moves is one number in listings.json and one
recompile - nothing here is drawn by hand, and nothing here reads the clock.

Usage: python3 tools/build_cards.py --episode ep12
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textcard  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--audio-ext", default="m4a")
    args = ap.parse_args()

    ep = ROOT / "episodes" / args.episode
    listings = json.loads((ep / "listings.json").read_text(encoding="utf-8"))
    charts = json.loads((ep / "cards.json").read_text(encoding="utf-8")) if (ep / "cards.json").exists() else {"cards": []}
    lines_cards = json.loads((ep / "lines_cards.json").read_text(encoding="utf-8"))
    narration = json.loads((ep / "narration.json").read_text(encoding="utf-8"))
    chart_by_id = {c["id"]: c for c in charts["cards"]}
    # The footer and every description say WHEN the price was read, to the minute,
    # not just which day: a listing can move inside the hour, and a viewer
    # comparing the video to a page that has since changed needs to see that the
    # video is older rather than wrong (Marwan, 2026-12-17).
    footer = listings["footer"]
    _read_at = str(listings.get("read_at") or "")
    if _read_at and "الساعة" not in footer:
        _date, _time = (_read_at.split("T") + [""])[:2]
        _hm = _time[:5]
        _y, _m, _d = _date.split("-")
        _MONTHS = {"01": "يناير", "02": "فبراير", "03": "مارس", "04": "أبريل", "05": "مايو",
                   "06": "يونيو", "07": "يوليو", "08": "أغسطس", "09": "سبتمبر", "10": "أكتوبر",
                   "11": "نوفمبر", "12": "ديسمبر"}
        if _hm:
            footer = "الأسعار يوم %d %s %s الساعة %s القاهرة — لحظة قراءة، وبتتغير" % (
                int(_d), _MONTHS.get(_m, _m), _y, _hm)
    listings["footer"] = footer
    (ep / "listings.json").write_text(json.dumps(listings, ensure_ascii=False, indent=1) + "\n",
                                      encoding="utf-8")

    made = 0
    for card in listings["cards"]:
        for shape, size in SHAPES.items():
            out = ep / "cards" / ("%s_%s.png" % (card["id"], shape))
            textcard.compose_listing(ep / card["img"], out, size=size, font_path=FONT,
                                     store=card.get("store"), price=card.get("price"),
                                     was=card.get("was"), host=card.get("host"),
                                     footer=footer, name=card.get("name"),
                                     badge=lines_cards.get("badge"))
            made += 1

    # the hero card: the same composition with no store and no price, so a line
    # that is not about one shop's price still has the product on screen
    hero = listings.get("hero")
    if hero:
        for shape, size in SHAPES.items():
            textcard.compose_listing(ep / hero, ep / "cards" / ("product_%s.png" % shape),
                                     size=size, font_path=FONT, footer=footer,
                                     badge=lines_cards.get("badge"))
            made += 1

    # ---- content.json, one entry per spoken line, in line order
    skip = set(str(s) for s in listings.get("skip_clips", []))
    # clip_cards binds a line to the card whose PRICE that line speaks, and
    # tools/check_prices.py reads it back. line_cards is the visual only: a line
    # that talks about a product without saying its price still shows that
    # product's card, and no price check is implied.
    clip_cards = {str(k): v for k, v in listings.get("clip_cards", {}).items()}
    line_cards = {str(k): v for k, v in listings.get("line_cards", {}).items()}
    visual_cards = {**line_cards, **clip_cards}
    charts_for = {str(k): v for k, v in listings.get("charts", {}).items()}
    default_card = listings.get("default_card", "product")

    order = sorted(narration["lines"], key=lambda k: int(k) if str(k).isdigit() else 0)
    voice, cards, chart_data, card_text = [], [], [], []
    for key in order:
        num = int(re.sub(r"\D", "", str(key)) or 0)
        if str(key) in skip:
            continue
        # the clip for this line, by the file that is actually in the package:
        # ep11's opening is audio/00_opening.m4a, and naming audio/00.m4a from
        # the line key alone made the CI unable to compile that episode at all
        want = "audio/%02d.%s" % (num, args.audio_ext)
        if not (ep / want).exists():
            cands = sorted(x.name for x in (ep / "audio").glob("%02d*%s" % (num, args.audio_ext)))
            if len(cands) == 1:
                want = "audio/" + cands[0]
        voice.append(want)
        cid = visual_cards.get(str(key), default_card)
        cards.append("cards/%s_{shape}.png" % cid)
        chart_id = charts_for.get(str(key))
        if chart_id:
            c = chart_by_id[chart_id]
            chart_data.append({"title": c["title"], "unit": c["unit"],
                               "footer": c.get("footer", footer), "floor": c.get("floor"),
                               "series": c["series"]})
        else:
            chart_data.append(None)
        spec = lines_cards["cards"].get("%02d" % num)
        if spec and (spec.get("rows") or spec.get("table") or spec.get("cmp")):
            # a two-column comparison card is drawn by tools/compare_cards.py and
            # committed as cards/<line>_<shape>.png; compile must use that PNG, not
            # redraw the spec as a headline-plus-bullets frame (2026-12-19: every
            # comparison card came out as «الكاميرا / لينوفو / هونر»).
            cards[-1] = "cards/%s_{shape}.png" % key
            card_text.append(None)
        else:
            card_text.append(spec if (spec and not chart_id and str(key) not in visual_cards) else None)

    # the channel decides which grant uploads this episode: it comes from the
    # package, never from a default, or a second channel's episode would upload
    # with the first channel's credentials
    content = {
        "template": listings.get("template") or "accessories_price_spread",
        "channel": listings.get("channel") or "ezaytekhtar",
        "shape": "16x9",
        "slots": {
            "card": cards,
            "voice": voice,
            "chart_data": chart_data,
            "card_text": card_text,
            "badge": lines_cards.get("badge"),
            "spec_label": lines_cards.get("label"),
            "spec_footnote": lines_cards.get("footnote"),
        },
    }
    (ep / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n",
                                     encoding="utf-8")
    print("cards=%d lines=%d listing_cards=%d charts at %s spec_cards=%d"
          % (made, len(voice), len(listings["cards"]), sorted(charts_for),
             sum(1 for c in card_text if c)))


if __name__ == "__main__":
    main()
