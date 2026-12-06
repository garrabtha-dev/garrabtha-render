#!/usr/bin/env python3
"""Draw a caption onto a card image and save a new PNG (the caption_overlay primitive).

Arabic is shaped properly (arabic_reshaper + python-bidi) so letters join and the
line reads right to left. Pure PIL: no ffmpeg filters, no system font config.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    from PIL import features

    HAVE_RAQM = features.check("raqm")
except Exception:
    HAVE_RAQM = False

if HAVE_RAQM:
    # Pillow built with libraqm shapes and orders Arabic itself; reshaping it
    # ourselves would reverse the words twice and scramble the line.
    def shape(t):
        return t
else:
    import arabic_reshaper
    from bidi.algorithm import get_display

    def shape(t):
        return get_display(arabic_reshaper.reshape(t))


ROOT = Path(__file__).resolve().parents[1]
FONT_DEFAULT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"


def wrap(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(shape(t), font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def cover_fit(img, size):
    """Scale to fill size and centre-crop, exactly like the renderer does for a card."""
    tw, th = size
    w, h = img.size
    scale = max(tw / w, th / h)
    nw, nh = max(tw, int(round(w * scale))), max(th, int(round(h * scale)))
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return img.crop((left, top, left + tw, top + th))


def compose(card_path, text, out_path, font_path=FONT_DEFAULT, position="bottom",
            size_pct=3.4, color=(255, 255, 255), box=(0, 0, 0, 235), safe_pct=6,
            band_pct=16, size=(1920, 1080)):
    """Draw a caption over a card, at the render canvas size, not the raw card size.

    The card is scaled and cropped to the canvas first (the same cover fit the
    renderer uses), so the caption lands where the video actually shows it.
    """
    img = cover_fit(Image.open(card_path).convert("RGB"), size)
    W, H = img.size
    d = ImageDraw.Draw(img, "RGBA")
    font = ImageFont.truetype(str(font_path), max(18, int(W * size_pct / 100)))
    margin = int(W * safe_pct / 100)
    lines = wrap(d, text, font, W - 2 * margin)

    band_h = int(H * band_pct / 100)
    if position == "bottom":
        band = (0, H - band_h, W, H)
    elif position == "top":
        band = (0, 0, W, band_h)
    else:
        band = (0, (H - band_h) // 2, W, (H + band_h) // 2)
    d.rectangle(list(band), fill=box)

    line_h = int(font.size * 1.35)
    total = line_h * len(lines)
    if total > band_h - 8:
        raise SystemExit("caption needs %d px but the band is %d px" % (total, band_h))
    y = band[1] + (band_h - total) // 2
    for ln in lines:
        s_ = shape(ln)
        w = d.textlength(s_, font=font)
        d.text((W - margin - w, y), s_, font=font, fill=color)
        y += line_h

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--card", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--position", default="bottom", choices=["bottom", "top", "center"])
    ap.add_argument("--font", default=str(FONT_DEFAULT))
    args = ap.parse_args()
    p = compose(args.card, args.text, args.out, font_path=args.font, position=args.position)
    print("wrote %s" % p)


if __name__ == "__main__":
    main()


def compose_split(card_a, card_b, out_path, size=(1920, 1080), gap=6,
                  divider=(255, 255, 255), label_a=None, label_b=None,
                  font_path=FONT_DEFAULT, label_size_pct=2.6, caption=None,
                  caption_size_pct=3.4, box=(0, 0, 0, 235)):
    """Two cards in one frame: side by side for 16:9, stacked for 9:16."""
    W, H = size
    img = Image.new("RGB", (W, H), (12, 14, 18))
    d = ImageDraw.Draw(img, "RGBA")
    vertical = H > W
    if vertical:
        half = (H - gap) // 2
        box_a = (0, 0, W, half)
        box_b = (0, half + gap, W, H)
    else:
        half = (W - gap) // 2
        box_a = (0, 0, half, H)
        box_b = (half + gap, 0, W, H)

    def put(card, box_):
        # contain, not cover: a 16:9 card in a half frame keeps its own text intact
        x0, y0, x1, y1 = box_
        bw, bh = x1 - x0, y1 - y0
        src = Image.open(card).convert("RGB")
        scale = min(bw / src.width, bh / src.height)
        tile = src.resize((max(1, int(src.width * scale)), max(1, int(src.height * scale))), Image.LANCZOS)
        img.paste(tile, (x0 + (bw - tile.width) // 2, y0 + (bh - tile.height) // 2))

    put(card_a, box_a)
    put(card_b, box_b)
    if vertical:
        d.rectangle([0, half, W, half + gap], fill=divider)
    else:
        d.rectangle([half, 0, half + gap, H], fill=divider)

    font = ImageFont.truetype(str(font_path), max(16, int(W * label_size_pct / 100)))
    for box_, label in ((box_a, label_a), (box_b, label_b)):
        if not label:
            continue
        s_ = shape(label)
        w = d.textlength(s_, font=font)
        x = box_[0] + (box_[2] - box_[0] - w) // 2
        y = box_[1] + int(H * 0.02)
        d.rectangle([x - 18, y - 8, x + w + 18, y + font.size + 14], fill=(0, 0, 0, 190))
        d.text((x, y), s_, font=font, fill=(255, 255, 255))

    if caption:
        cf = ImageFont.truetype(str(font_path), max(18, int(W * caption_size_pct / 100)))
        lines = wrap(d, caption, cf, W - 2 * int(W * 0.06))
        band_h = int(H * 0.16)
        d.rectangle([0, H - band_h, W, H], fill=box)
        line_h = int(cf.size * 1.35)
        y = H - band_h + (band_h - line_h * len(lines)) // 2
        for ln in lines:
            s_ = shape(ln)
            w = d.textlength(s_, font=cf)
            d.text((W - int(W * 0.06) - w, y), s_, font=cf, fill=(255, 255, 255))
            y += line_h

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path
