# What is actually public, and the leak this found (2026-12-08)

The publish gate reads back the ids the pipeline meant to publish. It does not see a
video that went public without the pipeline asking. `tools/audit_public.py` closes
that gap: it reads each channel's uploads playlist, prints every public video with its
publish time, and flags a public video published in the last 24 hours whose id is not
in `state/uploads.json`.

## What it found on 2026-12-08

Three videos on ezaytekhtar (UCdu9fVNfhWCRkqsBrBGvefg) went public at 17:19 Cairo
without any pipeline step recording them:

| id | title | length | what it is |
| --- | --- | --- | --- |
| `g2g0FBnofOY` | توستر 900 واط: براون ولا RAF؟ | 1:13 | the ez-025 9x16 master, which must stay private |
| `xfSbEc91yMs` | 12 s1 price 9x16 080f01d3 | 1:06 | a test render, no description |
| `6T2OiyHlfI8` | 1 s2short | 1:04 | a test render, no description |

All three were set back to private with `tools/flip_public.py --prefix YT_` and read
back from the API: each one answers `privacy: private`, `publishAt: ""`. Nothing was
deleted, per the standing rule.

No scheduled workflow explains it: the `publish-video` runs at 14:58Z and 15:14Z only
flip ids already listed in `state/*.json` (their logs say `state/ unchanged`), and no
Actions run started near 15:19Z. The two test renders carry no description and
pipeline-looking titles, so they came from a hand-run upload that asked for public or
for a `publishAt` a few minutes out, and YouTube flipped them at the requested second.

## The rule this leaves

A test upload is private or unlisted, never public, and never carries a `publishAt`
unless the test is specifically about scheduling. Before any hand-run upload, the
privacy it asks for has to be the one a viewer may see.

Run the audit after any hand-run upload, and once a day:

```
python3 tools/audit_public.py \
  --channel UCXm8vdv9eljhySa9HjHPaOQ --channel UCdu9fVNfhWCRkqsBrBGvefg \
  --channel UCUyFKrHzfTXHlo7dj-HFqjw
```

The سكينة channel (UCxC-3g835bzMyIvTZ5Ba-Ag) has no readable uploads playlist from this
token (the `UU` playlist answers 404), so its videos are read by id instead.
