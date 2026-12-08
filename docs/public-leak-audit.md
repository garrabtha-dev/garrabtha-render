# What is actually public, and the leak this found (2026-12-08)

The publish gate reads back the ids the pipeline meant to publish. It cannot see a
video that went public without the pipeline asking. `tools/audit_public.py` is that
check. It asks two separate questions and never lets the first answer the second:

1. **What is this id allowed to be?** `state/visibility.json` declares it per id:
   `public` for the long video and the Short of an episode (and for a سكينة episode,
   whose 9x16 is the episode itself), `private` for vertical masters and scratch
   renders. A private-only id must never carry a `publishAt` either.
2. **What does YouTube answer now?** Every video in the channel's uploads playlist,
   all pages, read with `videos.list`.

A contradiction is a finding whatever `state/uploads.json` says: that manifest records
that an upload happened, not what visibility it is allowed to have. So a master that
goes public again is a `LEAK` even though the manifest knows its id. A public id that
was never declared is `UNDECLARED-PUBLIC`, and that is a finding too unless it went
public more than `--undeclared-hours` ago.

Exit codes: `0` clean, `1` findings, `2` no findings but a channel could not be read.
A channel that cannot be read is reported `UNVERIFIED`, never clean: سكينة
(UCxC-3g835bzMyIvTZ5Ba-Ag) has no readable `UU` uploads playlist from this token, so
today it always answers `UNVERIFIED` and its videos are read by id instead.

## The incident it was written for

Three videos on ezaytekhtar went public at 17:19 Cairo on 2026-12-08 without any
pipeline step recording them:

| id | title | length | what it is |
| --- | --- | --- | --- |
| `g2g0FBnofOY` | توستر 900 واط: براون ولا RAF؟ | 1:13 | the ez-025 9x16 master, private-only |
| `xfSbEc91yMs` | 12 s1 price 9x16 080f01d3 | 1:06 | a scratch render, private-only |
| `6T2OiyHlfI8` | 1 s2short | 1:04 | a scratch render, private-only |

All three were set back to private with `tools/flip_public.py --prefix YT_` and read
back from the API: each answers `privacy: private`, `publishAt: ""`. Nothing deleted.

`tests/fixtures/incident-2026-12-08-1719z.json` records the state as it was at 17:19,
and `sh tests/test_audit_public.sh` replays it: the audit flags all three as `LEAK` and
exits 1. Run live just after, it reports 0 findings and سكينة unverified.

## A second one the audit found

`w5EpbWXvPLY`, "اختبار خط الإنتاج - مسودة خاصة" (production-line test, private draft),
had been public since 2026-12-07 15:41. It is a test video, declared private-only now,
and set to private on 2026-12-08 21:23 Cairo. Its presence is why the audit does not
accept "the manifest knows this id" as a pass.

## Root cause: unconfirmed

What the evidence rules out:

- The `publish-video` runs at 14:58Z and 15:14Z did not do it. Their logs show them
  flipping only `E7Lmlsi0lhg` and `7J03c1YceyE` ("already public, rewriting the metadata
  only"), then failing on `== uploads channel unknown (prefix YT_)` because
  `state/uploads.json` was being read as if it were an episode state file.
- No GitHub Actions run started near 15:19Z; the runs around it are the two above.
- No agent transcript activity exists between 15:15Z and 15:25Z.
- At 14:13Z this agent read `g2g0FBnofOY` as `privacy: private`, `publishAt: none`, so
  it was private then and public at 15:19Z: something set visibility between those two
  reads.

What the fingerprints say, without naming a culprit: the master carries the pipeline's
own metadata (category 22, Arabic tags, defaultLanguage ar, same as the long video),
while the two scratch renders carry category 28, defaultLanguage en, no tags, and the
uploaded file names `12-s1_price_9x16-080f01d3.mp4` and `1-s2short.mp4`. That is one
path for the master and a different, minimal upload path for the two renders.

So the flip is unexplained, and an unexplained actor holding the channel's OAuth token
can do it again. This check detects it; it does not prevent it.

## The rule this leaves

A test upload is private or unlisted, never public, and never carries a `publishAt`
unless the test is specifically about scheduling. Every upload adds its id to
`state/visibility.json`; a new id without an entry cannot be blessed by the manifest.

Run the audit after any hand-run upload and once a day:

```
python3 tools/audit_public.py \
  --channel UCXm8vdv9eljhySa9HjHPaOQ --channel UCdu9fVNfhWCRkqsBrBGvefg \
  --channel UCUyFKrHzfTXHlo7dj-HFqjw --channel UCxC-3g835bzMyIvTZ5Ba-Ag
```
