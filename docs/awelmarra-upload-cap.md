---
id: awelmarra-upload-cap
type: procedure
---
# The awelmarra upload cap: what it is and how to retry

YouTube Help (read 2026-12-08, https://support.google.com/youtube/answer/10383400):
the daily upload limit applies across web, mobile and the API over a rolling
24-hour period, and the help page's advice is to retry after 24 hours. A higher
limit comes with advanced access or a channel with sufficient history
(https://support.google.com/youtube/answer/9890437).

Facts on this channel:

- last successful upload: 2026-12-07T18:21:13Z (20:21 Cairo, 7 Dec)
- refusals: 2026-12-08 10:16 Cairo and 2026-12-08 12:44 Cairo, both HTTP 400
  `uploadLimitExceeded`, "The user has exceeded the number of videos they may upload."
- the API project's own Video Uploads bucket is 100/day (measured in the console,
  docs/upload-limits.md); the channel cap is the binding limit, not the project's.

Rule: one attempt per day, and only once a full 24 hours have passed since the
last successful upload. If it refuses again, stop and report the exact error.
Do not loop, do not retry in the same day, do not try another channel's token.

The clean test is the next normal awelmarra slot after 2026-12-08T18:21:13Z:
the 18:00 Cairo slot on 9 December 2026, one queued episode, one upload attempt.
