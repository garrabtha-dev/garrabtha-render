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

## How each platform gets posted today

**YouTube — API, working.** The channel grant lives in this repo's secrets and
uploads private. One gap: no `youtube.readonly`, so a video's state cannot be
read back after upload (403 `insufficientPermissions`); the upload response is
all we can show.

**TikTok — browser, working.** A browser publisher signs into Metricool's free
tier and schedules the post from `tiktok.json`, with the commercial-content and
branded-content disclosures set on the post itself. This route has already
carried a scheduled post end to end.

**Facebook — browser, working.** Meta Business Suite in the browser publishes
the Reel from `facebook.json`, with the square cover for a feed post.

**Instagram — blocked.** No browser route yet (the web app does not render a
publishable surface), and the API route needs a Meta app. Parked.

## Parked: the API routes

Free, but each needs something only Marwan can do, so they are not the path
today.

- **TikTok Content Posting API.** Registered app, Content Posting API product,
  `video.publish` approved, account authorisation, then an audit: *all content
  posted by unaudited clients is restricted to private viewing until the client
  passes an audit*. https://developers.tiktok.com/doc/content-posting-api-get-started
- **Meta / Instagram Content Publishing.** Instagram *professional* account
  linked to a Facebook Page, a Meta app with Advanced Access for
  `instagram_content_publish`, Business Login for Instagram, media on a public
  URL, app review. https://developers.facebook.com/docs/instagram-platform/content-publishing
- **Commercial schedulers other than Metricool's free tier** (Buffer and the
  paid Metricool tiers) add a subscription and give a third party posting
  rights, without removing any of the above.

See `docs/publishing-routes.md` for the one-time list.
