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
A channel that cannot be read is reported `UNVERIFIED`, never clean.

A 404 on the uploads playlist is not the same as unreadable: a channel with nothing
public answers 404 there. The audit checks the channel itself before deciding, so
سكينة read `UNVERIFIED` until sk1 went public at 22:00 Cairo on 2026-12-08 and read `ok`
from the next run on. A channel that does not exist still reads `UNVERIFIED` and exits 2.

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

## Cause: confirmed

Marwan was in YouTube Studio on ezaytekhtar around 19:19 Cairo on 2026-12-08, and the
three videos went public from that Studio session. That is why nothing else lines up
with the timestamp: no GitHub Actions run started between 17:00Z and 17:40Z, no commit
touched them, and no agent transcript row exists between 17:05Z and 17:35Z. A visibility
change made in Studio leaves no trace in any of those places, and it does not touch
metadata, which is why the master still carried the pipeline's own metadata and the two
scratch renders still carried theirs.

What the earlier read of the evidence got wrong, kept here so it is not repeated:

- The category-28 / defaultLanguage en / no-tags fingerprint of the two scratch renders
  is not evidence of a foreign uploader: this project's own probe packages carry the
  same fingerprint.
- The flip was at 19:19 Cairo, not 17:19 Cairo. Searches run on the wrong window prove
  nothing either way.

One thing the cause does not change: an empty `publishAt` still excludes YouTube's own
scheduler, which is why the audit keeps asserting it.

## Why the audit still matters

The audit was not built to catch a person, and nothing here is an accusation. It exists
so that a wrong flip cannot go unnoticed: a master, a scratch render or an extra copy
that ends up public is a finding within the hour, whoever made it public and wherever
from. Tonight it is what found the leak in the first place.

The private-only ids are the vertical masters and the scratch renders. When the audit
flags one, the report names the video and says what it is, so it can be passed on
plainly: "the vertical master of ez-025 is public" rather than an alarm.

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
