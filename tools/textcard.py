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


def compose_chart(series, out_path, size=(1920, 1080), font_path=FONT_DEFAULT,
                  title=None, unit=None, accent=(31, 157, 85), accent_max=(229, 185, 44),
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

    rows = [r for r in series if r.get("label") is not None][:6]
    if not rows:
        raise SystemExit("chart needs at least one row")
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
    d.rectangle([0, 0, W, int(H * 0.012)], fill=accent)
    y = int(H * 0.10)
    if title:
        tf = ImageFont.truetype(str(font_path), max(22, int(W * 0.040)))
        s_ = shape(title)
        d.text((W - pad - d.textlength(s_, font=tf), y), s_, font=tf, fill=(255, 255, 255))
        y += int(tf.size * 1.6)
    if unit:
        uf = ImageFont.truetype(str(font_path), max(16, int(W * 0.020)))
        s_ = shape(unit)
        d.text((W - pad - d.textlength(s_, font=uf), y), s_, font=uf, fill=(168, 176, 188))
        y += int(uf.size * 1.5)

    area_top = y + int(H * 0.03)
    area_bottom = H - int(H * 0.08)
    if footer:
        area_bottom = H - int(H * 0.145)
    gap = int((area_bottom - area_top) / max(1, len(rows)))
    bar_h = int(gap * 0.52)
    label_w = int(W * 0.30)
    bar_area = W - 2 * pad - label_w
    lf = ImageFont.truetype(str(font_path), max(18, int(W * 0.030)))
    vf = ImageFont.truetype(str(font_path), max(18, int(W * 0.030)))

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
        ff = ImageFont.truetype(str(font_path), max(15, int(W * 0.019)))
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
