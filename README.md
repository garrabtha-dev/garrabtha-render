# garrabtha render pipeline

<a href="docs/pipeline.png"><img src="docs/pipeline.png" width="900" alt="خط إنتاج «إزاي تختار» بدالك: من اختيار المنتج إلى النشر"></a>

<sub>اضغط على الصورة لعرضها بالحجم الكامل · [docs/pipeline.png](docs/pipeline.png)</sub>

Turns one episode package into the channel's two deliverables, with no human step:

- `ep2_16x9.mp4` — the long video (1920x1080)
- `ep2_9x16.mp4` — the Short / reel (1080x1920)

Both come out of one GitHub Actions run as workflow artifacts. Free tooling only:
GitHub free plan, `ffmpeg`, Python standard library. No paid service, no card.

## The repo is the base

Everything the channel runs on lives here and is versioned here. Nothing of it lives
only on someone's machine.

| path | what it is |
| --- | --- |
| `render/render.py` | the renderer: cards + audio -> the two shapes |
| `templates/<name>.json` | one content type per file |
| `characters/<id>.json` | one reusable character per file |
| `channels/<id>.json` | a channel's look and its upload target |
| `episodes/<ep>/episode.json` | the episode's shot list |
| `docs/schema/*.json` | the JSON Schema each of those files must follow |
| `tools/validate_repo.py` | checks every data file and every reference; CI runs it |
| `tools/compile.py` | turns a template + `episodes/<ep>/content.json` into the shot list the renderer draws |

Adding a content type or a character means committing one JSON file. No code change:
a template names its slots and its shots, a character names its voice and its look,
and an episode references both by id.

```json
{"id": "garrabtha_narrator", "version": 1,
 "name": {"ar": "الراوي"},
 "voice": {"kind": "recorded", "lang": "ar-EG"},
 "look": {"avatar": "episodes/ep2/images/cards_long/L01a.png"}}
```

The chain is: `templates/<id>.json` + `episodes/<ep>/content.json` -> `tools/compile.py`
-> `episodes/<ep>/episode.json` -> `render/render.py` -> the two mp4s. `episodes/proof_quick`
is a worked example: it uses the `phones_quick` template and ep2's real cards and voice.

Credentials are never stored in these files. A channel file names the repo secret
prefix instead (`"secret_prefix": "YT_"`), and the token itself lives only as a
GitHub secret.

## How the channel's episodes are built

This matters, because it is not a subtitle pipeline. In ep2 (the reference) the Arabic
is **baked into finished card PNGs** — the headline and bullets are part of each card
image and do not change line by line. The video is those cards, each held for a measured
window, laid over the voiceover clips. Audio is normalised to `I=-16, TP=-1.5, LRA=11`.

So the render is: cards + audio, in one encode per shape. An optional subtitle burn
exists for future episodes that need a real timed caption track (`burn_subtitles`).

## Episode package

```
episodes/<slug>/
  episode.json          the timing sheet (below)
  images/cards_long/    finished 1920x1080 cards
  images/cards_short/   finished 1080x1920 cards
  images/product/       product stills, if any scene uses them
  audio_m4a/            voiceover clips (p01.m4a ... ) or one continuous take
  covers/               the episode covers (16:9, 9:16, 1:1)
  fonts/                optional; the repo-level fonts/ is used otherwise
  subs/                 optional srt/ass + the timings json it came from
```

`episode.json`:

```json
{
  "slug": "ep2",
  "fps": 25,
  "motion_default": "hold",
  "variants": {
    "16x9": {
      "scenes": [{"start": 0.0, "end": 9.307, "source": "images/cards_long/L01a.png"}],
      "audio": {"clips": [{"file": "audio_m4a/p01.m4a", "start": 0.0, "end": 37.227}]}
    },
    "9x16": {
      "scenes": [{"start": 0.0, "end": 8.31, "source": "images/cards_short/c01.png"}],
      "audio": {"file": "audio_m4a/short.m4a"}
    }
  }
}
```

- `scenes[].start` / `.end` are absolute seconds in the finished video. Cards are held for
  exactly that window. The last `end` is the video's length.
- `audio.clips[]` are the same windows over the voiceover clips: each clip is trimmed to
  `[start, end]` and the pieces are concatenated. Because the windows come from the
  measured clip durations, the audio stays in sync by construction.
- `audio.file` (instead of `clips`) takes one continuous take.
- A scene may add `"motion": "zoom_in" | "zoom_out" | "pan_left" | "pan_right" | "pan_up"`
  for stills that are not finished cards, and `"fit": "contain_blur"` to letterbox a
  landscape still inside a 9:16 frame on a blurred fill instead of cropping it.
- `subtitles: [{start, end, text}]` + `"burn_subtitles": true` burns a timed Arabic track
  (Cairo, bottom centre). Off by default: the live episodes carry no subtitle track.

## Running it

Locally:

```bash
python3 render/render.py --package episodes/ep2 --out out
python3 render/render.py --package episodes/ep2 --out out --only 9x16
python3 render/render.py --package episodes/ep2 --out out --range 0:211.733   # partial
```

In Actions: **Actions → render-episode → Run workflow**, with the episode folder name
(`ep2`). Or push a change under `episodes/` or `render/`, and the newest package touched
by the push renders. The artifact holds both mp4s plus sample frames.

## Verifying a render

Frames are compared against the source cards with PSNR; the h264 encode sits around
42–44 dB against its card, which means the frame *is* the card (no rescale, no crop).
Anything near 18 dB means the wrong card for that timestamp or a geometry change.

## What is not here yet

- The YouTube upload step (needs an OAuth consent on the channel's Google account).
- Publish scheduling: episodes still go out through the existing scheduler.
