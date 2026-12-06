"""Build the ep11 package: listing cards from page captures + content.json.

Usage: python3 tools/make_ep11.py [--audio episodes/ep11/audio] [--ext m4a]

Cards come from data, never from hand-drawn art:
  * listings.json holds each retailer card (its own product image, the price
    read off its page, the page host) and which clip shows which card.
  * cards.json holds the price-spread charts, drawn by the chart primitive.
A price that moves is one number in one of those files and one recompile.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EP = ROOT / "episodes" / "ep11"
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}

import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import textcard  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default="episodes/ep11/audio")
    ap.add_argument("--ext", default="m4a")
    args = ap.parse_args()

    listings = json.loads((EP / "listings.json").read_text(encoding="utf-8"))
    charts = json.loads((EP / "cards.json").read_text(encoding="utf-8"))
    chart_by_id = {c["id"]: c for c in charts["cards"]}
    footer = listings["footer"]

    made = []
    for card in listings["cards"]:
        for shape, size in SHAPES.items():
            out = EP / "cards" / ("%s_%s.png" % (card["id"], shape))
            textcard.compose_listing(EP / card["img"], out, size=size, font_path=FONT,
                                     store=card.get("store"), price=card.get("price"),
                                     was=card.get("was"), host=card.get("host"),
                                     footer=footer, name=card.get("name"))
            made.append(out.name)

    audio_dir = ROOT / args.audio
    skip = set(listings.get("skip_clips", []))
    clips = sorted((p for p in audio_dir.glob("*." + args.ext)
                    if p.stem not in skip),
                   key=lambda p: int(re.sub(r"\D", "", p.stem) or 0)) if audio_dir.exists() else []
    n = len(clips)
    if not n:
        raise SystemExit("no clips in %s" % audio_dir)
    voice = [str(p.relative_to(EP)) for p in clips]

    clip_cards = listings.get("clip_cards", {})
    default_card = listings.get("default_card", "product")
    charts_for = {int(k): v for k, v in listings.get("charts", {}).items()}
    cards, chart_data = [], []
    for p in clips:
        num = int(re.sub(r"\D", "", p.stem) or 0)
        cid = clip_cards.get(str(num), default_card)
        cards.append("cards/%s_{shape}.png" % cid)
        card_id = charts_for.get(num)
        if card_id:
            card = chart_by_id[card_id]
            chart_data.append({
                "title": card["title"], "unit": card["unit"],
                "footer": card.get("footer", footer), "floor": card.get("floor"),
                "series": card["series"],
            })
        else:
            chart_data.append(None)

    content = {
        "template": "accessories_price_spread",
        "channel": "ezaytekhtar",
        "shape": "16x9",
        "slots": {"card": cards, "voice": voice, "chart_data": chart_data},
    }
    (EP / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n",
                                     encoding="utf-8")
    print("clips=%d listing_cards=%d charts at %s"
          % (n, len(made), sorted(charts_for)))


if __name__ == "__main__":
    main()
