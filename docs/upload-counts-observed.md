# Observed upload counts, per channel

The limit is not published and it moves with channel standing, so this file records
what was seen rather than what we guess. One row per channel, updated when a channel
refuses an upload or when a channel gets through more than the row already says.

| channel | last refusal seen | uploads that got through in the same rolling 24h | evidence |
|---|---|---|---|
| awelmarra-eg | 2026-12-07 19:00Z, HTTP 400 `uploadLimitExceeded` on the next upload | 10 | the section above; the refusal is what the doc was written from |
| ezaytekhtar | none seen | 7 uploaded by 2026-12-15 10:31Z: ez-121 (2), ez-122 (2), ez-123 (1), ez-124 (1), ez-133 (1); the seventh was accepted | state/ez-1xx.json read-backs, run 49517478647 |
| ganyahziyada | 2026-12-15 08:56Z, HTTP 403 `uploadLimitExceeded` on the next upload | 4 in that window (gz-160 long, gz-160 re-cut Short, the retired gz-160 duplicate, gz-161 Short) | run 49502117154 failed at the upload step with the verbatim reason |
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

Update 2026-12-15 08:56Z: gz refused an upload for the first time in our records. The four uploads that got through in the same rolling 24 hours were gz-160's long, gz-160's re-cut Short, the retired duplicate of gz-160 (private), and gz-161's Short. gz-167 was built and gated and is waiting for the cap to clear; the channel is stopped for 24 hours from 2026-12-15 08:56Z.

Update 2026-12-15 10:31Z: ez accepted its seventh upload in the window (ez-133) with no refusal, after gz had already refused its fifth. The caps are not one number across the channels: ez has more room than gz, so plan each channel from its own observed pair and never from the other channel's.
