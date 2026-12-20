#!/usr/bin/env python3
"""Draw the comparison cards for a two-listing episode: two columns, side by side.

Main's note on ez-152 (2026-12-19): every card was one line of words on an empty
frame - «تردد الشاشة», «واي فاي بس» - which is a topic, not an information. In a
seven-minute video that tells the viewer «nothing here» every nine seconds. The
card that carries a comparison has to carry it: both products, both numbers, the
gap on the same line.

Main's second note (2026-12-19, 22:45) added four rules that are now built in:
  1. the product photo sits whole inside its white box, never cut, never outside;
  2. a differing row prints the gap itself («+1,000 جنيه») - a number the viewer
     has to subtract is not a number the viewer remembers;
  3. a chip row states what the device does («واي فاي فقط»), not a remark;
  4. six spec rows per card, and the headline is small enough to leave room for
     the sixth.

A spec row is {"label": "الشاشة", "a": "8.7 بوصة", "b": "8.7 بوصة"} and every
value in it was read off the listing pages. The column "a" is the first product
(right side), "b" the second (left side). A row whose two values differ gets the
accent and its gap in words.

  python3 tools/compare_cards.py --episode ez-152
"""
import argparse, json, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
BG, GREEN, WHITE, MUTED, DIM = (15, 23, 42), (34, 197, 94), (255, 255, 255), (203, 213, 225), (120, 130, 150)
CARD_WHITE, CARD_EDGE = (255, 255, 255), (222, 228, 236)
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
MAX_ROWS = 6
# a value with no unit of its own takes the unit of its row label
UNIT_BY_LABEL = {"السعر": "جنيه", "البطارية": "مللي أمبير", "الوزن": "جم", "التردد": "هرتز"}
# only a real unit makes a gap printable: a model token («Helio G85») or a
# version word («أندرويد 14») is not a quantity the viewer can subtract.
UNIT_WORDS = {"جنيه", "جيجا", "ميجا", "جم", "هرتز", "بوصة", "مللي أمبير", "واط", "ساعة", "بكسل"}


def trimmed(img_path):
    """Open a product photo and crop it to the product, so the paste never shows
    the photo's own uneven white margins."""
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    g = im.convert("L")
    px = g.load()
    xs, ys = [], []
    for y in range(0, h, 3):
        for x in range(0, w, 3):
            if px[x, y] < 240:
                xs.append(x)
                ys.append(y)
    if not xs:
        return im
    pad = int(min(w, h) * 0.02)
    box = (max(0, min(xs) - pad), max(0, min(ys) - pad), min(w, max(xs) + pad), min(h, max(ys) + pad))
    return im.crop(box)


def fit(img_path, box):
    im = trimmed(img_path)
    w, h = im.size
    s = min(box[0] / w, box[1] / h)
    return im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)


def parse_value(v):
    """(number, unit) for a value that carries one number, else (None, '')."""
    v = str(v).strip()
    if "×" in v:
        return None, ""
    m = re.search(r"[\d][\d,]*(?:\.\d+)?", v)
    if not m:
        return None, ""
    try:
        n = float(m.group(0).replace(",", ""))
    except ValueError:
        return None, ""
    unit = (v[:m.start()] + " " + v[m.end():]).strip(" .،")
    return n, unit


def fmt_num(n):
    return "{:,}".format(int(n)) if abs(n - int(n)) < 1e-9 else ("{:,}".format(n))


def gap_text(row):
    """The gap between the two columns, as the words a viewer would repeat."""
    na, ua = parse_value(row.get("a", ""))
    nb, ub = parse_value(row.get("b", ""))
    if na is None or nb is None or na == nb:
        return None
    label = row.get("label", "")
    unit = ua or ub or UNIT_BY_LABEL.get(label, "")
    if unit not in UNIT_WORDS:
        return None  # a version number or a model code has no gap worth printing
    d = nb - na
    side = "b" if d > 0 else "a"
    return ("+", fmt_num(abs(d)), unit), side


def fitted_font(d, text, font, max_w):
    while d.textlength(text, font=font) > max_w and font.size > 12:
        font = ImageFont.truetype(str(FONT), font.size - 1)
    return font


