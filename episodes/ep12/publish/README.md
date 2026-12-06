# Posting kit for ep12

Written by `tools/make_publish.py` from the episode's own metadata and
`episodes/ep12/publish.json`. Nothing here posts anything.

| file | what it is |
|---|---|
| `tiktok.json`, `instagram.json`, `facebook.json` | video to post, cover, caption, hashtags, and how much of the caption shows before "more" |
| `cover_vertical_1080x1920.png` | the Short's cover, bottom kept clear for the platform's own buttons |
| `cover_square_1080x1080.png` | square crop for a Facebook feed post |

The video for all three is `out/ep12_short.mp4` — 52.44 s, 1080x1920. One cut,
three captions: the edit does not change between platforms, the words and the
cover do.

## What the machine can do today, per platform

**YouTube — working.** The channel grant lives in this repo's secrets and
uploads private. The one gap: the grant has no `youtube.readonly`, so a video's
state cannot be read back after upload (403 `insufficientPermissions`). The
upload response is all we can show.

**TikTok — blocked, free to close.** The Content Posting API is free: a
registered app, the Content Posting API product, the `video.publish` scope
approved, and the account authorising the app. One hard catch: *all content
posted by unaudited clients is restricted to private viewing until the client
passes an audit*. So a TikTok post today would go up private, same as YouTube,
until the audit is done.
Source: https://developers.tiktok.com/doc/content-posting-api-get-started

**Instagram — blocked, free to close, needs an account change first.** The
Content Publishing API needs an Instagram *professional* account (Business or
Creator) linked to a Facebook Page, a Meta app with Advanced Access for
`instagram_content_publish`, Business Login for Instagram, and the media on a
public URL. Free, but it is app review, not a toggle.
Source: https://developers.facebook.com/docs/instagram-platform/content-publishing

**Facebook — same Meta app as Instagram.** A Page, a Page access token and the
Page publishing permissions; Reels publishing goes through the same Graph
family. One app review covers both if they are requested together.

**Metricool, Buffer and the like** are commercial schedulers: a paid tier for
automated posting, plus handing a third party posting rights on the channel.
They are a shortcut around the app review, not a free one, and they still need
the same professional accounts underneath. The native APIs above are free and
are the shorter path.

## Smallest plan to close each gap

1. **TikTok (about a day, no card).** Register an app under the project email,
   add Content Posting API, request `video.publish`, post one video from the
   sandbox to prove the flow, submit the audit. Until the audit passes, every
   post is private.
2. **Meta, one app for both (about a week, mostly waiting).** Create the Meta
   app, attach the channel's Instagram professional account and a Facebook
   Page, request Advanced Access for `instagram_content_publish` and the Page
   publishing permissions with a screen recording of the flow.
3. **What only Marwan can do:** the Instagram account has to become
   professional and be linked to a Page, and the TikTok and Meta apps have to be
   created under the project's identity. The machine cannot create accounts or
   accept platform terms on his behalf.

Until 1 and 2 are through, the machine's no-human-step part ends at this
folder: cut, covers and words ready, posting by hand in three places.
