# The aw one-question baseline is frozen (2026-12-26)

Main, 2026-12-26 04:10 Cairo: define the baseline before the experiment's sample
grows, so a later reading cannot pick whichever comparison flatters the test. The
numbers are in `state/aw_question_baseline.json` (commit bc93834); this page is the
short version and the rulings that go with it.

## What counts

awelmarra-eg Shorts that YouTube actually serves as Shorts (HTTP 200 on
`https://www.youtube.com/shorts/<id>`, not 303), 60 seconds or less, published
before 2026-12-25 00:00 Cairo, not hidden. 17 horizontal Shorts are excluded:
they were never distributed as Shorts, so leaving them in would have let the
dimension gate take the credit for any gain the one-question card produces.

## What is measured

`views_d1d2` = Analytics views on the publication Pacific date plus the next
Pacific date. A rolling 48-hour window is not exposed: Analytics aggregates by
Pacific calendar day (see `tools/first_day_hours.py`, main's review 2026-12-20).
For the 16:00Z slot this window is about 40 hours, and every row names its window
instead of calling it "48 hours".

`tools/views_at_48h.py` stays the second instrument: a real ~48h sample, taken
forward only, so it can cross-check the experiment but cannot be the baseline.
The one video with both numbers, nUqI3QWgkMM, reads 536 at 49h on the sampler and
540 on the day sum: the two agree within 1%.

## The frozen numbers

| | |
|---|---|
| vertical Shorts before the cutoff | 52 |
| measured | 51 |
| median `views_d1d2` | 111 |
| over 100 views | 27 of 51 = 52.9% |
| range | 0 to 816 |
| mean | 190.7 (not the measure: a few 700-800s pull it up) |

The mean is reported only so nobody mistakes the median for an average. The
comparison uses the share over 100 views and the median, both.

## Rulings that go with it

- **mqVouTAC8no stays out.** It was PENDING when the file was frozen (24 December,
  second Pacific day not yet in Analytics) and main's word on 2026-12-26 is that it
  is not added later: any addition after the freeze opens the door to picking the
  reading. 51 is enough.
- **The file is not rewritten.** `.github/workflows/aw-baseline.yml` writes it once
  and does nothing on later runs.
- **Sample size.** A week is roughly 14 Shorts. If that is where it ends, the
  2027-01-01 reading is directional, not conclusive: either extend to 30 Shorts or
  say "directional". Never present it as one settled number.
- **The sample** is aw vertical Shorts published 2026-12-25 through 2026-12-31,
  measured the same way (Analytics lags a day or two, so the last days land after
  the 1 January review).

## The experiment changes the Short, not the channel's output (2026-12-27)

Main, 2026-12-27 00:36 Cairo: «تجربة السؤال الواحد بتغيّر شكل الشورت بس، مش إنتاج
القناة… من بكرة: aw لونج + شورت، والشورت هو اللي بشكل السؤال الواحد… مش مسموح
تخسّرنا فيديو في اليوم مقابلها.»

So from 2026-12-27 every aw day is a long and a Short, the way every other channel
is. The Short carries the one-question card; the long is a normal aw long and is
measured by the same 300-second floor as the rest. A day that ships a Short without
its long is a production shortfall, not part of the test.

2026-12-26 shipped `DoNhyC58am0` (Short only). That was a missed long, and the
nightly report of that day called it "the shape the test asks for". It is not; the
correction is recorded here and in the plan for 27 Dec.
