# Publishing routes, and the one-time list

What posts where today, and the short list of things that need Marwan once.

## Working now, no human step beyond a browser session

| platform | route | what it reads |
|---|---|---|
| YouTube | YouTube Data API, channel grant in this repo's secrets | `episodes/<ep>/youtube.json` |
| TikTok | Metricool free tier, driven by a browser publisher | `episodes/<ep>/publish/tiktok.json` |
| Facebook Reels | Meta Business Suite, driven by a browser publisher | `episodes/<ep>/publish/facebook.json` |

Both browser routes depend on a signed-in session in the cloud browser profile.
A session that expires or a challenge that appears is the failure mode; the
publisher re-signs-in and carries on.

## Blocked

**Instagram.** No publishable surface in the web app, and the API route needs the
Meta app below. Nothing to do until one of those changes.

## What Marwan has to do, once

1. **TikTok:** the project's TikTok account connected to Metricool's free tier,
   signed in on the browser profile the publisher uses, with the account able to
   post. Nothing else — the disclosures are set per post.
2. **Facebook:** the channel's Page reachable in Meta Business Suite on the same
   browser profile, with Reels publishing allowed for the Page.
3. **Instagram, only if we choose the API route:** make the account a
   professional (Business or Creator) account and link it to the Facebook Page.
   Then the Meta app and its review are ours to do, not his.

Everything else — app creation, audits, reviews — is parked. It is free, it is
slow, and it buys nothing the browser routes do not already do.
