#!/usr/bin/env python3
"""Compile a template + episode content into the shot list render.py consumes.

templates/ describe a content type, episodes/<ep>/content.json supplies the words,
pictures and voice, and this turns the two into episodes/<ep>/episode.json
(absolute scene times + audio clips) which render.py already renders.

  python3 tools/compile.py --episode proof_quick
  python3 tools/compile.py --episode proof_quick --check
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# primitives render/render.py can actually draw
RENDERABLE = {"card_hold", "caption_overlay", "split_screen", "dialogue_split", "quote", "chart", "broll_cutaway", "vertical_fill"}
ROLE_AR = {"reviewer": "مراجع", "advisor": "مستشار", "expert": "خبير",
           "buyer": "مشتري", "seller": "بائع", "presenter": "مقدّم"}
CANVAS = {"16x9": (1920, 1080), "9x16": (1080, 1920), "1x1": (1080, 1080)}

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textcard  # noqa: E402


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("ffprobe failed on %s: %s" % (path, out.stderr.strip()[:200]))
    return float(out.stdout.strip())


def content_slots_lines(pkg):
    """The clip keys the package speaks, in scene order.

    Keyed off the voice list, not off narration.json: a package can speak more
    clips than narration has lines (ep11 has 62 clips and 49 lines), and the
    Short has to index the scenes the renderer will actually build. The key of
    audio/07.m4a and audio/00_opening.m4a is "07" and "00".
    """
    cpath = pkg / "content.json"
    if not cpath.exists():
        return []
    voice = json.loads(cpath.read_text(encoding="utf-8")).get("slots", {}).get("voice") or []
    keys = []
    for v in voice:
        stem = os.path.basename(str(v)).rsplit(".", 1)[0]
        m = re.match(r"(\d+)", stem)
        keys.append(m.group(1) if m else stem)
    return keys


def expand(values, n):
    if not isinstance(values, list):
        values = [values]
    if not values:
        raise SystemExit("empty slot")
    return [values[min(i, len(values) - 1)] for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--template", default="")
    ap.add_argument("--shape", default="16x9")
    ap.add_argument("--shapes", default="", help="comma list, default: --shape only")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    pkg = ROOT / "episodes" / args.episode
    content_path = pkg / "content.json"
    if not content_path.exists():
        raise SystemExit("missing %s" % content_path.relative_to(ROOT))
    content = json.loads(content_path.read_text(encoding="utf-8"))

    template_id = args.template or content.get("template")
    tpl_path = ROOT / "templates" / (template_id + ".json")
    if not tpl_path.exists():
        raise SystemExit("unknown template: %s" % template_id)
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))

    unsupported = [p for p in tpl["primitives"] if p not in RENDERABLE]
    if unsupported:
        print("template %s uses primitives the renderer does not have yet: %s"
              % (template_id, ", ".join(unsupported)))
        print("refusing to compile something that would not render")
        sys.exit(2)

    slots = content.get("slots", {})
    for s in tpl["slots"]:
        if s.get("required", True) and s["id"] not in slots:
            raise SystemExit("content is missing required slot '%s'" % s["id"])

    character = content.get("character") or "garrabtha_narrator"
    if not (ROOT / "characters" / (character + ".json")).exists():
        raise SystemExit("unknown character: %s" % character)

    voice_files = slots["voice"] if isinstance(slots["voice"], list) else [slots["voice"]]
    durations = [probe(pkg / v) for v in voice_files]
    cards = expand(slots["card"], len(voice_files)) if "card" in slots else [None] * len(voice_files)

    # the shot that carries the caption, if the template has one
    shot = (next((sh for sh in tpl["shots"] if sh.get("text_from")), None)
            or next((sh for sh in tpl["shots"] if sh.get("source_b")), None)
            or tpl["shots"][0])
    caption_slot = shot.get("text_from")
    captions = expand(slots[caption_slot], len(voice_files)) if caption_slot and caption_slot in slots else None
    split_slot = shot.get("source_b")
    cards_b = expand(slots[split_slot], len(voice_files)) if split_slot and split_slot in slots else None
    font = ROOT / "fonts" / tpl.get("style", {}).get("font", "Cairo-ExtraBold.ttf")

    quotes = expand(slots["quote"], len(voice_files)) if "quote" in slots else None
    broll = expand(slots["broll"], len(voice_files)) if "broll" in slots else None
    chart_data = None
    card_text = None
    if "card_text" in slots:
        # one finished card per line, drawn from that line's own words; a null
        # entry means this line already has a price card or a chart
        ct = slots["card_text"]
        card_text = ct if isinstance(ct, list) else [ct] * len(voice_files)
    if "chart_data" in slots:
        cd = slots["chart_data"]
        # per-line when every entry is a chart spec (a row list, or a dict with
        # "series") or an explicit null meaning "this line is a plain card"
        per_line = bool(cd) and all(
            e is None or isinstance(e, list) or (isinstance(e, dict) and "series" in e)
            for e in cd)
        chart_data = cd if per_line else [cd] * len(voice_files)
    vertical_fill = "vertical_fill" in tpl["primitives"]
    dialogue = "dialogue_split" in tpl["primitives"]
    prof_a = prof_b = None
    if dialogue:
        for sid in ("speaker_a", "speaker_b"):
            if sid not in slots:
                raise SystemExit("dialogue template needs slot '%s'" % sid)
        cj = []
        for sid in ("speaker_a", "speaker_b"):
            cp = ROOT / "characters" / (str(slots[sid]) + ".json")
            if not cp.exists():
                raise SystemExit("unknown character: %s" % slots[sid])
            c = json.loads(cp.read_text(encoding="utf-8"))
            cj.append({"name": c.get("name", {}).get("ar", c["id"]),
                       "role": ROLE_AR.get(c.get("archetype", ""), "")})
        prof_a, prof_b = cj
        if "lines" not in slots:
            raise SystemExit("dialogue template needs a 'lines' slot")
        dlines = slots["lines"] if isinstance(slots["lines"], list) else [slots["lines"]]
        speakers = slots.get("speakers") or ["a" if i % 2 == 0 else "b" for i in range(len(dlines))]
        if len(dlines) != len(voice_files):
            raise SystemExit("dialogue needs one voice clip per line (%d lines, %d clips)"
                             % (len(dlines), len(voice_files)))

    shapes = [sh.strip() for sh in (args.shapes or args.shape).split(",") if sh.strip()]
    declared = tpl.get("shapes") or []
    if declared:
        # never build a shape the template does not declare: a vertical card has no 16:9 cut
        kept = [sh for sh in shapes if sh in declared]
        shapes = kept or [declared[0]]
    variants = {}
    for shape in shapes:
        canvas = CANVAS.get(shape, (1920, 1080))
        # a card slot may name one art file per shape: cards/base_{shape}.png
        shape_cards = [(c.replace("{shape}", shape) if isinstance(c, str) else c) for c in cards]
        shape_cards_b = ([(c.replace("{shape}", shape) if isinstance(c, str) else c)
                          for c in cards_b] if cards_b else None)
        scenes, clips, t = [], [], 0.0
        for i, v in enumerate(voice_files):
            d = durations[i]
            source = shape_cards[i]
            if vertical_fill and shape == "9x16":
                source = "build/%s_vert_%02d.png" % (shape, i)
                textcard.compose_vertical(pkg / shape_cards[i], pkg / source, size=canvas)
            elif chart_data and chart_data[i]:
                spec = chart_data[i]
                if isinstance(spec, dict) and "series" in spec:
                    rows = spec["series"]
                    c_title = spec.get("title", slots.get("chart_title"))
                    c_unit = spec.get("unit", slots.get("chart_unit"))
                    c_footer = spec.get("footer", slots.get("chart_footer"))
                    c_floor = spec.get("floor", slots.get("chart_floor"))
                else:
                    rows, c_title, c_unit = spec, slots.get("chart_title"), slots.get("chart_unit")
                    c_footer, c_floor = slots.get("chart_footer"), slots.get("chart_floor")
                source = "build/%s_chart_%02d.png" % (shape, i)
                textcard.compose_chart(rows, pkg / source, size=canvas, font_path=font,
                                       title=c_title, unit=c_unit, footer=c_footer,
                                       floor=c_floor,
                                       card_path=(pkg / shape_cards[i]) if shape_cards[i] else None)
            elif card_text and card_text[i] and card_text[i].get("kind") == "pairs":
                spec = card_text[i]
                source = "build/%s_pairs_%02d.png" % (shape, i)
                textcard.compose_pairs(
                    pkg / source, size=canvas, font_path=font,
                    headline=spec.get("headline", ""),
                    subtitle=spec.get("subtitle", ""),
                    items=spec.get("items") or [],
                    badge=slots.get("badge") or "إزاي تختار",
                    label=slots.get("spec_label") or "مراجعة مواصفات - مش تجربة عملية",
                    footnote=spec.get("footnote") or slots.get("spec_footnote"))
            elif card_text and card_text[i]:
                spec = card_text[i]
                source = "build/%s_spec_%02d.png" % (shape, i)
                spec_img = spec.get("image")
                textcard.compose_spec(
                    (pkg / spec_img) if spec_img else None,
                    pkg / source, size=canvas, font_path=font,
                    headline=spec.get("headline", ""),
                    bullets=spec.get("bullets") or [],
                    thumb=(pkg / spec["thumb"]) if spec.get("thumb") else None,
                    badge=slots.get("badge") or "إزاي تختار",
                    label=slots.get("spec_label") or "مراجعة مواصفات - مش تجربة عملية",
                    footnote=spec.get("footnote") or slots.get("spec_footnote"))
            elif quotes:
                source = "build/%s_quote_%02d.png" % (shape, i)
                textcard.compose_quote(pkg / shape_cards[i], str(quotes[i]), pkg / source,
                                       size=canvas, font_path=font,
                                       attribution=slots.get("attribution")
                                       or content.get("channel_handle"))
            elif dialogue:
                source = "build/%s_dlg_%02d.png" % (shape, i)
                textcard.compose_dialogue(prof_a, prof_b, pkg / source, str(dlines[i]),
                                          speaker=speakers[i], size=canvas, font_path=font)
            elif cards_b:
                source = "build/%s_split_%02d.png" % (shape, i)
                textcard.compose_split(pkg / shape_cards[i], pkg / shape_cards_b[i], pkg / source,
                                       size=canvas, font_path=font,
                                       label_a=slots.get("label_a"), label_b=slots.get("label_b"),
                                       caption=(str(captions[i]) if captions else None))
            elif captions and str(captions[i]).strip():
                source = "build/%s_cap_%02d.png" % (shape, i)
                textcard.compose(pkg / shape_cards[i], str(captions[i]), pkg / source,
                                 font_path=font, size=canvas)
            shot_id = tpl["shots"][0]["id"]
            if broll and broll[i]:
                # card for the first beat, then the cutaway carries the rest of the line
                lead = round(min(2.5, max(1.2, d * 0.35)), 3)
                scenes.append({"start": round(t, 3), "end": round(t + lead, 3), "source": source,
                               "template": template_id, "shot": shot_id,
                               "character": character, "motion": "hold"})
                scenes.append({"start": round(t + lead, 3), "end": round(t + d, 3),
                               "source": broll[i], "template": template_id,
                               "shot": shot_id + "_broll", "character": character,
                               "motion": "hold"})
            else:
                scenes.append({"start": round(t, 3), "end": round(t + d, 3), "source": source,
                               "template": template_id, "shot": shot_id,
                               "character": character, "motion": "hold"})
            # start/end are offsets INSIDE this clip's own file, not positions on
            # the episode timeline: render.py trims each input with them before
            # concatenating, so absolute positions would trim the audio to nothing.
            clips.append({"file": v, "start": 0.0, "end": round(d, 3),
                          "character": character})
            t += d
        variants[shape] = {"scenes": scenes, "audio": {"clips": clips}}
        print("template %s -> %d scenes, %.1fs total, shape %s"
              % (template_id, len(scenes), t, shape))

    # ---- the Short: a real cut, not the long video squeezed into a phone.
    # episodes/<ep>/short.json names the lines it keeps, in order, and the cut is
    # built out of the 9:16 scenes that already exist for those lines. A Short has
    # to be short: a 285-second vertical is not a Short, whatever shape it is.
    short_path = pkg / "short.json"
    if short_path.exists() and "9x16" in variants:
        spec = json.loads(short_path.read_text(encoding="utf-8"))
        keep = [str(c) for c in spec.get("clips") or []]
        order = sorted(content_slots_lines(pkg),
                       key=lambda k: int(k) if str(k).isdigit() else 0)
        base = variants["9x16"]
        picked_scenes, picked_clips, t2 = [], [], 0.0
        for key in keep:
            if key not in order:
                raise SystemExit("short.json names clip %s and the episode has no such line" % key)
            i = order.index(key)
            if i >= len(base["scenes"]):
                raise SystemExit("short.json clip %s has no scene" % key)
            sc = dict(base["scenes"][i])
            dur = float(sc["end"]) - float(sc["start"])
            sc["start"], sc["end"] = round(t2, 3), round(t2 + dur, 3)
            picked_scenes.append(sc)
            cl = dict(base["audio"]["clips"][i])
            cl["start"], cl["end"] = 0.0, round(dur, 3)
            picked_clips.append(cl)
            t2 += dur
        limit = float(spec.get("max_seconds") or 60)
        if t2 > limit:
            print("REFUSING: the Short is %.1fs and the limit is %.0fs - drop a line from short.json"
                  % (t2, limit))
            sys.exit(2)
        variants["short"] = {"scenes": picked_scenes, "audio": {"clips": picked_clips}}
        print("short cut: %d of %d lines, %.1fs" % (len(keep), len(order), t2))

    episode = {"slug": args.episode, "channel": content.get("channel", "ezaytekhtar"),
               "fps": tpl.get("fps", 25), "motion_default": "hold",
               "variants": variants}

    if args.check:
        return
    out = pkg / "episode.json"
    out.write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote %s" % out.relative_to(ROOT))


if __name__ == "__main__":
    main()
