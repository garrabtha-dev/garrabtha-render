# Publishing routes, and the one-time list

What posts where today, and the short list of things that need Marwan once.

## Working now, no human step beyond a browser session

| platform | route | what it reads |
|---|---|---|
| YouTube | YouTube Data API, channel grant in this repo's secrets | `episodes/<ep>/youtube.json` |
| TikTok | Metricool free tier, driven by a browser publisher | `episodes/<ep>/publish/tiktok.json` |

The TikTok browser route depends on a signed-in session in the cloud browser
profile, and it waits on that login existing. A session that expires or a
challenge that appears is the failure mode.

## Stopped: nothing drives facebook.com through the browser

Facebook is API-only. No run, agent or workflow may open facebook.com in the
cloud browser for any reason: no publishing, no Page settings, no Meta Business
Suite reads. Site guidance warns that automated sessions there can trigger
checkpoint locks on the account, and the signed-in identity on that browser
profile could not be verified as the channel's admin account rather than
Marwan's personal one. His personal account is never touched, so an unverified
session is a stop. Decided 2026-12-06 by Marwan's instruction via the main agent.

Facebook and Instagram publishing are parked on the Meta Graph API route (app
registration and review under the project identity). Not started; it will be
scoped separately.

## Blocked

**Instagram.** No publishable surface in the web app, and the API route needs the
Meta app below. Nothing to do until one of those changes.

## What Marwan has to do, once

1. **TikTok:** the project's TikTok account connected to Metricool's free tier,
   signed in on the browser profile the publisher uses, with the account able to
   post. Nothing else — the disclosures are set per post.
2. **Instagram, only if we choose the API route:** make the account a
   professional (Business or Creator) account and link it to the Facebook Page.
   Then the Meta app and its review are ours to do, not his.

Everything else — app creation, audits, reviews — is parked. It is free, it is
slow, and it is not started until it is scoped.

## The vertical MP4 for the social publisher

The Short that goes to YouTube is `out/<slug>_short.mp4` from the episode's render,
1080x1920. The render lives only in the Actions artifact of the run that uploaded it,
never in the repo, so to hand a Short to the social publisher:

  gh run download <run_id> -n <slug>-render -D /tmp/dl/<slug>
  cp /tmp/dl/<slug>/out/<slug>_short.mp4 /downloads/social/<slug>_<videoId>_vertical.mp4

`<slug>_9x16.mp4` is the full vertical master (the whole episode), not the Short: the
Short is the cut, and it is the one with the `_short` suffix. Give the dimensions and
the duration from ffprobe next to each file, and never send a YouTube link instead.
