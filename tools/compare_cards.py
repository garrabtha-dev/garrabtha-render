#!/usr/bin/env python3
"""Draw the comparison cards for a two-listing episode: two columns, side by side.

Main's note on ez-152 (2026-12-19): every card was one line of words on an empty
frame - «تردد الشاشة», «واي فاي بس» - which is a topic, not an information. In a
seven-minute video that tells the viewer «nothing here» every nine seconds. The
card that carries a comparison has to carry it: both products, both numbers, the
gap on the same line.

A spec row is {"label": "الشاشة", "a": "8.7 بوصة", "b": "8.7 بوصة"} and every
value in it was read off the listing pages. A row with a different value in the
two columns is drawn with the accent, so the eye lands on the difference.

  python3 tools/compare_cards.py --episode ez-152
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "fonts" / "Cairo-ExtraBold.ttf"
BG, GREEN, WHITE, MUTED, DIM = (15, 23, 42), (34, 197, 94), (255, 255, 255), (203, 213, 225), (120, 130, 150)
SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}


def fit(img_path, box):
    im = Image.open(img_path).convert("RGB")
    w, h = im.size
    s = min(box[0] / w, box[1] / h)
    return im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)


def draw_card(spec, out_path, size, badge, label, footnote, imgs, ep=None):
    W, H = size
    land = W > H
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img, "RGBA")
    pad = int(W * (0.035 if land else 0.05))
    f_label = ImageFont.truetype(str(FONT), max(14, int(W * (0.014 if land else 0.022))))
    f_badge = ImageFont.truetype(str(FONT), max(16, int(W * (0.018 if land else 0.028))))
    f_name = ImageFont.truetype(str(FONT), max(18, int(W * (0.021 if land else 0.032))))
    f_row = ImageFont.truetype(str(FONT), max(16, int(W * (0.019 if land else 0.028))))
    f_head = ImageFont.truetype(str(FONT), max(22, int(W * (0.030 if land else 0.042))))
    tw = d.textlength(label, font=f_label)
    d.rounded_rectangle([pad, pad - 6, pad + tw + 24, pad + f_label.size + 12], radius=12, fill=GREEN)
    d.text((pad + 12, pad), label, font=f_label, fill=(4, 33, 15))
    bw = d.textlength(badge, font=f_badge)
    d.text((W - pad - bw, pad), badge, font=f_badge, fill=GREEN)

    top = pad + int(f_label.size * 1.9)
    head = spec.get("headline") or ""
    if head:
        hw = d.textlength(head, font=f_head)
        d.text(((W - hw) / 2, top), head, font=f_head, fill=WHITE)
        top += int(f_head.size * 1.85)

    col_gap = int(W * 0.02)
    col_w = (W - 2 * pad - col_gap) // 2
    img_h = int(H * (0.26 if land else 0.18))
    for i, key in enumerate(("a", "b")):
        x = pad + i * (col_w + col_gap)
        d.rounded_rectangle([x, top, x + col_w, top + img_h], radius=18, fill=(248, 250, 252))
        p = imgs.get(key)
        if p and ep is not None:
            p = Path(ep) / p
        if p and Path(p).exists():
            th = fit(p, (col_w - 24, img_h - 24))
            img.paste(th, (x + (col_w - th.size[0]) // 2, top + (img_h - th.size[1]) // 2))
        nm = spec.get("names", {}).get(key, "")
        f = f_name
        while d.textlength(nm, font=f) > col_w and f.size > 12:
            f = ImageFont.truetype(str(FONT), f.size - 1)
        d.text((x + col_w - d.textlength(nm, font=f), top + img_h + 10), nm, font=f, fill=MUTED)
    y = top + img_h + int(f_name.size * 2.2)

    rows = spec.get("rows") or []
    row_h = int(f_row.size * 2.05)
    if not land:
        row_h = int(f_row.size * 2.5)
        y = top + int((H - pad - int(H * 0.05) - top - row_h * len(rows)) * 0.45)
    while rows and y + row_h * len(rows) > H - pad - int(H * 0.05):
        row_h -= 2
        if row_h < int(f_row.size * 1.25):
            break
    for r in rows:
        diff = str(r.get("a")) != str(r.get("b"))
        if diff:
            d.rounded_rectangle([pad - 6, y - 4, W - pad + 6, y + row_h - 6], radius=10, fill=(24, 40, 62))
        d.text((pad, y + 2), r.get("label", ""), font=f_row, fill=DIM if not diff else MUTED)
        va, vb = str(r.get("a", "")), str(r.get("b", ""))
        d.text((pad + col_w - d.textlength(va, font=f_row), y + 2), va, font=f_row,
               fill=WHITE if diff else MUTED)
        d.text((W - pad - d.textlength(vb, font=f_row), y + 2), vb, font=f_row,
               fill=GREEN if diff else MUTED)
        y += row_h
    if footnote:
        f_fn = ImageFont.truetype(str(FONT), max(12, int(W * 0.013)))
        d.text((pad, H - pad - f_fn.size), footnote, font=f_fn, fill=MUTED)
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
    for key, spec in sorted(lc["cards"].items()):
        if not spec.get("rows"):
            continue
        for shape, size in SHAPES.items():
            draw_card(spec, ep / "cards" / ("%s_%s.png" % (key, shape)), size,
                      lc.get("badge", ""), lc.get("label", ""), lc.get("footnote", ""), imgs, ep=ep)
            made += 1
    print("drew %d comparison cards for %s" % (made, a.episode))


if __name__ == "__main__":
    main()