def draw_card(spec, out_path, size, badge, label, footnote, imgs, ep=None):
    W, H = size
    land = W > H
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * (0.035 if land else 0.05))
    f_label = ImageFont.truetype(str(FONT), max(14, int(W * (0.014 if land else 0.022))))
    f_badge = ImageFont.truetype(str(FONT), max(16, int(W * (0.018 if land else 0.028))))
    f_name = ImageFont.truetype(str(FONT), max(18, int(W * (0.019 if land else 0.028))))
    f_row = ImageFont.truetype(str(FONT), max(16, int(W * (0.0215 if land else 0.032))))
    f_head = ImageFont.truetype(str(FONT), max(20, int(W * (0.026 if land else 0.038))))
    f_gap = ImageFont.truetype(str(FONT), max(14, int(f_row.size * 0.82)))
    f_fn = ImageFont.truetype(str(FONT), max(12, int(W * 0.013)))

    tw = d.textlength(label, font=f_label)
    d.rounded_rectangle([pad, pad - 6, pad + tw + 24, pad + f_label.size + 12], radius=12, fill=GREEN)
    d.text((pad + 12, pad), label, font=f_label, fill=(4, 33, 15))
    bw = d.textlength(badge, font=f_badge)
    d.text((W - pad - bw, pad), badge, font=f_badge, fill=GREEN)

    top = pad + int(f_label.size * 1.9)
    head = spec.get("headline") or ""
    if head:
        hw = d.textlength(head, font=f_head)
        # the headline is the card's title: its own line, a clear gap under it, and
        # the two product photos start below both (main, 2026-12-19 23:56)
        d.text((W / 2, top + f_head.size), head, font=f_head, fill=WHITE, anchor="ms")
        top += int(f_head.size * 1.45) + int(H * (0.02 if land else 0.012))

    single = bool(spec.get("single"))
    col_gap = int(W * 0.02)
    col_w = (W - 2 * pad - col_gap) // 2
    has_img = any(imgs.get(k) for k in ("a", "b"))
    img_h = int(H * (0.285 if land else 0.30)) if (has_img and not single) else 0
    inset = int(col_w * 0.05)
    for i, key in enumerate(() if single else ("a", "b")):
        x = pad + i * (col_w + col_gap)
        d.rounded_rectangle([x, top, x + col_w, top + img_h], radius=18, fill=CARD_WHITE,
                            outline=CARD_EDGE, width=2)
        p = imgs.get(key)
        if p and ep is not None:
            p = Path(ep) / p
        if p and Path(p).exists():
            box_w, box_h = col_w - 2 * inset, img_h - 2 * inset
            th = fit(p, (box_w, box_h))
            img.paste(th, (x + (col_w - th.size[0]) // 2, top + (img_h - th.size[1]) // 2))
        nm = spec.get("names", {}).get(key, "")
        f = f_name
        while d.textlength(nm, font=f) > col_w and f.size > 12:
            f = ImageFont.truetype(str(FONT), f.size - 1)
        d.text((x + col_w, top + img_h + 8 + f.size), nm, font=f, fill=MUTED, anchor="rs")

    names_bottom = top + img_h + int(f_name.size * 2.0) + int(f_row.size * 0.45)
    rows = (spec.get("rows") or [])[:(8 if single else MAX_ROWS)]
    if single and len(rows) > 6:
        f_row = ImageFont.truetype(str(FONT), max(14, int(f_row.size * 0.78)))
    fn_h = f_fn.size * 2 if footnote else 0
    avail = H - pad - int(H * 0.04) - fn_h - names_bottom
    row_h = int(min(avail / max(1, len(rows)), f_row.size * (4.2 if land else 3.2)))
    y = names_bottom + int((avail - row_h * len(rows)) * 0.5)

    single = bool(spec.get("single"))
    active = spec.get("active")
    for ri, r in enumerate(rows):
        if single:
            hot = (active is not None and ri == active)
            if hot:
                d.rounded_rectangle([pad - 6, y - 2, W - pad + 6, y + row_h - 2], radius=10, fill=(24, 40, 62))
            base = y + row_h * 0.5 + f_row.size * 0.36
            d.text((pad, base), r.get("label", ""), font=f_row, fill=MUTED if hot else DIM, anchor="ls")
            d.text((W - pad, base), "\u200e" + str(r.get("a", "")), font=f_row,
                   fill=GREEN if hot else WHITE, anchor="rs")
            y += row_h
            continue
        diff = str(r.get("a")) != str(r.get("b"))
        if diff:
            d.rounded_rectangle([pad - 6, y - 2, W - pad + 6, y + row_h - 2], radius=10, fill=(24, 40, 62))
        label_txt = r.get("label", "")
        base = y + row_h * 0.5 + f_row.size * 0.36
        d.text((pad, base), label_txt, font=f_row,
               fill=DIM if not diff else MUTED, anchor="ls")
        if diff:
            g = gap_text(r)
            if g:
                parts, side = g
                col = GREEN if side == "b" else WHITE
                gx = pad + d.textlength(label_txt, font=f_row) + int(f_row.size * 0.8)
                gy = base
                for part in parts:
                    d.text((gx, gy), part, font=f_gap, fill=col, anchor="ls")
                    gx += d.textlength(part, font=f_gap) + int(f_gap.size * (0.10 if part == "+" else 0.18))
        va, vb = str(r.get("a", "")), str(r.get("b", ""))
        d.text((pad + col_w, base), va, font=fitted_font(d, va, f_row, col_w * 0.95),
               fill=WHITE if diff else MUTED, anchor="rs")
        d.text((W - pad, base), vb, font=fitted_font(d, vb, f_row, col_w * 0.95),
               fill=GREEN if diff else MUTED, anchor="rs")
        y += row_h

    if footnote:
        d.text((pad, H - pad - f_fn.size * 0.15), footnote, font=f_fn, fill=MUTED, anchor="ls")
    img.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    lc = json.loads((ep / "lines_cards.json").read_text(encoding="utf-8"))
    imgs = lc.get("images") or {}
    (ep / "cards").mkdir(exist_ok=True)
    made = 0
    specs = {k: v for k, v in lc["cards"].items() if v.get("rows") or v.get("table") or v.get("cmp")}
    for key, spec in sorted(specs.items()):
        spec = spec.get("cmp") or spec
        if spec.get("table"):
            tb = spec["table"]
            spec = {"headline": tb.get("headline", ""), "single": True, "active": tb.get("active"),
                    "names": {}, "rows": [{"label": r[0], "a": r[1], "b": ""} for r in tb["rows"]]}
        if spec.get("rows") and isinstance(spec["rows"][0], (list, tuple)):
            spec["rows"] = [{"label": r[0], "a": r[1], "b": (r[2] if len(r) > 2 else "")} for r in spec["rows"]]
        if not spec.get("rows"):
            continue
        for shape, size in SHAPES.items():
            draw_card(spec, ep / "cards" / ("%s_%s.png" % (key, shape)), size,
                      lc.get("badge", ""), lc.get("label", ""), lc.get("footnote", ""), imgs, ep=ep)
            made += 1
    print("drew %d comparison cards for %s" % (made, a.episode))


if __name__ == "__main__":
    main()
