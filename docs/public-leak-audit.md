# What is actually public, and the leak this found (2026-12-08)

The publish gate reads back the ids the pipeline meant to publish. It cannot see a
video that went public without the pipeline asking. `tools/audit_public.py` is that
check. It asks two separate questions and never lets the first answer the second:

1. **What is this id allowed to be?** `state/visibility.json` declares it per id:
   `public` for the long video and the Short of an episode (and for a سكينة episode,
   whose 9x16 is the episode itself), `private` for vertical masters and scratch
   renders. A private-only id must never carry a `publishAt` either: an empty
   `publishAt` excludes YouTube's own scheduler as the explanation, so a private-only
   id that carries one is a finding even while it still reads private.
2. **What does YouTube answer now?** Every video in the channel's uploads playlist,
   all pages, read with `videos.list`.

A contradiction is a finding whatever `state/uploads.json` says: that manifest records
that an upload happened, not what visibility it is allowed to have. So a master that
goes public again is a `LEAK` even though the manifest knows its id. A public id that
was never declared is `UNDECLARED-PUBLIC`, and that is a finding too unless it went
public more than `--undeclared-hours` ago.

Exit codes: `0` clean, `1` findings, `2` no findings but a channel could not be read.
A channel that cannot be read is reported `UNVERIFIED`, never clean: سكينة
(UCxC-3g835bzMyIvTZ5Ba-Ag) has no readable `UU` uploads playlist from this token, so it
always answers `UNVERIFIED` and its videos are read by id instead.

## The incident it was written for

Three videos on ezaytekhtar went public at **19:19 Cairo (17:19Z)** on 2026-12-08
without any pipeline step recording them:

| id | title | length | what it is |
| --- | --- | --- | --- |
| `g2g0FBnofOY` | توستر 900 واط: براون ولا RAF؟ | 1:13 | the ez-025 9x16 master, private-only |
| `xfSbEc91yMs` | 12 s1 price 9x16 080f01d3 | 1:06 | a scratch render, private-only |
| `6T2OiyHlfI8` | 1 s2short | 1:04 | a scratch render, private-only |

All three were set back to private with `tools/flip_public.py --prefix YT_` and read
back from the API: each answers `privacy: private`, `publishAt: ""`. Nothing deleted.

`tests/fixtures/incident-2026-12-08-1719z.json` records the state as it was at 19:19
Cairo, and `sh tests/test_audit_public.sh` replays it: the audit flags all three as
`LEAK` and exits 1. Run live just after, it reports 0 findings and سكينة unverified.

## The test video, and what it was not

`w5EpbWXvPLY`, "اختبار خط الإنتاج - مسودة خاصة" (production-line test, private draft),
read public when the audit first ran. It was not a separate mystery: it went public on
2026-12-07 at 17:41 Cairo as collateral of the deliberate 23-video flip that day. Its
own title says private draft, so it stays declared private-only and was set back to
private on 2026-12-08 at 21:23 Cairo.

## Root cause of the three: unconfirmed

What the evidence rules out:

- The `publish-video` runs at 14:58Z and 15:14Z did not do it. Their logs show them
  flipping only `E7Lmlsi0lhg` and `7J03c1YceyE` ("already public, rewriting the metadata
  only"), then failing on `== uploads channel unknown (prefix YT_)`.
- No GitHub Actions run started between 17:00Z and 17:40Z, the window the flip falls in.
- No agent transcript activity exists between 17:05Z and 17:35Z.
- At 14:13Z this agent read `g2g0FBnofOY` as `privacy: private`, `publishAt: none`, so it
  was private then and public at 17:19Z: something set visibility between those two
  reads.

A fingerprint that was over-read the first time: the two scratch renders carry category
28, defaultLanguage en, no tags and file names `12-s1_price_9x16-080f01d3.mp4` and
`1-s2short.mp4`. That is not evidence of a foreign uploader, because this project's own
probe packages carry the same fingerprint. The master carries the pipeline's metadata
(category 22, Arabic tags, ar), which is what an upload through the pipeline looks like.

So the flip is unexplained, and an unexplained actor holding the channel's OAuth token
can do it again. This check detects it; it does not prevent it.

## The publish belt was failing every run

`tools/go_live.py` globbed `state/*.json` and read `state/uploads.json` (the upload
manifest) as if it were an episode state file, printing `== uploads channel unknown
(prefix YT_)` and exiting 1 on every scheduled run since the manifest existed. A file
without an `ids` key is now skipped, so the belt can reach its commit step again.

## The rules this leaves

A test upload is private or unlisted, never public, and never carries a `publishAt`
unless the test is specifically about scheduling. Every upload adds its id to
`state/visibility.json`; a new id without an entry cannot be blessed by the manifest.
Every audit read asserts `publishAt` is empty on private-only ids.

Run the audit after any hand-run upload, at the start of every wake, and once a day:

```
python3 tools/audit_public.py \
  --channel UCXm8vdv9eljhySa9HjHPaOQ --channel UCdu9fVNfhWCRkqsBrBGvefg \
  --channel UCUyFKrHzfTXHlo7dj-HFqjw --channel UCxC-3g835bzMyIvTZ5Ba-Ag
```
