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


def wrap(draw, text, font, max_w, direction=None):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(shape(t), font=font, direction=direction) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def content_crop(img, tolerance=20, pad_pct=2):
    """Trim a card's own empty margins so its content fills the space it is given."""
    from PIL import ImageChops

    small = img.convert("RGB")
    colours = small.getcolors(maxcolors=1 << 20) or []
    if not colours:
        return img
    _, bg_colour = max(colours, key=lambda c: c[0])
    bg = Image.new("RGB", small.size, bg_colour)
    diff = ImageChops.difference(small, bg).convert("L").point(lambda v: 255 if v > tolerance else 0)
    box = diff.getbbox()
    if not box:
        return img
    pad_x = int(small.width * pad_pct / 100)
    pad_y = int(small.height * pad_pct / 100)
    left = max(0, box[0] - pad_x)
    top = max(0, box[1] - pad_y)
    right = min(small.width, box[2] + pad_x)
    bottom = min(small.height, box[3] + pad_y)
    if (right - left) < small.width * 0.2 or (bottom - top) < small.height * 0.2:
        return img
    return img.crop((left, top, right, bottom))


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
    # shrink the caption before clipping it: a tight band is a font problem, not a reason to fail
    steps = 0
    while total > band_h - 8 and steps < 6:
        font = ImageFont.truetype(str(font_path), max(16, int(font.size * 0.92)))
        lines = wrap(d, text, font, W - 2 * margin)
        line_h = int(font.size * 1.35)
        total = line_h * len(lines)
        steps += 1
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
    assert_card_inside(out_path, BG)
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
    # fill the frame with a blurred, darkened copy of the first card so the halves
    # never read as empty bands; the real cards sit on top as clean panels
    from PIL import ImageEnhance, ImageFilter

    base = cover_fit(Image.open(card_a).convert("RGB"), (W, H))
    img = base.filter(ImageFilter.GaussianBlur(radius=max(8, W // 90)))
    img = ImageEnhance.Brightness(img).enhance(0.42)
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
        x0, y0, x1, y1 = box_
        bw, bh = x1 - x0, y1 - y0
        src = content_crop(Image.open(card).convert("RGB"))
        scale = min((bw * 0.94) / src.width, (bh * 0.94) / src.height)
        tile = src.resize((max(1, int(src.width * scale)), max(1, int(src.height * scale))), Image.LANCZOS)
        px = x0 + (bw - tile.width) // 2
        py = y0 + (bh - tile.height) // 2
        d.rectangle([px - 6, py - 6, px + tile.width + 6, py + tile.height + 6], fill=(255, 255, 255))
        img.paste(tile, (px, py))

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


def _panel(img, d, box_, name, role, accent, active, font_path, W):
    """One presenter panel: monogram, name plate, role. Dimmed when not speaking."""
    from PIL import ImageEnhance

    x0, y0, x1, y1 = box_
    bw, bh = x1 - x0, y1 - y0
    # active side: accent tinted panel; inactive: flat dark. never a full accent block
    if active:
        hi = tuple(int(c * 0.44 + base * 0.56) for c, base in zip(accent, (16, 19, 24)))
        lo = tuple(int(c * 0.20 + base * 0.80) for c, base in zip(accent, (16, 19, 24)))
        seed = Image.new("RGB", (1, 2))
        seed.putpixel((0, 0), hi)
        seed.putpixel((0, 1), lo)
        grad = seed.resize((bw, bh), Image.BICUBIC)
    else:
        grad = ImageEnhance.Brightness(Image.new("RGB", (bw, bh), (26, 30, 38))).enhance(0.55)
    d.rectangle([x0, y0, x1, y1], fill=(18, 21, 27))
    img.paste(grad, (x0, y0))
    # monogram disc
    r = int(min(bw, bh) * 0.20)
    cx, cy = x0 + bw // 2, y0 + int(bh * 0.40)
    d.ellipse([cx - r, cy - r, cx + r, cy + r],
              fill=(255, 255, 255) if active else (60, 66, 78))
    nf = ImageFont.truetype(str(font_path), max(20, int(r * 1.05)))
    initial = shape((name or "?").strip()[0])
    w = d.textlength(initial, font=nf)
    d.text((cx - w // 2, cy - nf.size * 0.62), initial, font=nf,
           fill=accent if active else (170, 178, 190))
    # name + role
    namef = ImageFont.truetype(str(font_path), max(18, int(W * 0.030)))
    rolef = ImageFont.truetype(str(font_path), max(14, int(W * 0.019)))
    ns = shape(name or "")
    w = d.textlength(ns, font=namef)
    d.text((cx - w // 2, cy + r + int(bh * 0.06)), ns, font=namef,
           fill=(255, 255, 255) if active else (185, 192, 204))
    if role:
        rs = shape(role)
        w = d.textlength(rs, font=rolef)
        d.text((cx - w // 2, cy + r + int(bh * 0.06) + namef.size + int(bh * 0.02)), rs,
               font=rolef, fill=(230, 232, 236) if active else (140, 148, 160))
    d.rectangle([x0, y0, x1, y1], outline=accent if active else (44, 50, 60),
                width=8 if active else 3)


def compose_dialogue(profile_a, profile_b, out_path, line, speaker="a",
                     size=(1920, 1080), font_path=FONT_DEFAULT, accent_a=(31, 157, 85),
                     accent_b=(229, 185, 44), gap=8):
    """Two presenters on one frame, alternating speech, per-speaker caption.

    profile_a / profile_b: dicts with `name` and `role`. `speaker` is "a" or "b";
    that side is lit and carries the caption, the other side is dimmed.
    """
    W, H = size
    img = Image.new("RGB", (W, H), (12, 14, 18))
    d = ImageDraw.Draw(img, "RGBA")
    vertical = H > W
    band = int(H * 0.20)
    if vertical:
        half = (H - band - gap) // 2
        box_a = (0, 0, W, half)
        box_b = (0, half + gap, W, half + gap + half)
    else:
        half = (W - gap) // 2
        box_a = (0, 0, half, H - band)
        box_b = (half + gap, 0, W, H - band)

    _panel(img, d, box_a, profile_a.get("name"), profile_a.get("role"), accent_a,
           speaker == "a", font_path, W)
    _panel(img, d, box_b, profile_b.get("name"), profile_b.get("role"), accent_b,
           speaker == "b", font_path, W)

    active = profile_a if speaker == "a" else profile_b
    accent = accent_a if speaker == "a" else accent_b
    top = H - band
    d.rectangle([0, top, W, H], fill=(0, 0, 0))
    d.rectangle([0, top, W, top + 8], fill=accent)
    namef = ImageFont.truetype(str(font_path), max(16, int(W * 0.022)))
    cf = ImageFont.truetype(str(font_path), max(18, int(W * 0.034)))
    ns = shape(active.get("name") or "")
    d.text((W - int(W * 0.05) - d.textlength(ns, font=namef), top + int(band * 0.12)),
           ns, font=namef, fill=accent)
    lines = wrap(d, line or "", cf, W - 2 * int(W * 0.05))
    line_h = int(cf.size * 1.30)
    y = top + int(band * 0.34)
    for ln in lines[:3]:
        s_ = shape(ln)
        d.text((W - int(W * 0.05) - d.textlength(s_, font=cf), y), s_, font=cf,
               fill=(255, 255, 255))
        y += line_h

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_quote(card_path, text, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                  attribution=None, accent=(229, 185, 44), dim=0.74):
    """Pull-quote frame: the card dimmed and blurred behind one big quote line."""
    from PIL import ImageEnhance, ImageFilter

    W, H = size
    base = cover_fit(Image.open(card_path).convert("RGB"), (W, H))
    base = base.filter(ImageFilter.GaussianBlur(radius=max(18, W // 55)))
    base = ImageEnhance.Brightness(base).enhance(1.0 - dim)
    img = base.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    # accent rule down the reading edge, then a big quote glyph
    edge = int(W * 0.055)
    d.rectangle([W - int(W * 0.045) - 6, int(H * 0.20), W - int(W * 0.045), int(H * 0.80)],
                fill=accent)
    qf = ImageFont.truetype(str(font_path), int(H * 0.16))
    d.text((W - int(W * 0.10) - d.textlength("\u201d", font=qf), int(H * 0.10)),
           "\u201d", font=qf, fill=accent + (110,))

    cf = ImageFont.truetype(str(font_path), max(20, int(W * 0.052)))
    lines = wrap(d, text or "", cf, W - 2 * int(W * 0.11))
    line_h = int(cf.size * 1.34)
    total = line_h * len(lines)
    y = (H - total) // 2 - (int(H * 0.05) if attribution else 0)
    # solid scrim behind the words so the card behind never competes with the quote
    d.rounded_rectangle([int(W * 0.06), y - int(line_h * 0.45),
                         W - int(W * 0.04), y + total + int(line_h * 0.35)],
                        radius=int(W * 0.012), fill=(8, 10, 14, 214))
    for ln in lines:
        s_ = shape(ln)
        d.text((W - int(W * 0.09) - d.textlength(s_, font=cf), y), s_, font=cf,
               fill=(255, 255, 255))
        y += line_h

    if attribution:
        af = ImageFont.truetype(str(font_path), max(16, int(W * 0.022)))
        s_ = shape(attribution)
        d.text((W - int(W * 0.09) - d.textlength(s_, font=af), y + int(line_h * 0.45)),
               s_, font=af, fill=accent)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_question(image_path, out_path, question, size=(1080, 1920),
                     font_path=FONT_DEFAULT, badge="", footnote="", dim=0.22):
    """The one-question Short card: the photo behind the question, and the question
    over it with no box.

    Main, 2026-12-25, after the first attempt: a rectangle behind the words reads as
    a template pasted on a picture; the photo was dimmed twice; and anything in the
    middle or lower part of the frame sits under YouTube's own Shorts UI. So: a
    gradient scrim from the top, the question in the top third, a shadow on the
    letters, the photo left bright enough to see, and the credit line lifted clear
    of the interface.
    """
    from PIL import ImageEnhance

    W, H = size
    BG = (15, 23, 42)
    src = Path(image_path) if image_path else None
    if src is not None and src.exists():
        base = cover_fit(Image.open(src).convert("RGB"), (W, H))
        base = ImageEnhance.Brightness(base).enhance(1.0 - dim)
        img = base.convert("RGB")
    else:
        img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}

    # gradient scrim: dark at the top where the words sit, gone by 62% of the height
    scrim = Image.new("L", (1, H), 0)
    stop = int(H * 0.62)
    for y in range(H):
        if y < stop:
            scrim.putpixel((0, y), int(205 * (1 - y / stop) ** 1.25))
        else:
            scrim.putpixel((0, y), 0)
    dark = Image.new("RGB", (W, H), (6, 9, 14))
    img = Image.composite(dark, img, scrim.resize((W, H)))
    d = ImageDraw.Draw(img, "RGBA")

    # main, 2026-12-25: the question can take more of the frame width - one line,
    # as large as it fits
    f = fit_font(d, shape(question), font_path, max(28, int(W * 0.108)),
                 W - 2 * int(W * 0.06), min_px=max(22, int(W * 0.045)),
                 direction=DIR.get("direction"))
    lines = wrap(d, shape(question), f, W - 2 * int(W * 0.06))
    line_h = int(f.size * 1.28)
    total = line_h * len(lines)
    y = int(H * 0.16)
    for ln in lines:
        x = W - int(W * 0.07) - d.textlength(ln, font=f)
        # shadow, then the words: readable on a bright photo without a box
        d.text((x + max(1, int(f.size * 0.025)), y + max(1, int(f.size * 0.025))), ln,
               font=f, fill=(0, 0, 0, 150), **DIR)
        d.text((x, y), ln, font=f, fill=(255, 255, 255), **DIR)
        y += line_h

    if badge:
        bf = ImageFont.truetype(str(font_path), max(18, int(W * 0.030)))
        b = shape(badge)
        d.text((W - int(W * 0.07) - d.textlength(b, font=bf), int(H * 0.055)), b,
               font=bf, fill=(34, 197, 94), **DIR)
    if footnote:
        ff = ImageFont.truetype(str(font_path), max(14, int(W * 0.019)))
        ft = shape(footnote)
        fy = int(H * 0.865)
        d.text((int(W * 0.06) + 2, fy + 2), ft, font=ff, fill=(0, 0, 0, 160), **DIR)
        d.text((int(W * 0.06), fy), ft, font=ff, fill=(226, 232, 240), **DIR)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_chart(series, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                  title=None, unit=None, accent=(31, 157, 85), accent_max=(214, 86, 74),
                  card_path=None, footer=None, floor=None):
    """Right-to-left bar chart: label on the reading edge, bar grows leftward.

    series: [{"label": str, "value": number}] - values are drawn to scale against
    the largest one. The largest bar is highlighted so the point is obvious.
    """
    from PIL import ImageEnhance, ImageFilter

    W, H = size
    if card_path:
        base = cover_fit(Image.open(card_path).convert("RGB"), (W, H))
        base = base.filter(ImageFilter.GaussianBlur(radius=max(16, W // 60)))
        img = ImageEnhance.Brightness(base).enhance(0.22).convert("RGB")
    else:
        img = Image.new("RGB", (W, H), (14, 17, 22))
    d = ImageDraw.Draw(img, "RGBA")

    rows = [r for r in series if r.get("label") is not None]
    if not rows:
        raise SystemExit("chart needs at least one row")
    # This used to slice to six and say nothing, which draws a chart that is
    # missing bars while its title still claims to show them all. A series that
    # does not fit is split into two charts by the episode, not truncated here.
    if len(rows) > 6:
        raise SystemExit("chart has %d rows and the primitive draws at most 6: "
                         "split it into two charts" % len(rows))
    vals = [float(r.get("value") or 0) for r in rows]
    top = max(vals) or 1.0
    imax = vals.index(max(vals))
    # A price chart that starts at zero hides the whole story: 2,200 and 3,449
    # draw the same length. `floor` lifts the axis so the differences show, and
    # every bar still prints its own number so the scale cannot mislead.
    base = float(floor) if floor is not None else 0.0
    if base >= top:
        base = 0.0
    span = (top - base) or 1.0

    pad = int(W * 0.06)
    V = 1.0 if W > H else 1.45
    d.rectangle([0, 0, W, int(H * 0.012)], fill=accent)
    y = int(H * 0.10)
    if title:
        size_px = int(max(22, int(W * 0.040)) * V)
        # a scaled-up vertical title can outgrow the frame: shrink it until it fits
        # rather than let it run off the edge
        while size_px > 18:
            tf = ImageFont.truetype(str(font_path), size_px)
            s_ = shape(title)
            if d.textlength(s_, font=tf) <= W - 2 * pad:
                break
            size_px -= 2
        tf = ImageFont.truetype(str(font_path), size_px)
        s_ = shape(title)
        d.text((W - pad - d.textlength(s_, font=tf), y), s_, font=tf, fill=(255, 255, 255))
        y += int(tf.size * 1.6)
    if unit:
        uf = ImageFont.truetype(str(font_path), int(max(16, int(W * 0.020)) * V))
        s_ = shape(unit)
        d.text((W - pad - d.textlength(s_, font=uf), y), s_, font=uf, fill=(168, 176, 188))
        y += int(uf.size * 1.5)

    area_top = y + int(H * 0.03)
    area_bottom = H - int(H * 0.08)
    if footer:
        area_bottom = H - int(H * 0.145)
    gap = int((area_bottom - area_top) / max(1, len(rows)))
    bar_h = int(gap * 0.52)
    label_w = int(W * (0.30 if W > H else 0.34))
    bar_area = W - 2 * pad - label_w
    lf = ImageFont.truetype(str(font_path), int(max(18, int(W * 0.030)) * V))
    vf = ImageFont.truetype(str(font_path), int(max(18, int(W * 0.030)) * V))

    for i, r in enumerate(rows):
        cy = area_top + gap * i + (gap - bar_h) // 2
        tone = r.get("tone")
        if tone == "good":
            col = accent
        elif tone == "bad":
            col = (214, 86, 74)
        elif tone == "flat":
            col = (96, 104, 116)
        else:
            col = accent_max if i == imax else accent
        lab = shape(str(r["label"]))
        d.text((W - pad - d.textlength(lab, font=lf), cy + (bar_h - lf.size) // 2 - int(lf.size * 0.12)),
               lab, font=lf, fill=(255, 255, 255))
        bw = max(int(bar_area * ((vals[i] - base) / span)), int(W * 0.03))
        x1 = W - pad - label_w
        x0 = x1 - bw
        d.rounded_rectangle([x0, cy, x1, cy + bar_h], radius=int(bar_h * 0.18),
                            fill=col + (235,))
        val = r.get("display")
        if val is None:
            v = vals[i]
            val = ("{:,.0f}".format(v)) if abs(v - round(v)) < 0.005 else ("{:,.2f}".format(v))
        s_ = shape(str(val))
        tw = d.textlength(s_, font=vf)
        # the number sits inside the bar so the longest bar can never be clipped
        ty = cy + (bar_h - vf.size) // 2 - int(vf.size * 0.12)
        if tw + int(W * 0.03) <= bw:
            d.text((x0 + int(W * 0.015), ty), s_, font=vf, fill=(255, 255, 255),
                   stroke_width=max(1, W // 900), stroke_fill=(12, 15, 20))
        else:
            d.text((x0 - int(W * 0.012) - tw, ty), s_, font=vf, fill=(255, 255, 255),
                   stroke_width=max(1, W // 900), stroke_fill=(12, 15, 20))

    if footer:
        ff = ImageFont.truetype(str(font_path), int(max(15, int(W * 0.019)) * V))
        s_ = shape(str(footer))
        d.text((W - pad - d.textlength(s_, font=ff), H - int(H * 0.115)),
               s_, font=ff, fill=(150, 158, 170))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def _bands(img, bg=None, tol=18, min_gap=20, min_band=6):
    """Split an image into horizontal content bands separated by empty rows."""
    g = img.convert("RGB")
    w, h = g.size
    px = g.load()
    if bg is None:
        bg = px[2, 2]
    rows = []
    step = max(1, w // 240)
    for y in range(h):
        empty = True
        for x in range(0, w, step):
            r, gg, b = px[x, y]
            if abs(r - bg[0]) > tol or abs(gg - bg[1]) > tol or abs(b - bg[2]) > tol:
                empty = False
                break
        rows.append(empty)
    bands, start, gap = [], None, 0
    for y, empty in enumerate(rows):
        if empty:
            if start is not None:
                gap += 1
                if gap >= min_gap:
                    if y - gap - start >= min_band:
                        bands.append((start, y - gap))
                    start, gap = None, 0
            continue
        if start is None:
            start = y
        gap = 0
    if start is not None and h - start >= min_band:
        bands.append((start, h))
    return bands, bg


def compose_vertical(card_path, out_path, size=(1080, 1920), margin_pct=5.0,
                     bottom_margin_pct=15.0, min_gap_pct=1.6):
    """Re-stack a vertical card's content bands so the frame fills top to bottom.

    The card's own elements (badge, headline, visual, CTA) are kept exactly as
    drawn; only the empty space between them is redistributed, so gaps scale
    with the content instead of sitting where the designer left them.
    """
    src = Image.open(card_path).convert("RGB")
    W, H = size
    if src.size != (W, H):
        src = src.resize((W, H), Image.LANCZOS)
    bands, bg = _bands(src)
    out = Image.new("RGB", (W, H), bg)
    if len(bands) < 2:
        out.paste(src, (0, 0))
        out.save(out_path)
        return out_path

    top_margin = int(H * margin_pct / 100)
    # Shorts puts its title, channel row and buttons over the bottom of the frame
    bottom_margin = int(H * bottom_margin_pct / 100)
    heights = [b - a for a, b in bands]
    content = sum(heights)
    avail = H - top_margin - bottom_margin
    if content >= avail:
        out.paste(src, (0, 0))
        out.save(out_path)
        return out_path

    gaps = len(bands) - 1
    free = max(0, avail - content)
    # even gaps: every element gets the same breathing room, so the frame reads as one design
    gap_list = [free // gaps] * gaps if gaps else []

    y = top_margin
    for i, (a, b) in enumerate(bands):
        out.paste(src.crop((0, a, W, b)), (0, y))
        y += heights[i] + (gap_list[i] if i < gaps else 0)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path)
    return out_path


def _text_width(d, text, font, direction=None):
    try:
        return d.textlength(text, font=font, direction=direction)
    except Exception:
        return d.textlength(text, font=font)


def fit_font(d, text, font_path, size_px, max_width, min_px=14, direction=None):
    """A font size that makes text fit max_width, shrinking before it can overflow.

    The badge is right-aligned at the frame edge, so a long string used to run off
    the left edge of the 9x16 cut (gz-160, 2026-12-15: "نفس السعة بفرق كبير" was
    clipped to "نفس السعة بفرق ك" on the Short). A shorter string would only move
    the failure to the next long one, so the text measures itself instead.
    """
    size = int(size_px)
    floor = max(8, int(min_px))
    while size > floor:
        f = ImageFont.truetype(str(font_path), size)
        if _text_width(d, text, f, direction) <= max_width:
            return f
        size -= max(1, size // 40)
    return ImageFont.truetype(str(font_path), floor)


def assert_card_inside(path, bg, accent_rows=0, margin=2, tol=40):
    """Fail when anything is drawn off the frame edge.

    A card that runs off the edge is a card that ships a clipped word to every
    platform it goes to, and no text check can see it. This reads the finished
    pixels: the outer `margin` columns and rows (below any full-width accent bar)
    must be the background colour.
    """
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    bad = []
    for x in list(range(margin)) + list(range(W - margin, W)):
        for y in range(accent_rows, H):
            r, g, b = px[x, y][:3]
            if abs(r - bg[0]) > tol or abs(g - bg[1]) > tol or abs(b - bg[2]) > tol:
                bad.append((x, y))
                break
    for y in list(range(accent_rows, accent_rows + margin)) + list(range(H - margin, H)):
        for x in range(W):
            r, g, b = px[x, y][:3]
            if abs(r - bg[0]) > tol or abs(g - bg[1]) > tol or abs(b - bg[2]) > tol:
                bad.append((x, y))
                break
    if bad:
        raise RuntimeError("%s: %d element(s) touch the frame edge, first at %s - a card "
                           "must fit inside its frame" % (path, len(bad), bad[0]))
    return True


def compose_listing(img_path, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                    store=None, price=None, was=None, host=None, footer=None,
                    name=None, suffix="EGP", badge=None):
    """A listing card: the retailer's own product image, its price, and where both came from.

    The image fills a white tile the way the shop shows it; the price, the store
    and the page host sit beside it. Nothing here is drawn from memory: every
    number passed in came off that page at a stated read.
    """
    W, H = size
    landscape = W > H
    img = Image.new("RGB", (W, H), (14, 17, 22))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, int(H * 0.012)], fill=(31, 157, 85))

    pad_edge = int(W * 0.05)
    tile = int(H * 0.70) if landscape else int(W * 0.78)
    tx0 = pad_edge if landscape else (W - tile) // 2
    ty0 = (H - tile) // 2 if landscape else int(H * 0.06)
    d.rounded_rectangle([tx0, ty0, tx0 + tile, ty0 + tile], radius=int(tile * 0.04),
                        fill=(255, 255, 255))
    try:
        art = Image.open(img_path).convert("RGB")
    except Exception:
        art = None
    if art is not None:
        inner = int(tile * 0.88)
        scale = min(inner / art.width, inner / art.height)
        art = art.resize((max(1, int(art.width * scale)), max(1, int(art.height * scale))),
                         Image.LANCZOS)
        img.paste(art, (tx0 + (tile - art.width) // 2, ty0 + (tile - art.height) // 2))

    if landscape:
        right = W - pad_edge
        y = ty0 + int(tile * 0.02)
        f_store = ImageFont.truetype(str(font_path), max(24, int(W * 0.040)))
        f_price = ImageFont.truetype(str(font_path), max(40, int(W * 0.090)))
        f_was = ImageFont.truetype(str(font_path), max(18, int(W * 0.030)))
        f_small = ImageFont.truetype(str(font_path), max(16, int(W * 0.020)))
    else:
        right = W - int(W * 0.08)
        y = ty0 + tile + int(H * 0.030)
        f_store = ImageFont.truetype(str(font_path), max(26, int(W * 0.062)))
        f_price = ImageFont.truetype(str(font_path), max(40, int(W * 0.115)))
        f_was = ImageFont.truetype(str(font_path), max(20, int(W * 0.040)))
        f_small = ImageFont.truetype(str(font_path), max(16, int(W * 0.030)))

    def put(text, font, fill, gap=1.0, strike=False):
        nonlocal y
        s_ = shape(str(text))
        d.text((right, y), s_, font=font, fill=fill, anchor="ra")
        box = d.textbbox((right, y), s_, font=font, anchor="ra")
        if strike:
            mid = (box[1] + box[3]) // 2
            d.line([box[0], mid, box[2], mid], fill=fill, width=max(2, font.size // 20))
        y = box[3] + int(font.size * 0.28 * gap)

    if store:
        put(store, f_store, (255, 255, 255), 1.0)
    if name:
        put(name, f_was, (186, 194, 206), 1.1)
    if price is not None:
        # the number and the word are drawn as separate runs: mixing Latin digits
        # with an Arabic word in one string breaks the joining and the dots
        put("{:,.0f}".format(price), f_price, (31, 157, 85), 0.35)
        if suffix:
            f_suf = ImageFont.truetype(str(font_path), max(16, int(f_price.size * 0.42)))
            put(suffix, f_suf, (120, 200, 160), 1.0)
    if was is not None:
        put("{:,.0f}".format(was), f_was, (140, 148, 160), 1.0, strike=True)
    if host:
        put(host, f_small, (150, 158, 170), 1.0)

    if badge and landscape:
        # the vertical card has no clear corner above the product tile, so the
        # accent bar alone carries the channel there
        f_badge = ImageFont.truetype(str(font_path), max(18, int(W * 0.026)))
        d.text((W - pad_edge, int(H * 0.030)), shape(str(badge)), font=f_badge,
               fill=(34, 197, 94), anchor="rt",
               **({"direction": "rtl"} if HAVE_RAQM else {}))

    if footer:
        f_foot = ImageFont.truetype(str(font_path), max(15, int(W * 0.019)))
        s_ = shape(str(footer))
        d.text((W - pad_edge, H - int(H * 0.075)), s_, font=f_foot, fill=(150, 158, 170),
               anchor="ra")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path



def compose_grid_card(thumb, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                      number="", caption="", note="", badge="", label="", footnote=""):
    """One grid for every card: image on top, the number huge, the caption under it.

    Marwan, 2026-12-18: every card must sit on the same grid so that when the card
    changes the viewer sees only the number change, not a new design. The number is
    drawn alone in the headline and sized to the frame; the words live under it.
    """
    W, H = size
    landscape = W > H
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}
    BG, GREEN, WHITE, MUTED = (15, 23, 42), (34, 197, 94), (255, 255, 255), (203, 213, 225)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * (0.045 if landscape else 0.060))

    f_label = ImageFont.truetype(str(font_path), max(15, int(W * (0.016 if landscape else 0.026))))
    lab = shape(str(label))
    lb = d.textbbox((0, 0), lab, font=f_label)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    cpx, cpy = int(f_label.size * 0.55), int(f_label.size * 0.40)
    d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                        radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
    d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_label, fill=(4, 33, 15), **DIR)

    f_badge = ImageFont.truetype(str(font_path), max(20, int(W * (0.026 if landscape else 0.044))))
    f_badge = fit_font(d, shape(str(badge)), font_path, f_badge.size,
                       W - pad - (pad + lw + 2 * cpx) - int(W * 0.03),
                       min_px=max(14, int(W * 0.018)), direction=DIR.get("direction"))
    d.text((W - pad, pad), shape(str(badge)), font=f_badge, fill=GREEN, anchor="ra", **DIR)

    if landscape:
        tile_w, tile_h = int(W * 0.30), int(H * 0.66)
        ix = W - pad - tile_w
        text_w = ix - 2 * pad
        cx = pad + text_w // 2
    else:
        tile_w, tile_h = int(W * 0.58), int(H * 0.26)
        ix = (W - tile_w) // 2
        text_w = W - 2 * pad
        cx = W // 2

    # a number and a sentence are not the same type: the number is sized to the
    # frame, a phrase gets a fixed, smaller size and never grows to fill it
    # (Marwan, 2026-12-18: "سيناريو" came out at number size and read as a title)
    _is_num = any(ch.isdigit() for ch in str(number)) and not any(
        "\u0600" <= ch <= "\u06FF" for ch in str(number))
    _target = (int(H * (0.34 if landscape else 0.23)) if _is_num
               else int(W * (0.052 if landscape else 0.082)))
    f_num = fit_font(d, shape(str(number)), font_path, _target, text_w,
                     min_px=int(W * 0.05), direction=DIR.get("direction"))
    f_cap = fit_font(d, shape(str(caption)), font_path,
                     int(W * (0.030 if landscape else 0.050)), text_w,
                     min_px=max(16, int(W * 0.024)), direction=DIR.get("direction"))
    nb = d.textbbox((0, 0), shape(str(number)), font=f_num, **DIR)
    cb = d.textbbox((0, 0), shape(str(caption)), font=f_cap, **DIR)
    num_h, cap_h = nb[3] - nb[1], cb[3] - cb[1]
    g2 = int(num_h * 0.16)
    if landscape:
        block_h = num_h + g2 + cap_h
        top = (H - block_h) // 2
        iy = (H - tile_h) // 2
    else:
        g1 = int(H * 0.050)
        block_h = tile_h + g1 + num_h + g2 + cap_h
        iy = max(int(H * 0.075), int((H * 0.120 + H * 0.950) / 2 - block_h / 2))
        top = iy + tile_h + g1

    d.rounded_rectangle([ix, iy, ix + tile_w, iy + tile_h], radius=int(tile_w * 0.05),
                        fill=(255, 255, 255))
    try:
        art = Image.open(thumb).convert("RGB")
        inner_w, inner_h = int(tile_w * 0.88), int(tile_h * 0.88)
        sc = min(inner_w / art.width, inner_h / art.height)
        art = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))), Image.LANCZOS)
        img.paste(art, (ix + (tile_w - art.width) // 2, iy + (tile_h - art.height) // 2))
    except Exception:
        pass

    d.text((cx, top - nb[1]), shape(str(number)), font=f_num, fill=WHITE, anchor="ma", **DIR)
    d.text((cx, top + num_h + g2 - cb[1]), shape(str(caption)), font=f_cap, fill=MUTED,
           anchor="ma", **DIR)
    if note:
        f_note = fit_font(d, shape(str(note)), font_path, int(f_cap.size * 0.72), text_w,
                          min_px=max(13, int(W * 0.018)), direction=DIR.get("direction"))
        d.text((cx, top + num_h + g2 + cap_h + int(f_note.size * 0.55)),
               shape(str(note)), font=f_note, fill=(148, 163, 184), anchor="ma", **DIR)

    if footnote:
        f_foot = ImageFont.truetype(str(font_path), max(14, int(W * (0.015 if landscape else 0.024))))
        d.text((W - pad, H - int(H * (0.055 if landscape else 0.040))), shape(str(footnote)),
               font=f_foot, fill=MUTED, anchor="ra", **DIR)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_spec(image_path, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                 headline="", bullets=(), thumb=None, badge="إزاي تختار",
                 label="مراجعة مواصفات - مش تجربة عملية",
                 footnote="دي أرقام الشركة وصفحات المتاجر، مش قياسي"):
    """One finished card per line: badge, honesty label, headline, up to four bullets.

    The words come from the line being spoken; nothing here is invented. The card
    is drawn whole and held for that line's voiceover, which is the channel's
    card_hold look. image_path may be None for a text-only card, which then sets
    its type larger so the frame is not half empty.
    """
    W, H = size
    landscape = W > H
    # an RTL paragraph keeps the first thing said at the right edge: without it a
    # line that opens with digits ("1,999 بقى 2,200") comes out reversed
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}
    BG, GREEN, WHITE, MUTED = (15, 23, 42), (34, 197, 94), (255, 255, 255), (203, 213, 225)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")

    has_img = image_path is not None and Path(image_path).exists()
    # a small fixed product thumbnail on every card: a text-only frame with one
    # flat background is what made the first cost-of-use cut feel static
    has_thumb = thumb is not None and Path(thumb).exists()
    if has_thumb:
        # the unified grid replaces the old layout entirely: one card = image,
        # number, caption, footer, in the same places on every card
        return compose_grid_card(thumb, out_path, size=size, font_path=font_path,
                                 number=headline, caption=(bullets[0] if bullets else ""),
                                 note=(bullets[1] if len(bullets) > 1 else ""),
                                 badge=badge, label=label, footnote=footnote)
    pad = int(W * (0.055 if landscape else 0.065))

    def font(frac, floor, mult=1.0):
        return ImageFont.truetype(str(font_path), max(floor, int(W * frac * mult)))

    f_badge = font(0.030 if landscape else 0.050, 20)
    # the badge is right-aligned at the frame edge: measure it and shrink
    # before it can run off the left edge of the 9x16 cut
    f_badge = fit_font(d, shape(str(badge)), font_path, f_badge.size, W - 2 * pad,
                       min_px=max(14, int(W * 0.020)), direction=DIR.get("direction"))
    f_label = font(0.018 if landscape else 0.029, 15)
    _hm = 1.0 if has_img else 1.40
    _bm = 1.0 if has_img else 1.26
    if has_thumb:
        # the thumbnail is small, so the words take the frame: a 9x16 card whose
        # text sits in the middle third wastes the tallest thing we have
        _hm, _bm = (1.25, 1.20) if landscape else (2.05, 1.75)
    f_head = font(0.044 if landscape else 0.066, 30, _hm)
    f_bul = font(0.027 if landscape else 0.040, 20, _bm)
    f_foot = font(0.017 if landscape else 0.025, 14)

    def balance(lines):
        if len(lines) > 1 and len(lines[-1].split()) == 1 and len(lines[-2].split()) > 2:
            words = lines[-2].split()
            lines[-2] = " ".join(words[:-1])
            lines[-1] = words[-1] + " " + lines[-1]
        return lines

    if has_thumb and landscape:
        text_w = int(W * 0.62)
    elif has_thumb:
        text_w = W - 2 * pad
    else:
        text_w = (W - 2 * pad) if not landscape else (int(W * 0.44) if has_img else int(W * 0.80))
    head_lines = balance(wrap(d, str(headline), f_head, text_w, direction=DIR.get("direction")))
    bul_blocks = [balance(wrap(d, str(b), f_bul, text_w - int(f_bul.size * 1.6),
                              direction=DIR.get("direction"))) for b in list(bullets)[:4]]
    line_gap = int(f_head.size * 0.34)
    bul_gap = int(f_bul.size * 0.62)
    block_h = len(head_lines) * (f_head.size + line_gap)
    for bl in bul_blocks:
        block_h += len(bl) * (f_bul.size + line_gap) + bul_gap

    if landscape:
        col_right = (W - pad - int(H * 0.56) - int(W * 0.035)) if has_img else (W - pad)
        top = int(H * 0.215) if has_img else max(int(H * 0.20), int((H - block_h) / 2))
    else:
        col_right = W - pad
        top = int(H * 0.115) + f_label.size * 2
        if not has_img:
            top = max(top, int((H * 0.86 - block_h) / 2))

    # honesty label, top left. An empty label means no chip at all (the
    # one-question Short main asked for on 2026-12-25): draw nothing, not an empty
    # green pill.
    lab = shape(str(label))
    lb = d.textbbox((0, 0), lab, font=f_label)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    cpx, cpy = int(f_label.size * 0.55), int(f_label.size * 0.40)
    if lab.strip():
        d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                            radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
        d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_label, fill=(4, 33, 15), **DIR)
    else:
        lw = 0

    # the badge is right-aligned at the same edge as the headline, and it must
    # never run into the honesty chip on the left: a long badge drawn green over
    # the green chip reads as a clipped word (gz-160, 2026-12-15). Fit it into the
    # room the chip leaves before drawing it.
    pill_right = pad + lw + 2 * cpx + int(W * 0.020)
    f_badge = fit_font(d, shape(str(badge)), font_path, f_badge.size,
                       max(int(W * 0.06), W - pad - pill_right),
                       min_px=max(14, int(W * 0.018)), direction=DIR.get("direction"))
    # the badge is right-aligned at the same edge as the headline; when their
    # columns overlap, the headline starts under the badge's ink, never on it
    bb = d.textbbox((0, 0), shape(str(badge)), font=f_badge, anchor="rt", **DIR)
    badge_left = W - pad - (bb[2] - bb[0])
    if badge_left < col_right:
        top = max(top, int(H * 0.030) + (bb[3] - bb[1]) + int(f_badge.size * 0.45))
    y = top
    for ln in head_lines:
        d.text((col_right, y), shape(ln), font=f_head, fill=WHITE, anchor="ra", **DIR)
        y += f_head.size + line_gap
    y += int(f_bul.size * 0.35)
    for bl in bul_blocks:
        first = True
        for ln in bl:
            d.text((col_right - int(f_bul.size * 1.55), y), shape(ln), font=f_bul, fill=MUTED,
                   anchor="ra", **DIR)
            if first:
                r = max(5, int(f_bul.size * 0.17))
                cy = y + int(f_bul.size * 0.52)
                cx = col_right - int(f_bul.size * 0.55)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREEN)
                first = False
            y += f_bul.size + line_gap
        y += bul_gap
    text_bottom = y

    if has_img:
        if landscape:
            tile = int(H * 0.56)
            tx0, ty0 = W - pad - tile, int(H * 0.17)
        else:
            room = int(H * 0.88) - text_bottom - int(H * 0.03)
            tile = min(int(W * 0.62), room)
            tx0, ty0 = (W - tile) // 2, text_bottom + int(H * 0.03)
            if tile < int(W * 0.26):
                tile = 0
        if tile:
            d.rounded_rectangle([tx0, ty0, tx0 + tile, ty0 + tile],
                                radius=int(tile * 0.045), fill=(255, 255, 255))
            try:
                art = Image.open(image_path).convert("RGB")
                inner = int(tile * 0.86)
                sc = min(inner / art.width, inner / art.height)
                art = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))),
                                 Image.LANCZOS)
                img.paste(art, (tx0 + (tile - art.width) // 2, ty0 + (tile - art.height) // 2))
            except Exception:
                pass

    if has_thumb:
        tile = int(W * (0.150 if landscape else 0.215))
        if landscape:
            tx0, ty0 = pad, H - int(H * 0.16) - tile
        else:
            tx0, ty0 = pad, H - int(H * 0.075) - tile
        ty0 = min(ty0, H - int(H * 0.055) - tile)
        d.rounded_rectangle([tx0, ty0, tx0 + tile, ty0 + tile],
                            radius=int(tile * 0.06), fill=(255, 255, 255))
        try:
            art = Image.open(thumb).convert("RGB")
            inner = int(tile * 0.86)
            sc = min(inner / art.width, inner / art.height)
            art = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))),
                             Image.LANCZOS)
            img.paste(art, (tx0 + (tile - art.width) // 2, ty0 + (tile - art.height) // 2))
        except Exception:
            pass

    if footnote:
        # see topic_package.fact_card: an Arabic label plus a Latin source in one
        # string get reordered, so the two runs are drawn separately
        fy = H - int(H * (0.075 if landscape else 0.055))
        lab, sep, rest = str(footnote).partition(":")
        if sep and __import__("re").search(r"[\u0600-\u06FF]", lab) and rest.strip():
            lab_s = shape(lab + ":")
            d.text((W - pad, fy), lab_s, font=f_foot, fill=(140, 150, 168), anchor="ra", **DIR)
            lw = d.textlength(lab_s, font=f_foot, direction=DIR.get("direction"))
            d.text((W - pad - int(lw) - int(f_foot.size * 0.45), fy), shape(rest.strip()),
                   font=f_foot, fill=(140, 150, 168), anchor="ra", **DIR)
        else:
            d.text((W - pad, fy), shape(str(footnote)), font=f_foot, fill=(140, 150, 168), anchor="ra", **DIR)

    # the channel mark goes last so the product tile never clips it
    d.text((W - pad, int(H * 0.030)), shape(str(badge)), font=f_badge, fill=GREEN,
           anchor="rt", **DIR)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    assert_card_inside(out_path, BG)
    return out_path


def compose_cover(image_path, out_path, size=(1280, 720), font_path=FONT_DEFAULT,
                  badge="إزاي تختار", label="مراجعة مواصفات - مش تجربة عملية",
                  fill=False,
                  product="", line1="", line2="",
                  footnote="دي أرقام الشركة وصفحات المتاجر، مش قياسي"):
    """The episode cover, composed for a thumbnail and not for a card.

    Same palette, same fonts, same honesty chip, same footnote as every card in
    the episode - but the sizes are chosen for 168x94 in a feed, not for a
    full-screen hold: two readable lines, the product named small, the product
    shot big, and nothing else. A card is not a thumbnail; this is the card look
    at thumbnail scale.
    """
    W, H = size
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}
    BG, GREEN, WHITE, MUTED = (15, 23, 42), (34, 197, 94), (255, 255, 255), (203, 213, 225)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")

    # Marawan 2026-12-23: a safe margin of at least 60 px on every side, and no
    # glyph may touch the edge. The text block is right-aligned against the
    # product tile, so it grows leftward into the space it actually has.
    pad = max(60, int(W * 0.045))
    tile = int(H * 0.74)
    tx0 = W - pad - tile - 2
    ty0 = int(H * 0.13)
    col_w = tx0 - pad - int(W * 0.03)

    def fit(text, start, floor, max_w):
        size_ = start
        while size_ > floor:
            f = ImageFont.truetype(str(font_path), size_)
            if d.textlength(shape(text), font=f, direction=DIR.get("direction")) <= max_w:
                return f
            size_ -= 2
        return ImageFont.truetype(str(font_path), floor)

    f_name = fit(product, int(H * 0.062), int(H * 0.034), col_w)
    f_l1 = fit(line1, int(H * 0.160), int(H * 0.070), col_w)
    f_l2 = fit(line2, int(H * 0.200), int(H * 0.080), col_w)
    f_chip = ImageFont.truetype(str(font_path), max(12, int(H * 0.026)))
    f_mark = ImageFont.truetype(str(font_path), max(14, int(H * 0.036)))
    f_foot = ImageFont.truetype(str(font_path), max(11, int(H * 0.022)))

    # honesty chip, top left - brand work, so it stays small. A fact episode has
    # nothing to be honest about buying, so an empty label draws no chip at all
    # (Marawan 2026-12-23: the cover gets filled, not decorated with empty boxes).
    lab = shape(str(label))
    if lab.strip():
        lb = d.textbbox((0, 0), lab, font=f_chip)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        cpx, cpy = int(f_chip.size * 0.55), int(f_chip.size * 0.40)
        d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                            radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
        d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_chip, fill=(4, 33, 15), **DIR)

    # product shot: the only thing that says "an object you can buy"
    d.rounded_rectangle([tx0, ty0, tx0 + tile, ty0 + tile],
                        radius=int(tile * 0.05), fill=(255, 255, 255))
    try:
        art = Image.open(image_path).convert("RGB")
        if fill:
            # a photograph, not a product on white: crop it to the tile so the
            # frame is filled edge to edge and no white band shows
            side = min(art.width, art.height)
            art = art.crop(((art.width - side) // 2, (art.height - side) // 2,
                            (art.width - side) // 2 + side, (art.height - side) // 2 + side))
            art = art.resize((tile, tile), Image.LANCZOS)
            mask = Image.new("L", (tile, tile), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1],
                                                   radius=int(tile * 0.05), fill=255)
            img.paste(art, (tx0, ty0), mask)
        else:
            inner = int(tile * 0.97)
            sc = min(inner / art.width, inner / art.height)
            art = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))), Image.LANCZOS)
            img.paste(art, (tx0 + (tile - art.width) // 2, ty0 + (tile - art.height) // 2))
    except Exception:
        pass

    # the three text lines, optically centred against the product tile.
    # A font's point size is not the height it draws: Arabic ascenders and the
    # hamza below the line reach past it, and stepping y by f.size overlapped
    # the big second line with the first (gz-007, 2026-12-28, «الكبيرة أرخص؟»
    # sitting on «في اللتر بس»). Advance by the glyph box the line actually
    # draws, and take the taller of that and the point size.
    def advance(text, font):
        box = d.textbbox((0, 0), shape(text), font=font, **DIR)
        # the drawn box plus a little leading: two Arabic lines at these sizes
        # touch without it
        return int(max(font.size, box[3] - box[1]) * 1.15)

    gap1, gap2 = int(H * 0.034), int(H * 0.024)
    h_name, h_l1, h_l2 = advance(product, f_name), advance(line1, f_l1), advance(line2, f_l2)
    block = h_name + gap1 + h_l1 + gap2 + h_l2
    y = ty0 + max(0, (tile - block) // 2)

    xr = tx0 - int(W * 0.02)
    d.text((xr, y), shape(product), font=f_name, fill=(226, 232, 240), anchor="ra", **DIR)
    y += h_name + gap1
    d.text((xr, y), shape(line1), font=f_l1, fill=WHITE, anchor="ra", **DIR)
    y += h_l1 + gap2
    d.text((xr, y), shape(line2), font=f_l2, fill=GREEN, anchor="ra", **DIR)

    # Marawan 2026-12-23: no sources line on a cover. Sources live in the description.
    if str(footnote or "").strip():
        d.text((W - pad, H - int(H * 0.045)), shape(str(footnote)), font=f_foot,
               fill=(140, 150, 168), anchor="ra", **DIR)
    d.text((W - pad, pad), shape(str(badge)), font=f_mark, fill=GREEN,
           anchor="rt", **DIR)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_cover_vertical(image_path, out_path, size=(1080, 1920), font_path=FONT_DEFAULT,
                           badge="إزاي تختار", label="مراجعة مواصفات - مش تجربة عملية",
                           fill=False,
                           product="", line1="", line2="",
                           footnote="دي أرقام الشركة وصفحات المتاجر، مش قياسي"):
    """The cover, re-stacked for a 9:16 frame.

    Same palette, fonts, honesty chip and footnote as compose_cover - but the
    bands are stacked instead of split left/right, and the bottom 15% of the
    frame stays clear because Shorts draws its own controls there.
    """
    W, H = size
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}
    BG, GREEN, WHITE = (15, 23, 42), (34, 197, 94), (255, 255, 255)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * 0.06)

    def fit(text, start, floor, max_w):
        size_ = start
        while size_ > floor:
            f = ImageFont.truetype(str(font_path), size_)
            if d.textlength(shape(text), font=f, direction=DIR.get("direction")) <= max_w:
                return f
            size_ -= 2
        return ImageFont.truetype(str(font_path), floor)

    f_name = fit(product, int(H * 0.028), int(H * 0.018), W - 2 * pad)
    f_l1 = fit(line1, int(H * 0.064), int(H * 0.040), W - 2 * pad)
    f_l2 = fit(line2, int(H * 0.082), int(H * 0.044), W - 2 * pad)
    f_chip = ImageFont.truetype(str(font_path), max(18, int(H * 0.013)))
    f_mark = ImageFont.truetype(str(font_path), max(18, int(H * 0.014)))
    f_foot = ImageFont.truetype(str(font_path), max(16, int(H * 0.011)))

    # honesty chip top left, badge top right - the same corners as the 16:9 cover
    lab = shape(str(label))
    if lab.strip():
        lb = d.textbbox((0, 0), lab, font=f_chip)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        cpx, cpy = int(f_chip.size * 0.55), int(f_chip.size * 0.40)
        d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                            radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
        d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_chip, fill=(4, 33, 15), **DIR)
    d.text((W - pad, pad), shape(str(badge)), font=f_mark, fill=GREEN, anchor="ra", **DIR)

    # the product shot: the only thing that says "an object you can buy"
    tile = int(W * 0.72)
    tx0 = (W - tile) // 2
    ty0 = int(H * 0.09)
    d.rounded_rectangle([tx0, ty0, tx0 + tile, ty0 + tile], radius=int(tile * 0.06),
                        fill=(255, 255, 255))
    try:
        art = Image.open(image_path).convert("RGB")
        if fill:
            # a photograph, not a product on white: crop it to the tile so the
            # frame is filled edge to edge and no white band shows
            side = min(art.width, art.height)
            art = art.crop(((art.width - side) // 2, (art.height - side) // 2,
                            (art.width - side) // 2 + side, (art.height - side) // 2 + side))
            art = art.resize((tile, tile), Image.LANCZOS)
            mask = Image.new("L", (tile, tile), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile - 1, tile - 1],
                                                   radius=int(tile * 0.05), fill=255)
            img.paste(art, (tx0, ty0), mask)
        else:
            inner = int(tile * 0.97)
            sc = min(inner / art.width, inner / art.height)
            art = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))), Image.LANCZOS)
            img.paste(art, (tx0 + (tile - art.width) // 2, ty0 + (tile - art.height) // 2))
    except Exception:
        pass

    # the three lines, stacked under the shot and centred as one block
    gap1, gap2 = int(H * 0.020), int(H * 0.014)
    block = f_name.size + gap1 + f_l1.size + gap2 + f_l2.size
    top = ty0 + tile
    bottom = H - int(H * 0.22)
    y = top + max(int(H * 0.02), (bottom - top - block) // 2)
    for text, font, fill, gap in ((product, f_name, (226, 232, 240), gap1),
                                  (line1, f_l1, WHITE, gap2),
                                  (line2, f_l2, GREEN, gap2)):
        s_ = shape(text)
        tw = d.textlength(s_, font=font, direction=DIR.get("direction"))
        d.text(((W + tw) // 2, y), s_, font=font, fill=fill, anchor="ra", **DIR)
        y += font.size + gap

    d.text((W - pad, H - int(H * 0.175)), shape(str(footnote)), font=f_foot,
           fill=(140, 150, 168), anchor="ra", **DIR)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def compose_pairs(out_path, size=(1080, 1920), font_path=FONT_DEFAULT, headline="", subtitle="",
                  items=(), badge="إزاي تختار", label="مراجعة مواصفات - مش تجربة عملية",
                  footnote="دي أرقام الشركة وصفحات المتاجر، مش قياسي"):
    """One comparison in one frame: a headline and two large tiles.

    A bullet list leaves a 9:16 frame half empty when the card's whole point is a
    pair - which model is banned and which is not, one power bank and where it
    goes. The tiles carry the words at the size they deserve. Same palette, chip,
    badge and footnote as compose_spec, and the footnote sits above the bottom
    band so Shorts' own controls never cover it.
    """
    W, H = size
    DIR = {"direction": "rtl"} if HAVE_RAQM else {}
    BG, WHITE, MUTED = (15, 23, 42), (255, 255, 255), (203, 213, 225)
    GREEN, RED, SLATE = (34, 197, 94), (214, 86, 74), (148, 163, 184)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * 0.065)
    d.rectangle([0, 0, W, int(H * 0.012)], fill=GREEN)

    f_label = ImageFont.truetype(str(font_path), max(15, int(W * 0.029)))
    f_badge = ImageFont.truetype(str(font_path), max(18, int(W * 0.036)))
    f_head = ImageFont.truetype(str(font_path), max(30, int(W * 0.075)))
    f_sub = ImageFont.truetype(str(font_path), max(18, int(W * 0.032)))
    f_code = ImageFont.truetype(str(font_path), max(40, int(W * 0.135)))
    f_txt = ImageFont.truetype(str(font_path), max(20, int(W * 0.045)))
    f_foot = ImageFont.truetype(str(font_path), max(14, int(W * 0.024)))

    # honesty chip top left, badge top right - the same corners as every other card
    lab = shape(str(label))
    lb = d.textbbox((0, 0), lab, font=f_label)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    cpx, cpy = int(f_label.size * 0.55), int(f_label.size * 0.40)
    d.rounded_rectangle([pad, pad, pad + lw + 2 * cpx, pad + lh + 2 * cpy],
                        radius=int((lh + 2 * cpy) * 0.30), fill=GREEN)
    d.text((pad + cpx - lb[0], pad + cpy - lb[1]), lab, font=f_label, fill=(4, 33, 15), **DIR)
    d.text((W - pad, pad), shape(str(badge)), font=f_badge, fill=GREEN, anchor="ra", **DIR)

    y = int(H * 0.105)
    for ln in wrap(d, str(headline), f_head, W - 2 * pad, direction=DIR.get("direction")):
        d.text((W - pad, y), shape(ln), font=f_head, fill=WHITE, anchor="ra", **DIR)
        y += int(f_head.size * 1.30)
    if subtitle:
        for ln in wrap(d, str(subtitle), f_sub, W - 2 * pad, direction=DIR.get("direction")):
            d.text((W - pad, y), shape(ln), font=f_sub, fill=MUTED, anchor="ra", **DIR)
            y += int(f_sub.size * 1.35)
    y = max(y + int(H * 0.03), int(H * 0.26))

    tiles = list(items)[:2]
    gap = int(H * 0.030)
    bottom = int(H * 0.80)
    tile_h = int((bottom - y - gap * (len(tiles) - 1)) / max(1, len(tiles)))
    inner = int(W * 0.05)
    for it in tiles:
        tone = {"bad": RED, "good": GREEN}.get(it.get("tone"), SLATE)
        d.rounded_rectangle([pad, y, W - pad, y + tile_h], radius=int(W * 0.035), fill=(26, 34, 51))
        # the reading edge carries the colour, the way the bullets carry the dot
        d.rounded_rectangle([W - pad - int(W * 0.012), y + int(tile_h * 0.12),
                             W - pad, y + tile_h - int(tile_h * 0.12)],
                            radius=int(W * 0.006), fill=tone)
        code = str(it.get("code") or "").strip()
        label_txt = str(it.get("label") or "")
        cy = y + int(tile_h * 0.15)
        if code:
            d.text((W - pad - inner, cy), code, font=f_code, fill=WHITE, anchor="ra")
            cy += int(f_code.size * 1.18)
            d.text((W - pad - inner, cy), shape(label_txt), font=f_txt, fill=tone, anchor="ra", **DIR)
        else:
            for ln in wrap(d, shape(label_txt), f_code, W - 2 * pad - inner,
                           direction=DIR.get("direction")):
                d.text((W - pad - inner, cy), ln, font=f_code, fill=WHITE, anchor="ra", **DIR)
                cy += int(f_code.size * 1.15)
        y += tile_h + gap

    d.text((W - pad, H - int(H * 0.175)), shape(str(footnote)), font=f_foot,
           fill=(140, 150, 168), anchor="ra", **DIR)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def edge_violation(path, margin=60, bg=(15, 23, 42), tol=28):
    """Return the first border band that carries ink, or None when the edges are clear."""
    from PIL import Image
    img = Image.open(path).convert("RGB")
    W, H = img.size
    px = img.load()
    def ink(x, y):
        r, g, b = px[x, y]
        return abs(r - bg[0]) > tol or abs(g - bg[1]) > tol or abs(b - bg[2]) > tol
    for y in range(H):
        for x in range(margin):
            if ink(x, y): return "left"
        for x in range(W - margin, W):
            if ink(x, y): return "right"
    for x in range(W):
        for y in range(margin):
            if ink(x, y): return "top"
        for y in range(H - margin, H):
            if ink(x, y): return "bottom"
    return None


def rtl_order_ok(font_path=None, size=80):
    """Draw a reference line and prove the first word lands on the right."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(str(font_path or FONT_DEFAULT), size)
    words = ["واحد", "اتنين", "تلاتة"]
    line = " ".join(words)
    img = Image.new("RGB", (size * 12, size * 3), (0, 0, 0))
    d = ImageDraw.Draw(img)
    kw = {"direction": "rtl"} if HAVE_RAQM else {}
    d.text((img.width - 10, 10), shape(line), font=f, fill=(255, 255, 255), anchor="ra", **kw)
    px = img.load()
    cols = [x for x in range(img.width) for y in range(0, img.height, 2) if px[x, y] != (0, 0, 0)]
    if not cols:
        return False, "nothing drawn"
    span = (min(cols), max(cols))
    img2 = Image.new("RGB", (size * 12, size * 3), (0, 0, 0))
    d2 = ImageDraw.Draw(img2)
    d2.text((img.width - 10, 10), shape(words[0]), font=f, fill=(255, 255, 255), anchor="ra", **kw)
    px2 = img2.load()
    first = [x for x in range(img2.width) for y in range(0, img2.height, 2) if px2[x, y] != (0, 0, 0)]
    if not first:
        return False, "first word drew nothing"
    return (max(first) >= span[1] - 4), "first word right edge %d, line right edge %d" % (max(first), span[1])
