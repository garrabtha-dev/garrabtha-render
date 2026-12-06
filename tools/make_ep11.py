"""Build the ep11 package: base card art + content.json.

Usage: python3 tools/make_ep11.py [--audio episodes/ep11/audio] [--ext m4a]

The narration clips are numbered 01..62 in spoken order. This writes
content.json so that every clip holds the base card, except the three lines
that carry a price chart (11, 27, 29), which pull their numbers straight out of
cards.json. A price that moves is then one number in one JSON file, and the
compiler redraws the card on the next run.
"""
import argparse
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
EP = ROOT / "episodes" / "ep11"
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
BG = (14, 17, 22)
ACCENT = (31, 157, 85)
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}

CHART_LINES = {"card_spread87": 11, "card_spread30": 27, "card_headtohead": 29}


def base_card(out: Path, size, title: str, sub: str, handle: str) -> None:
    W, H = size
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, int(H * 0.012)], fill=ACCENT)
    big = ImageFont.truetype(str(FONT), max(30, int(W * 0.062)))
    mid = ImageFont.truetype(str(FONT), max(22, int(W * 0.034)))
    small = ImageFont.truetype(str(FONT), max(16, int(W * 0.019)))
    pad = int(W * 0.07)
    y = int(H * 0.34)
    for text, font, fill, step in ((title, big, (255, 255, 255), 1.35),
                                   (sub, mid, ACCENT, 2.6)):
        d.text((W - pad - d.textlength(text, font=font), y), text, font=font, fill=fill)
        y += int(font.size * step)
    d.text((W - pad - d.textlength(handle, font=small), H - int(H * 0.09)),
           handle, font=small, fill=(150, 158, 170))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default="episodes/ep11/audio")
    ap.add_argument("--ext", default="m4a")
    ap.add_argument("--lines", type=int, default=62)
    args = ap.parse_args()

    cards = json.loads((EP / "cards.json").read_text(encoding="utf-8"))
    footer = cards["footer"]
    by_id = {c["id"]: c for c in cards["cards"]}

    base = {}
    for shape, size in SHAPES.items():
        out = EP / "cards" / ("base_%s.png" % shape)
        base_card(out, size, "أنكر 20000mAh", "87 وات", "ezaytekhtar")
        base[shape] = str(out.relative_to(EP))

    audio_dir = ROOT / args.audio
    clips = sorted((p for p in audio_dir.glob("*." + args.ext)),
                   key=lambda p: int(re.sub(r"\D", "", p.stem) or 0)) if audio_dir.exists() else []
    n = len(clips) or args.lines
    voice = [str(p.relative_to(EP)) for p in clips] or [
        "audio/%02d.%s" % (i + 1, args.ext) for i in range(n)]

    chart_data = [None] * n
    for card_id, line_no in CHART_LINES.items():
        card = by_id[card_id]
        chart_data[line_no - 1] = {
            "title": card["title"], "unit": card["unit"],
            "footer": card.get("footer", footer), "floor": card.get("floor"),
            "series": card["series"],
        }

    content = {
        "template": "accessories_price_spread",
        "channel": "ezaytekhtar",
        "shape": "16x9",
        "slots": {
            "card": "cards/base_{shape}.png",
            "voice": voice,
            "chart_data": chart_data,
        },
    }
    (EP / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n",
                                     encoding="utf-8")
    print("clips=%d charts at %s base cards in episodes/ep11/cards/"
          % (n, sorted(CHART_LINES.values())))


if __name__ == "__main__":
    main()
