#!/usr/bin/env python3
"""Validate the repo's data files: templates/, characters/, channels/, episodes/*/episode.json.

Standard library only. This is a lightweight check of the same rules the JSON
Schemas in docs/schema/ describe, plus the cross-file references (a template id,
a character id, an asset path) that JSON Schema alone cannot check.

  python3 tools/validate_repo.py
Exits non-zero on any problem.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# primitives render/render.py can actually draw today
RENDERABLE = {"card_hold", "caption_overlay", "split_screen", "dialogue_split", "quote", "chart", "broll_cutaway", "vertical_fill"}
errors, warnings = [], []


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        errors.append("%s: not valid JSON (%s)" % (path.relative_to(ROOT), e))
        return None


def need(d, key, typ, where):
    if key not in d:
        errors.append("%s: missing required key '%s'" % (where, key))
        return None
    v = d[key]
    if typ and not isinstance(v, typ):
        errors.append("%s: '%s' should be %s" % (where, key, typ.__name__))
        return None
    return v


def collect(folder):
    out = {}
    for p in sorted((ROOT / folder).glob("*.json")):
        d = load(p)
        if d is None:
            continue
        where = "%s/%s" % (folder, p.name)
        if d.get("id") != p.stem:
            errors.append("%s: id '%s' must equal file name '%s'" % (where, d.get("id"), p.stem))
        out[p.stem] = d
    return out


def asset_ok(rel):
    return (ROOT / rel).exists()


templates = collect("templates")
characters = collect("characters")
channels = collect("channels")

for tid, t in templates.items():
    where = "templates/%s.json" % tid
    need(t, "version", int, where)
    need(t, "title", dict, where)
    shapes = need(t, "shapes", list, where) or []
    for s in shapes:
        if s not in ("16x9", "9x16", "1x1"):
            errors.append("%s: unknown shape '%s'" % (where, s))
    slots = {s.get("id") for s in (need(t, "slots", list, where) or []) if isinstance(s, dict)}
    shots = need(t, "shots", list, where) or []
    if not shots:
        errors.append("%s: needs at least one shot" % where)
    for sh in shots:
        src = sh.get("source", "")
        if src and "/" not in src and src not in slots:
            errors.append("%s: shot '%s' uses unknown slot '%s'" % (where, sh.get("id"), src))
        if src and "/" in src and not asset_ok(src):
            errors.append("%s: shot '%s' asset missing: %s" % (where, sh.get("id"), src))
        sb = sh.get("source_b")
        if sb:
            if "/" not in sb and sb not in slots:
                errors.append("%s: shot '%s' uses unknown slot '%s'" % (where, sh.get("id"), sb))
            if "/" in sb and not asset_ok(sb):
                errors.append("%s: shot '%s' asset missing: %s" % (where, sh.get("id"), sb))
        tf = sh.get("text_from")
        if tf and tf not in slots:
            errors.append("%s: shot '%s' text_from unknown slot '%s'" % (where, sh.get("id"), tf))
    status = t.get("status")
    if status not in ("defined", "rendered"):
        errors.append("%s: status must be defined or rendered" % where)
    prims = t.get("primitives") or []
    if not prims:
        errors.append("%s: needs at least one primitive" % where)
    if status == "rendered" and any(pr not in RENDERABLE for pr in prims):
        errors.append("%s: marked rendered but uses primitives the renderer does not have: %s"
                      % (where, ", ".join(pr for pr in prims if pr not in RENDERABLE)))
    style = need(t, "style", dict, where) or {}
    font = style.get("font")
    if font and not ((ROOT / "fonts" / font).exists() or asset_ok(font)):
        warnings.append("%s: font '%s' not found in fonts/" % (where, font))

for cid, c in characters.items():
    where = "characters/%s.json" % cid
    need(c, "version", int, where)
    need(c, "name", dict, where)
    voice = need(c, "voice", dict, where) or {}
    if voice.get("kind") not in ("recorded", "tts"):
        errors.append("%s: voice.kind must be recorded or tts" % where)
    look = need(c, "look", dict, where) or {}
    av = look.get("avatar")
    if av and not asset_ok(av):
        errors.append("%s: avatar asset missing: %s" % (where, av))

for cid, c in characters.items():
    if c.get("status") not in ("defined", "rendered"):
        errors.append("characters/%s.json: status must be defined or rendered" % cid)

for chid, ch in channels.items():
    where = "channels/%s.json" % chid
    need(ch, "version", int, where)
    need(ch, "name", str, where)
    look = need(ch, "look", dict, where) or {}
    for key in ("logo", "cover_16x9", "cover_9x16"):
        if look.get(key) and not asset_ok(look[key]):
            errors.append("%s: %s asset missing: %s" % (where, key, look[key]))
    dt = look.get("default_template")
    if dt and dt not in templates:
        errors.append("%s: default_template '%s' not found in templates/" % (where, dt))
    dc = look.get("default_character")
    if dc and dc not in characters:
        errors.append("%s: default_character '%s' not found in characters/" % (where, dc))
    up = need(ch, "upload", dict, where) or {}
    if up.get("provider") not in ("youtube",):
        errors.append("%s: upload.provider must be youtube" % where)

for ep_path in sorted((ROOT / "episodes").glob("*/episode.json")):
    ep = load(ep_path)
    if ep is None:
        continue
    where = str(ep_path.relative_to(ROOT))
    pkg = ep_path.parent
    slug = need(ep, "slug", str, where)
    if slug and slug != pkg.name:
        errors.append("%s: slug '%s' must equal folder name '%s'" % (where, slug, pkg.name))
    ch = ep.get("channel")
    if ch and ch not in channels:
        errors.append("%s: channel '%s' not found in channels/" % (where, ch))
    variants = ep.get("variants")
    if not isinstance(variants, dict) or not variants:
        if "scenes" in ep:
            # legacy single-variant package (demo): validate its one shape
            warnings.append("%s: legacy format without variants, treated as 16x9" % where)
            variants = {"16x9": {"scenes": ep.get("scenes", []), "audio": {"file": ep.get("audio")}}}
        else:
            errors.append("%s: needs a variants block" % where)
            variants = {}
    for vname, v in variants.items():
        vw = "%s[%s]" % (where, vname)
        scenes = need(v, "scenes", list, vw) or []
        if not scenes:
            errors.append("%s: no scenes" % vw)
        last = 0.0
        for i, sc in enumerate(scenes):
            sw = "%s scene %d" % (vw, i)
            if "end" not in sc:
                errors.append("%s: missing 'end'" % sw)
                continue
            st = float(sc.get("start", last))
            if st < last - 0.01:
                errors.append("%s: start %.2f overlaps previous end %.2f" % (sw, st, last))
            if float(sc["end"]) <= st:
                errors.append("%s: end must be after start" % sw)
            last = float(sc["end"])
            src = sc.get("source", "")
            # build/ is written by tools/compile.py at render time, not committed
            if src.startswith("build/"):
                continue
            if src and not (pkg / src).exists() and not asset_ok(src):
                errors.append("%s: source missing: %s" % (sw, src))
            tpl = sc.get("template")
            if tpl and tpl not in templates:
                errors.append("%s: template '%s' not found" % (sw, tpl))
            chr_id = sc.get("character")
            if chr_id and chr_id not in characters:
                errors.append("%s: character '%s' not found" % (sw, chr_id))
        audio = need(v, "audio", dict, vw) or {}
        for c in audio.get("clips", []) or []:
            f = c.get("file", "")
            if f and not (pkg / f).exists():
                errors.append("%s: audio clip missing: %s" % (vw, f))
        if audio.get("file") and not (pkg / audio["file"]).exists():
            errors.append("%s: audio file missing: %s" % (vw, audio["file"]))

for w in warnings:
    print("warn: " + w)
for e in errors:
    print("error: " + e)
print("templates=%d characters=%d channels=%d episodes=%d"
      % (len(templates), len(characters), len(channels),
         len(list((ROOT / "episodes").glob("*/episode.json")))))
print("OK" if not errors else "%d error(s)" % len(errors))
sys.exit(1 if errors else 0)
