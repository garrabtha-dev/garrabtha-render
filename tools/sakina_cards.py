#!/usr/bin/env python3
"""Draw the finished cards for a «سكينة» episode (card_hold, 9x16 only).

Same look as sk1-sk3: dark frame, «سكينة» top right, the badge top left, the
line's words centred in the channel font, and the Quran line in Noto Sans Arabic
because Cairo drops the Uthmani marks. The verse text comes from
lines_cards.json ("verse") and is never reworded here.

  python3 tools/sakina_cards.py --episode sk4
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT_BOLD = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
FONT_VERSE = ROOT / "fonts" / "NotoSansArabic-Bold.ttf"
BG = (15, 23, 42)
GREEN = (34, 197, 94)
WHITE = (255, 255, 255)
MUTED = (203, 213, 225)
PAD = 56


def wrap(d, text, font, max_w):
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def pill(d, xy, text, font):
    x, y = xy
    tw = d.textlength(text, font=font)
    h = int(font.size * 1.9)
    d.rounded_rectangle([x, y, x + tw + 48, y + h], radius=h // 2, fill=GREEN)
    d.text((x + 24, y + (h - font.size) / 2 - 4), text, font=font, fill=BG)


def draw(spec, out_path, badge, channel, footnote, size=(1080, 1920)):
    W, H = size
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    f_badge = ImageFont.truetype(str(FONT_BOLD), 34)
    f_chan = ImageFont.truetype(str(FONT_BOLD), 40)
    pill(d, (PAD, PAD), badge, f_badge)
    cw = d.textlength(channel, font=f_chan)
    d.text((W - PAD - cw, PAD + 14), channel, font=f_chan, fill=GREEN)
    if spec.get("verse"):
        fsize = 64 if H > W else 52
        max_w = W - 2 * PAD - 40
        while fsize > 26:
            f = ImageFont.truetype(str(FONT_VERSE), fsize)
            lines = wrap(d, spec["verse"], f, max_w)
            if len(lines) * int(fsize * 1.55) <= H * 0.62:
                break
            fsize -= 2
        lh = int(fsize * 1.55)
        total = lh * len(lines)
        y = (H - total) // 2
        for ln in lines:
            tw = d.textlength(ln, font=f)
            d.text(((W - tw) / 2, y), ln, font=f, fill=WHITE)
            y += lh
    else:
        head = spec.get("headline") or ""
        bullets = spec.get("bullets") or []
        f_head = ImageFont.truetype(str(FONT_BOLD), 66)
        f_bul = ImageFont.truetype(str(FONT_BOLD), 50)
        hlines = wrap(d, head, f_head, W - 2 * PAD - 60) if head else []
        blines = [b for b in bullets]
        hh = int(66 * 1.3) * len(hlines)
        bh = int(50 * 1.5) * len(blines)
        y = int(H * 0.5 - (hh + bh) / 2)
        for i, ln in enumerate(hlines):
            tw = d.textlength(ln, font=f_head)
            x = (W - tw) / 2
            d.text((x, y), ln, font=f_head, fill=WHITE)
            if i == 0:
                d.ellipse([x + tw + 18, y + 22, x + tw + 40, y + 44], fill=GREEN)
            y += int(66 * 1.3)
        for ln in blines:
            tw = d.textlength(ln, font=f_bul)
            d.text(((W - tw) / 2, y), ln, font=f_bul, fill=MUTED)
            y += int(50 * 1.5)
    if footnote:
        f_fn = ImageFont.truetype(str(FONT_VERSE), 30)
        d.text((PAD, H - PAD - 20), footnote, font=f_fn, fill=MUTED)
    img.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    lc = json.loads((ep / "lines_cards.json").read_text(encoding="utf-8"))
    (ep / "cards").mkdir(exist_ok=True)
    badge = lc.get("badge") or "آية وتأمل"
    shapes = {"9x16": (1080, 1920), "16x9": (1920, 1080)}
    for key, spec in sorted(lc["cards"].items()):
        for name, size in shapes.items():
            draw(spec, ep / "cards" / ("%s_%s.png" % (key, name)), badge, "سكينة",
                 spec.get("footnote") or "", size=size)
        print("drew", key)


if __name__ == "__main__":
    main()
