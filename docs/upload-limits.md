# The daily upload cap, and why 40 a day is not a pipeline question

Measured 2026-12-07 19:00Z: ten uploads to awelmarra-eg, then HTTP 400
`uploadLimitExceeded`, "The user has exceeded the number of videos they may upload."
The renders, the audio and the clips were fine; the platform refused the upload.

## What the documentation says

- https://support.google.com/youtube/answer/9890437 - the feature table lists
  "Upload videos and Shorts" as **limited daily limit** with no verification, no
  change for phone verification alone, and **higher daily limit** for verification
  via channel history or identity.
- https://support.google.com/youtube/answer/9891124 - advanced features (including
  "higher daily upload limits") need two steps: complete phone verification, then
  build sufficient channel history or verify identity with a valid ID or a video.
  Only primary channel owners can verify. Every step runs inside that channel's
  Studio settings (Settings, Channel, Feature eligibility).

## What is not documented

- The actual number. It moves with channel standing and is never published. The
  only defensible figure is the one observed: ten in one day on this channel.
- Whether the allowance is per channel or shared across several channels on one
  Google Account. Do not probe it by uploading to another channel to see.

## Rules this repo follows

1. Never retry an upload that answered `uploadLimitExceeded` in a loop. It is a
   signal, not a probe. Retry after the window resets.
2. Never work around the cap with a second account. The same page lists "maintaining
   channels that are related to another policy-violating channel" as grounds for
   restricted access, and a termination would cost everything.
3. The same page warns that "posting the same content repeatedly across one or more
   channels" delays or restricts feature access. Every Short stays its own idea, and
   the same video is not cross-posted to four channels to fill a quota.
