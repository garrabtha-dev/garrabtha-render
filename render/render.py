#!/usr/bin/env python3
"""Render one episode package into the channel's two deliverables.

    python3 render/render.py --package episodes/ep2 --out out

A package is a folder with episode.json plus its cards, audio and (optionally)
fonts. Two shapes come out: <slug>_16x9.mp4 and <slug>_9x16.mp4.

How the channel's episodes are actually built (ep2, the reference): the Arabic
is baked into finished card PNGs; the video is those cards held for measured
windows over the voiceover clips; the audio is normalised to I=-16, TP=-1.5,
LRA=11. This renderer does exactly that, in one encode per shape.

episode.json
------------
{
  "slug": "ep2",
  "fps": 25,
  "audio": {"clips": [{"file": "audio_m4a/p01.m4a", "start": 0.0, "end": 37.227}, ...]},
  "scenes": [{"start": 0.0, "end": 9.307, "source": "images/cards_long/L01a.png"}, ...],
  "subtitles": [{"start": 0.0, "end": 5.0, "text": "..."}],   # optional
  "burn_subtitles": false,                                     # optional, default false
  "motion_default": "hold"
}

- audio may instead be {"file": "audio_m4a/short.m4a"} for a single continuous take.
- a scene may add "motion": zoom_in | zoom_out | pan_left | pan_right | pan_up,
  and "fit": cover | contain_blur (for stills that are not already the canvas shape).
- subtitles are only burned when "burn_subtitles" is true. The live episodes have
  none: their Arabic is in the cards.

Pure Python standard library + ffmpeg/ffprobe.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FPS_DEFAULT = 25
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

CANVASES = {
    "16x9": {"w": 1920, "h": 1080, "font": 52, "outline": 3, "marginv": 56, "marginlr": 120},
    "9x16": {"w": 1080, "h": 1920, "font": 62, "outline": 4, "marginv": 240, "marginlr": 70},
    # the Short: same vertical canvas, its own shorter cut (see episodes/<ep>/short.json)
    "short": {"w": 1080, "h": 1920, "font": 62, "outline": 4, "marginv": 240, "marginlr": 70},
}


_FILTER_SCRIPT_FLAG = None


def filter_script_flag():
    """Which flag this ffmpeg wants for a filtergraph read from a file.

    FFmpeg 8 removed -filter_complex_script and replaced it with -/filter_complex
    <file>. Pinning the old spelling made the pipeline depend on which ffmpeg was
    installed: the static build on 2026-12-15 was 9.x and every render died at the
    first encode with "Error splitting the argument list: Option not found".
    """
    global _FILTER_SCRIPT_FLAG
    if _FILTER_SCRIPT_FLAG is None:
        try:
            out = subprocess.run(["ffmpeg", "-hide_banner", "-h", "full"],
                                 capture_output=True, text=True).stdout
        except Exception:
            out = ""
        _FILTER_SCRIPT_FLAG = ("-filter_complex_script" if "filter_complex_script" in out
                               else "-/filter_complex")
    return _FILTER_SCRIPT_FLAG


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        sys.stderr.write("command failed: %s\n%s\n%s\n" % (" ".join(cmd), p.stdout, p.stderr))
        raise SystemExit(p.returncode)
    return p.stdout


def probe_duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", str(path)]).strip())


def ass_time(t):
    t = max(0.0, float(t))
    return "%d:%02d:%05.2f" % (int(t // 3600), int((t % 3600) // 60), t % 60)


def ass_escape(text):
    return (text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")
            .replace("\r", "").replace("\n", "\\N"))


def build_ass(episode, canvas_name):
    c = CANVASES[canvas_name]
    st = episode.get("style", {})
    font = st.get("font", "Cairo")
    head = [
        "[Script Info]", "ScriptType: v4.00+",
        "PlayResX: %d" % c["w"], "PlayResY: %d" % c["h"],
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "YCbCr Matrix: TV.709", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding",
        "Style: Sub,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,"
        "100,100,0,0,1,%d,%d,2,%d,%d,%d,1"
        % (font, st.get("font_size", c["font"]), st.get("outline", c["outline"]),
           st.get("shadow", 2), c["marginlr"], c["marginlr"], st.get("margin_v", c["marginv"])),
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    body = []
    for cue in episode.get("subtitles", []):
        text = (cue.get("text") or "").strip()
        if not text:
            continue
        body.append("Dialogue: 0,%s,%s,Sub,,0,0,0,,%s"
                    % (ass_time(cue["start"]), ass_time(cue["end"]), ass_escape(text)))
    return "\n".join(head + body) + "\n"


def scenes_of(episode):
    out, t = [], 0.0
    for raw in episode["scenes"]:
        start = float(raw["start"]) if "start" in raw else t
        end = float(raw["end"]) if "end" in raw else start + float(raw.get("dur", 3.0))
        if end <= start:
            raise SystemExit("scene has non-positive duration: %r" % raw)
        out.append({"start": start, "end": end, "source": raw["source"],
                    "motion": raw.get("motion"), "fit": raw.get("fit")})
        t = end
    return out


def motion_expr(motion, frames):
    if motion == "zoom_in":
        return "min(1+0.0011*on,1.12)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "zoom_out":
        return "max(1.12-0.0011*on,1.0)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    if motion == "pan_left":
        return "1.06", "(iw-iw/zoom)*(1-on/%d)" % max(frames, 1), "ih/2-(ih/zoom/2)"
    if motion == "pan_right":
        return "1.06", "(iw-iw/zoom)*(on/%d)" % max(frames, 1), "ih/2-(ih/zoom/2)"
    if motion == "pan_up":
        return "1.06", "iw/2-(iw/zoom/2)", "(ih-ih/zoom)*(1-on/%d)" % max(frames, 1)
    return None


def slice_episode(ep, a, b):
    """Cut an episode to [a,b] seconds and rebase its times to zero."""
    ep = dict(ep)
    scenes = []
    for sc in ep["scenes"]:
        st, en = float(sc.get("start", 0)), float(sc["end"])
        if en <= a or st >= b:
            continue
        s2 = dict(sc)
        s2["start"] = max(st, a) - a
        s2["end"] = min(en, b) - a
        scenes.append(s2)
    ep["scenes"] = scenes
    audio = ep.get("audio")
    if isinstance(audio, dict) and "clips" in audio:
        clips = []
        for c in audio["clips"]:
            st, en = float(c.get("start", 0)), float(c["end"])
            if en <= a or st >= b:
                continue
            c2 = dict(c)
            c2["start"] = max(st, a) - a
            c2["end"] = min(en, b) - a
            clips.append(c2)
        ep["audio"] = {"clips": clips}
    if ep.get("subtitles"):
        subs = []
        for cue in ep["subtitles"]:
            if float(cue["end"]) <= a or float(cue["start"]) >= b:
                continue
            subs.append({"start": max(float(cue["start"]), a) - a,
                         "end": min(float(cue["end"]), b) - a, "text": cue["text"]})
        ep["subtitles"] = subs
    return ep


def concat_parts(parts, out_path):
    """Join rendered segments without re-encoding."""
    lst = Path(tempfile.mkdtemp(prefix="concat_")) / "list.txt"
    lst.write_text("".join("file '%s'\n" % p.resolve() for p in parts), encoding="utf-8")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", str(out_path)])
    return out_path


def render_variant(package, episode, canvas_name, out_path, fonts_dir,
                   crf=21, preset="veryfast", audio_bitrate="192k"):
    c = CANVASES[canvas_name]
    w, h = c["w"], c["h"]
    fps = int(episode.get("fps", FPS_DEFAULT))
    scenes = scenes_of(episode)
    total = scenes[-1]["end"]

    audio = episode.get("audio")
    if isinstance(audio, str):
        audio = {"file": audio}
    if not audio:
        raise SystemExit("episode has no audio")

    workdir = Path(tempfile.mkdtemp(prefix="render_%s_" % canvas_name))
    inputs, parts = [], []

    # ---- video: cards held for their measured windows ----
    for i, sc in enumerate(scenes):
        src = (package / sc["source"]).resolve()
        if not src.exists():
            raise SystemExit("scene source missing: %s" % src)
        dur = sc["end"] - sc["start"]
        frames = max(1, int(round(dur * fps)))
        if src.suffix.lower() in VIDEO_EXT:
            # loop a b-roll clip that is shorter than its scene so the window is filled
            inputs.append(["-stream_loop", "-1", "-i", str(src)])
            idx = len(inputs) - 1
            parts.append("[%d:v]fps=%d,scale=%d:%d:force_original_aspect_ratio=increase,"
                         "crop=%d:%d,setsar=1,trim=duration=%.3f,setpts=PTS-STARTPTS[v%d]"
                         % (idx, fps, w, h, w, h, dur, i))
            continue

        inputs.append(["-loop", "1", "-framerate", str(fps), "-t", "%.3f" % dur, "-i", str(src)])
        idx = len(inputs) - 1
        motion = sc["motion"] or episode.get("motion_default", "hold")
        fit = sc["fit"] or "cover"
        base = ("[%d:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1"
                % (idx, w, h, w, h))
        if fit == "contain_blur":
            parts.append("[%d:v]split=2[bg%d][fg%d]" % (idx, i, i))
            parts.append("[bg%d]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                         "gblur=sigma=%d[bgf%d]" % (i, w, h, w, h, max(12, w // 24), i))
            parts.append("[fg%d]scale=%d:%d:force_original_aspect_ratio=decrease[fgf%d]"
                         % (i, w, h, i))
            parts.append("[bgf%d][fgf%d]overlay=(W-w)/2:(H-h)/2,setsar=1,scale=%d:%d[comp%d]"
                         % (i, i, w * 2, h * 2, i))
            base = "[comp%d]" % i
        expr = motion_expr(motion, frames)
        if expr is None:
            if fit == "contain_blur":
                parts.append("%sscale=%d:%d,setsar=1,fps=%d,trim=duration=%.3f,"
                             "setpts=PTS-STARTPTS[v%d]" % (base, w, h, fps, dur, i))
            else:
                parts.append("%s,fps=%d,trim=duration=%.3f,setpts=PTS-STARTPTS[v%d]"
                             % (base, fps, dur, i))
        else:
            z, x, y = expr
            if fit != "contain_blur":
                parts.append("[%d:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
                             "setsar=1[comp%d]" % (idx, w * 2, h * 2, w * 2, h * 2, i))
                base = "[comp%d]" % i
            parts.append("%szoompan=z='%s':x='%s':y='%s':d=%d:s=%dx%d:fps=%d,setsar=1,"
                         "trim=duration=%.3f,setpts=PTS-STARTPTS[v%d]"
                         % (base, z, x, y, frames, w, h, fps, dur, i))

    parts.append("".join("[v%d]" % i for i in range(len(scenes)))
                 + "concat=n=%d:v=1:a=0[vcat]" % len(scenes))
    last = "vcat"

    if episode.get("burn_subtitles") and episode.get("subtitles"):
        ass_path = workdir / ("subs_%s.ass" % canvas_name)
        ass_path.write_text(build_ass(episode, canvas_name), encoding="utf-8")
        parts.append("[%s]ass=filename=%s:fontsdir=%s[vsub]" % (last, ass_path.name, fonts_dir))
        last = "vsub"

    parts.append("[%s]format=yuv420p[outv]" % last)

    # ---- audio: measured clip windows, then the channel's loudness target ----
    labels = []
    if "clips" in audio:
        for i, clip in enumerate(audio["clips"]):
            src = (package / clip["file"]).resolve()
            inputs.append(["-i", str(src)])
            idx = len(inputs) - 1
            st, en = float(clip.get("start", 0.0)), float(clip["end"])
            parts.append("[%d:a]atrim=start=%.3f:end=%.3f,asetpts=PTS-STARTPTS,"
                         "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a%d]"
                         % (idx, st, en, i))
            labels.append("[a%d]" % i)
        parts.append("".join(labels) + "concat=n=%d:v=0:a=1[acat]" % len(labels))
        parts.append("[acat]loudnorm=I=-16:TP=-1.5:LRA=11[outa]")
    else:
        src = (package / audio["file"]).resolve()
        inputs.append(["-i", str(src)])
        idx = len(inputs) - 1
        parts.append("[%d:a]asetpts=PTS-STARTPTS,aresample=48000,"
                     "aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     "loudnorm=I=-16:TP=-1.5:LRA=11[outa]" % idx)

    (workdir / "filter.txt").write_text(";\n".join(parts), encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for inp in inputs:
        cmd += inp
    cmd += [filter_script_flag(), "filter.txt", "-map", "[outv]", "-map", "[outa]",
            "-t", "%.3f" % total, "-r", str(fps),
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000",
            "-movflags", "+faststart", str(out_path.resolve())]
    print("rendering %s -> %s (%.1fs, %d scenes)" % (canvas_name, out_path, total, len(scenes)),
          flush=True)
    run(cmd, cwd=str(workdir))
    shutil.rmtree(workdir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--out", default="out")
    ap.add_argument("--only", default="")
    ap.add_argument("--range", default="", help="render only start:end seconds (for long episodes)")
    ap.add_argument("--crf", type=int, default=21, help="lower is better quality; 16-18 for a master")
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--audio-bitrate", default="192k")
    ap.add_argument("--segment-minutes", type=int, default=0,
                    help="render long episodes in N-minute segments and concat (avoids one huge ffmpeg graph)")
    args = ap.parse_args()

    package = Path(args.package).resolve()
    episode = json.loads((package / "episode.json").read_text(encoding="utf-8"))
    slug = episode.get("slug") or package.name
    variants = episode.get("variants", {})

    fonts_dir = package / "fonts"
    if not fonts_dir.exists():
        fonts_dir = package.parents[1] / "fonts"
    fonts_dir = fonts_dir.resolve()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    # only render the shapes this episode actually declares; a vertical-only package
    # has no 16x9 cut and asking for one used to crash on a missing variant
    wanted = ["16x9", "9x16", "short"] if not args.only else [args.only]
    available = [c for c in wanted if c in variants]
    for c in wanted:
        if c not in variants:
            print("skip %s: episode has no %s variant" % (c, c))
    for canvas_name in available:
        p = out / ("%s_%s.mp4" % (slug, canvas_name))
        ep = dict(episode)
        ep.update(variants.get(canvas_name, {}))
        if args.range:
            ep = slice_episode(ep, *[float(x) for x in args.range.split(":")])
            p = out / ("%s_%s_%05.1f-%05.1f.mp4" % (slug, canvas_name, float(args.range.split(":")[0]), float(args.range.split(":")[1])))
        total = max(float(sc["end"]) for sc in scenes_of(ep)) if not args.range else 0.0
        seg = args.segment_minutes
        if seg and not args.range and total > seg * 60:
            parts, a, i = [], 0.0, 0
            print("%s: %.1fs in %d-minute segments" % (canvas_name, total, seg))
            while a < total - 0.5:
                b = min(a + seg * 60.0, total)
                pp = out / ("%s_%s_part%02d.mp4" % (slug, canvas_name, i))
                t0 = time.time()
                render_variant(package, slice_episode(ep, a, b), canvas_name, pp, fonts_dir,
                           crf=args.crf, preset=args.preset, audio_bitrate=args.audio_bitrate)
                print("  segment %d: %.1f-%.1fs  %.1f MB  %.1fs wall"
                      % (i, a, b, pp.stat().st_size / 1e6, time.time() - t0))
                parts.append(pp)
                a, i = b, i + 1
            concat_parts(parts, p)
            for pp in parts:
                pp.unlink()
        else:
            render_variant(package, ep, canvas_name, p, fonts_dir,
                           crf=args.crf, preset=args.preset, audio_bitrate=args.audio_bitrate)
        made.append(p)
    for p in made:
        print("%s  %.2f MB  %.1fs" % (p, p.stat().st_size / 1e6, probe_duration(p)))


if __name__ == "__main__":
    main()
