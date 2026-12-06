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
