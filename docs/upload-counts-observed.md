# Observed upload counts, per channel

The limit is not published and it moves with channel standing, so this file records
what was seen rather than what we guess. One row per channel, updated when a channel
refuses an upload or when a channel gets through more than the row already says.

| channel | last refusal seen | uploads that got through in the same rolling 24h | evidence |
|---|---|---|---|
| awelmarra-eg | 2026-12-07 19:00Z, HTTP 400 `uploadLimitExceeded` on the next upload | 10 | the section above; the refusal is what the doc was written from |
| ezaytekhtar | none seen | 5 uploaded on 2026-12-15 (ez-121 2, ez-122 2, ez-123 1) after 14 videos went public on 2026-12-14; ez-124 dispatched and still rendering, not counted until its id reads back | state/ez-1xx.json read-backs, `tools/shipped_today.py --detail` |
| ganyahziyada | none seen | 6 public on 2026-12-14, plus 2 uploaded on 2026-12-15 | state/gz-*.json, shipped_today |
| sakina-egypt | none seen | 1 public total, gated on the religious review | state rows |

## How to read this

- "Uploads that got through" counts files the channel accepted, not videos that
  went public: a long episode is 2, a Short-only run is 1.
- A row with no refusal means the channel has never been refused in our records,
  not that it has no cap. The cap exists; we have not hit it there.
- When a channel refuses, record the exact time, the exact error, and how many
  uploads that channel had taken in the preceding 24 hours. That pair is the only
  number worth planning with.
- Never probe the cap by uploading to see what happens, and never work around it
  with a second account.

Last updated 2026-12-15 02:54 Cairo.
