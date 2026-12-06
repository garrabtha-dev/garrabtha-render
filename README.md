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
  content.json          the words on every card, slot by slot (one per shape)
  narration.json        THE lines: the only place the spoken words exist
  listings.json         every price with its link and what the page says
  cards.json            the chart cards: the bars, their labels, their order
  cover.json            the cover: product, two lines, badge, footnote
  notes.md              the research prose that carries no numbers
  spoken_shorthand.json deliberate card/voice differences, each with a reason
  episode.json          the timing sheet (below)
  cards/                finished card PNGs, drawn by the compile step
  audio/                voiceover clips (01.m4a ...), one per line
  img/                  product stills and cut-outs the cards draw
  build/                generated; never committed
  script_draft.md       generated from the files above; never hand-edited
  youtube.json          the upload record: id, privacy state as read back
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

## Where the words and the numbers live

`narration.json` is the single source of the spoken words. A price, a wattage or a model
code is never typed into a line as a literal: it is a field reference into `listings.json`
(or `cards.json`), expanded at build time through one converter (`tools/arabic_numbers.py`)
so the words always say what the data says.

```json
"lines": {
  "01": "الجهاز ده ليه {fact.offers87} عروض، والفرق بين أرخصهم وأغلاهم {fact.spread} جنيه.",
  "04": "على أمازون مصر: {listing.listing_amazon1.price} جنيه."
},
"facts": {
  "offers87": 5,
  "spread": {"expr": "listing_jumia2.price - listing_jumia1.price"}
}
```

A `fact` that is an expression is computed from the listings at build time, so a number
nobody printed on a page is never typed as if it were one.

Four gates run on every episode before the render, and each one fails the build rather
than warning:

| tool | what it refuses |
| --- | --- |
| `tools/expand_lines.py --check` | any number literal in a line that is not a field reference, with the line number |
| `tools/check_prices.py` | a price on a card that the voice never says, or says differently |
| `tools/check_cards.py` | a number or model code on a card the line does not say |
| `tools/gen_script.py --check` | a `script_draft.md` that is not exactly what the files above generate |

`tools/gen_script.py` writes the draft, and the draft opens by saying it is generated and
from what. The draft is a view of the data, not a second copy of it: it carries each
price with its link and the page's own note beside the line, so it cannot drift from what
the build will say.

`spoken_shorthand.json` is for a number a card must print in its real form while the voice
says it short on purpose. Every entry needs a reason or the build fails, and four entries
raise a warning. It is never the place to file a wrong number: a failing number gets the
card fixed or the line re-recorded.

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

## Upload and publishing

The workflow can upload (`upload`, `privacy`, `release` inputs; needs the `YT_*` secrets
and the channel's OAuth consent) and can post the affiliate links as the first comment.
Publishing itself stays with the channel's existing scheduler; this pipeline never
flips an episode public on its own.

The first comment needs a channel grant that carries the comment scope. Without it the
step reports the refusal in the log and leaves the job green.

The channel's current authorisation is upload-only: it can insert a video, and it cannot
read one back, delete one, or comment (all three return 403 insufficientPermissions).
So after an upload the step tries to read the privacy state back and, when the read is
refused, records "uploaded, state NOT verified" instead of claiming a state. Adding
`youtube.readonly` (and `youtube.force-ssl` for comments and deletes) to the grant is
what turns the read-back into a real check. `episodes/upload_probe` is the throwaway
package for testing this path end to end.

`publish-slot.yml` is the start gun, not the publish moment. GitHub's cron is best-effort
and was observed starting about 15 minutes after its slot, so the workflow fires at
13:30:00Z, the render uploads private, and YouTube is told to publish at 14:00:00Z
(16:00 Cairo). The flip is YouTube's clock, not GitHub's.

It never chooses an episode: `SCHEDULE_EPISODE` names one, and with no episode set it does
nothing and stays green. A test package (a title marked `[TEST]`) never carries a publish
time, so a probe can run the whole chain and stay private. A slot that starts after its
publish time uploads private with no publish time and says so, instead of publishing at a
moment nobody chose.
