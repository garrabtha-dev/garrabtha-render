# One episode, one video

The rule: an upload for an episode that already exists on the channel updates the
existing video instead of creating a second one. It lives in
`tools/youtube_upload.py` and applies to every upload the pipeline makes.

## How a match is found

Two sources, in this order:

1. `state/uploads.json`, written after every upload this tool makes. Key is
   `<episode>:<variant>`, value holds the video id, the title at upload time and
   the file name. This is what a local run sees first.
2. A title scan of the channel's own uploads playlist, used when the state file has
   no entry (the case in CI, where the state file is not carried between runs).
   The scan costs one quota unit per fifty videos listed plus one per fifty read,
   and it never uses `search.list`, which has its own smaller daily bucket.

A title match has to survive normalization: a trailing `(v2)` or `(re-upload 2)`
suffix, which this tool adds itself on a deliberate re-upload, is stripped before
comparing, and whitespace is collapsed. A video already recorded against another
variant of the same episode is never reused, so a Short cannot overwrite the long
video.

## Modes

- `--on-exists update` (default): rewrite snippet and status of the existing video
  from the episode's current `youtube.json`. No second upload.
- `--on-exists skip`: report the existing id and stop.
- `--on-exists insert`: force a new upload. Only for a deliberate second version,
  and it should be paired with `--title-suffix` so the two are distinguishable.

The update path resends the whole status object (privacy, madeForKids, synthetic
media, embeddable, public stats, license) because `part=status` replaces it, and it
keeps `publishAt` only when `--publish-at` is passed.

## What the workflow prints

`uploaded id: <id>` for a new upload, `updated id: <id>` for an update, and the
workflow reads either. The publish gate that follows is unchanged: the privacy
state is read back from the API before anything is reported.

## The workflow half

`render.yml` uploads every rendered file by default, and a package with 16x9, 9x16
and short renders three files. Two of them are the same episode. So the upload step
now skips the 9x16 vertical master whenever the package also rendered a Short: the
long video and the Short go up, the master stays on disk. An explicit
`upload_only` input still wins, because that is an operator saying which file they
mean.
