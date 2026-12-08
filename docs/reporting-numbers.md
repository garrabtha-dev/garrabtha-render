# How to report numbers to Marwan (and to main)

## The rule

**Never quote `statistics.viewCount`.** Not to Marwan, not to main, not in a doc that
will be read out. Report the **sum of the per-video `viewCount`**, and always say the
time of the read.

`statistics.viewCount` is a cached aggregate, and the cache is not merely a little
behind: on 2026-12-08 the same channel, the same token, a minute apart, answered **310**
and then **823** with no new video, no deletion and no change to any video. Reporting the
first number produced a wrong figure and a wrong explanation that had to be corrected
with the channel's owner.

## What the numbers mean

Per-video `viewCount` (videos.list, part=statistics) is the accurate, immediate figure.
Sum it.

`statistics.viewCount` (channels.list) is documented as "The sum of the number of times
all the videos in all formats have been viewed for a channel ... counts views the moment
a video begins to play (includes autoplay, hold the pointer over, and click/tap to play)"
and it also includes co-views on television screens. In practice it trails the per-video
sum: on 2026-12-08 ganyahziyada read 823 against a per-video sum of 1,028, a gap of about
today's Short's 201 views. ezaytekhtar read 4,904 against 4,946, awelmarra 1,091 against
1,101. Never present it as a sum of the videos.

`statistics.videoCount` is "The number of public videos uploaded to the channel. Private
and unlisted videos aren't included, even when requested by the channel owner." So a
channel with 11 videos in its uploads playlist reports 8 when 3 are private.

`statistics.subscriberCount` is rounded down to three significant figures, so a young
channel reads 1, 2 or 0 even though the real number is not zero. Say "rounded" when it is
quoted.

Comment counts include our own Amazon first comment, one per video.

## How to pull it

```
set -a; . /downloads/.keys/wc.env; set +a
python3 tools/channel_stats.py \
  --account "ezaytekhtar=UCdu9fVNfhWCRkqsBrBGvefg=/downloads/.keys/tokw_yt.json" \
  --account "ganyahziyada=UCUyFKrHzfTXHlo7dj-HFqjw=/downloads/.keys/tokw_gz.json" \
  --account "awelmarra=UCXm8vdv9eljhySa9HjHPaOQ=/tmp/tok_aw.json" \
  --account "sakina=UCxC-3g835bzMyIvTZ5Ba-Ag=/tmp/sk_token.json"
```

It prints every video with privacy, views, likes and comments, then the public-only and
all-videos sums, labelled with the UTC time of the read. It does not read
`statistics.viewCount` at all, and says so on every run.

The token paths change when the credentials move to the vault
(`docs/credential-vault-plan.md`); the command shape does not.
