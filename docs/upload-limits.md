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

# Which links are actually clickable

From https://support.google.com/youtube/answer/13748639 (read 2026-12-07): "To reduce
spam and scam attempts, URLs placed in YouTube Shorts comments and Shorts descriptions
are non-clickable."

| Where the link sits | Clickable |
| --- | --- |
| Channel profile links | yes |
| URLs in long-form video comments and descriptions | yes, and adding external links needs advanced features |
| URLs in Shorts comments and Shorts descriptions | no |
| Posts | no |
| YouTube Shopping affiliate links | yes |

Consequence for this repo: the tagged amazon.eg link in a Short's description or first
comment is visible and honest, but nobody can tap it. The clickable route is the
channel profile link (a Studio edit, not an API field) or a long-form video's
description. Never describe a Short's comment link to Marwan as a purchase path.

## API quota buckets (verified 2026-12-08)

Read from https://developers.google.com/youtube/v3/determine_quota_cost at 2026-12-08
06:31 Cairo: "The `search.list` and `videos.insert` methods have their own quota buckets.
Each of these methods has a default daily limit of 100 per day. The quota cost is 1 per
call."

Consequences:
- An upload does not draw on the 10,000-unit general bucket. The earlier 1,600-units-per-
  insert figure is wrong and must not be repeated.
- `videos.insert` has its own ceiling: default 100 per day per project, 1 per call.
- `search.list` has its own ceiling too (100/day), so search traffic cannot starve uploads.
- A `quotaExceeded` on a non-upload call is the general bucket, not the upload bucket, and
  the cause has to be read from the project console rather than inferred.
- `uploadLimitExceeded` is YouTube's per-channel cap and is a separate thing entirely; see
  the top of this file.

## Measured in the project console, 2026-12-08 10:19 Cairo

Project `garrabtha-render`, number 140677909276, YouTube Data API v3, Quotas page,
read after the Pacific-midnight reset (current usage at that moment was 0% on every row):

| Quota | Limit |
| --- | --- |
| Video Uploads per day | 100 |
| Video Uploads per minute | 100 |
| Search Queries per day | 100 |
| Search Queries per minute | 100 |
| Queries per day (general bucket) | 10,000 |
| Queries per minute | 1,800,000 |
| Video Batch Get Stats per day | 10,000 |

So on this project uploads are not the scarce resource: 100 inserts a day against a
pipeline that renders a handful. The thing that stops an upload here is YouTube's own
per-channel daily upload cap, which is a platform limit and does not appear in this
table at all.

Observed on 2026-12-08: awelmarra-eg refused an insert at 10:16 Cairo (00:16 Pacific,
after the quota reset) with HTTP 400 `uploadLimitExceeded`, "The user has exceeded the
number of videos they may upload." That is about sixteen hours after the ten uploads of
2026-12-07, so the channel cap is not tied to the Pacific quota day.

## Measured on 2026-12-13 (ganyahziyada)

Twelve uploads on the channel were accepted between 00:00 and 16:12Z. The thirteenth, gz-157 at 2026-12-13T16:12Z, was refused:

```
ERROR: upload start failed: HTTP 400
"message": "The user has exceeded the number of videos they may upload."
"reason": "uploadLimitExceeded"
```

So the working ceiling is **12 to 13 uploads in a rolling 24 hours**, not 10. Plan a channel's day around 12, treat the thirteenth as the likely wall, and stop the channel for 24 hours from the moment of the refusal. A long episode counts as two uploads (16x9 plus its 9x16), a Short-only run as one.

The same wall was not reached on ezaytekhtar (11 uploads) or awelmarra (11 uploads) on the same day, so 12-13 is the only measured ceiling; do not assume it is higher on another channel without a refusal to prove it.

## 2026-12-13 evening: no refusal at 15 (ez) or 17 (aw)

After the gz refusal, both other channels kept going the same evening with no wall:

- ezaytekhtar reached **15** uploads in the rolling window (last one ez-112, 2026-12-13T16:39Z) with no refusal.
- awelmarra reached **17** uploads (last one aw-024, 2026-12-13T17:44Z) with no refusal.

Two readings fit this: either the ceiling is higher than 13 on these channels, or the window is a moving 24 hours that had already begun to free the previous day's slots. Only a refusal settles which. Until one is logged, keep the plan at 12 per channel per day and treat the number that matters as the one measured on the channel that refuses first, with the exact time recorded.

## 2026-12-13T17:50Z: awelmarra refused its 18th

awelmarra accepted **17** uploads in the rolling window (the last accepted one was
aw-024, 17:44Z) and refused the eighteenth, aw-051, at 2026-12-13T17:50Z:

```
"message": "The user has exceeded the number of videos they may upload."
"reason": "uploadLimitExceeded"
```

So on awelmarra the measured ceiling is **17 in a rolling 24 hours**, refused at the
18th, with the refusal at 17:50Z. That settles the earlier ambiguity for this
channel: the window is not simply freeing old slots, the ceiling is higher than the
13 gz showed. Treat 17 as aw's measured number until a later refusal says otherwise,
keep gz's 12-13 as its own, and stop a channel for 24 hours from its own refusal
time (aw is out until 2026-12-14T17:50Z).

## Product images: the Jumia CDN answers plain HTTPS (2026-12-16)

The product page is behind a bot wall - curl gets a 5.7 KB block page - but the image CDN is
not: `https://eg.jumia.is/unsafe/fit-in/680x680/filters:fill(white)/product/<xx>/<digits>/1.jpg`
downloads with curl from the workspace box. The path is the SKU reversed in pairs: SKU
133633376 -> `product/67/3336331`, SKU 134793511 -> `product/11/5397431`.

Read the `og:image` off the page through the cloud browser to get the exact URL, then fetch
the bytes with curl. That replaces the base64-through-the-browser route for ez-140 and every
price package after it.

## The rule from 2026-12-16: the long first, the cap is the only brake

Marwan's correction, after a day where ez and aw each shipped four Shorts and no long:

- The daily long is the FIRST dispatch on every channel, before any Short. The long is what
  carries the full comparison and the description where the affiliate link converts. Shorts
  fill whatever upload room is left after it.
- If a channel can only afford one upload in a day, that upload is the long.
- There is no four-a-day ceiling. It was invented here, it is not Marwan's limit and not the
  platform's. The only brake is the channel's own cap: publish until YouTube refuses, then
  stop that channel and record it in `state/upload_caps.json`.
- `tools/daily_report.py` is the nightly count in that shape: per channel, how many longs and
  Shorts went public, how many uploads were used against the observed cap, and whether the day
  is a failure. A day with no long on a channel that still has room is the failure to report.

## قاعدتان بعد 2026-12-18 (من مروان، عبر main)

**١) أي عملية API بالجملة (sweep، إصلاح جماعي، تحديث ميتاداتا لكل الفيديوهات) بتتشغّل على تلات مراحل:**
   - تتأكد من الكوتة المتبقية قبل ما تبدأ (تشوف الكمية اللي هتتصرف، ومقارنتها باللي فاضل، والرفع محسوب).
   - تتنفذ على ٢–٣ فيديو الأول، وتتقرا النتيجة من الـAPI — مش «رجع 200» بس، لازم القيمة تتخزن فعلاً.
   - لو الـ٢–٣ نجحوا فعلاً، تتوسع على الباقي. لو مش بينفع، تتوقف من غير ما تصرف الباقي.

**٢) الرفع أولوية على أي عملية تانية.** لو الكوتة مش كافية للرفع ولسweep مع بعض، الرفع بياخد الكوتة، وأي حاجة تانية تتنفذ في وقت فراغها.

السبب: في 2026-12-18 تشغيل sweep على كل الفيديوهات دفعة واحدة خد الكوتة، وطلع مش نافع أصلاً (يوتيوب مش بيحفظ containsSyntheticMedia من videos.update)، والرفع وقف نص يوم. الـ٢–٣ فيديو كانوا هيكشفوا ده من غير الخسارة دي.

## ما هو معروف عن الإفصاح، وما هو مش معروف (main، 2026-12-18)

المتأكد منه بالقياس:
- `videos.update` ما بيثبتش `containsSyntheticMedia`: القيمة بترجع null بعد التحديث.
- قراءة الـAPI بترجع الحقل null بعد الفليب.

اللي **مش** متأكد منه، وممنوع يتقال كأنه حقيقة:
- إن الفيديو نفسه اتنشر من غير إفصاح. الحقل ممكن يكون موجود ويوتيوب مش بيظهره في القراءة.
- فالفحص الحقيقي هو اللي المشاهد بيشوفه: العلامة على صفحة الفيديو في المتصفح. حقل الـAPI إشارة تانية، مش الحكم.

ومسار «الرفع public من الإنشاء» **مرشح تحت الاختبار** مش المسار المعتمد. gz-163 هو اللي بيقرر: لو العلامة ظهرت للمشاهد يبقى مسار، ولو لأ بندور تاني.

## قرار main، 2026-12-19 05:39: المسار القديم مش ساقط

مروان قال: aw-098 ما يترفعش غير بعد ما نتيجة gz-163 تبان، وبالطريق اللي النتيجة دي بتقوله.

- **العلامة ظاهرة على gz-163** ← مسار «public من الإنشاء» يمشي، وaw-098 عليه.
- **العلامة مش ظاهرة على gz-163** ← نرجع للطريق القديم (private + flip)، لأنه هو الطريق اللي إحنا متأكدين إنه بينشر. gz-174 Short عليها العلامة النهاردة واترفعت بالطريق القديم، فالقديم مش ساقد.
- **النتيجة مش واضحة أو الاختبار ما اشتغلش** ← aw-098 تفضل جاهزة وما تترفعش.

الحكم من اللي المشاهد بيشوفه على الصفحة بس. وجود المسار في الكود مش دليل إن الاختبار عدّى.

النتيجة بتتكتب في `state/disclosure_path.json` (verdict: public_at_insert / flip / unclear) عشان الـwake اللي بعد الاختبار يقراها بدل ما يخمّن.

**اللي اتأكد النهاردة (2026-12-19 05:10 Cairo):** صفحة gz-174 Short (Wm4faFGw3L0) بتعرض العلامة للمشاهد — الـalt بتاع الصورة بيقول «الذكاء الاصطناعي: تم إنشاء المحتوى باستخدام الذكاء الاصطناعي». الفيديو ده اترفع بالطريق القديم، فده بيضعّف فرضية إن الـflip بيمسح العلامة.
**اللي لسه مش متأكد:** هل الرفع public من الإنشاء بيحفظ العلامة من غير flip — ده اللي gz-163 هيقوله.

## Measured 2026-12-22: the general bucket ran out

The 2026-12-08 reading above (inserts on their own bucket, 1 unit each) does not
match what happened on 2026-12-22. At 02:55Z the general bucket answered
`quotaExceeded` on a plain `playlistItems.list`, which blocked two uploads
(aw-083, aw-069) before they could insert.

The arithmetic that fits: six inserts went out on 2026-12-21 (ez-149 rebuild,
ez-075, sk-006, aw-082, gz-193 long and Short). Six times 1,600 is 9,600 units,
and a day of listing, snapshots and reports is a few hundred more. That lands on
the 10,000 ceiling exactly. Reads alone cannot: every render run in the repo lists
a channel two or three times, tens of units, not thousands.

So treat 1,600 units per insert as the working cost until the project console says
otherwise, and treat 10,000 units a day as **about six uploads across all four
channels**. That is below a full day of long-plus-Short on every channel, so the
publishing plan has to be told about it rather than discovering it at 06:00.

Read the console (project 140677909276, YouTube Data API v3, Quotas) before
changing this note again.

## Corrected again 2026-12-22 (official table)

Read from https://developers.google.com/youtube/v3/determine_quota_cost on 2026-12-22:

- `videos.insert` has its **own bucket: 100 calls a day, 1 unit each**. It does not
  draw on the 10,000. The 1,600-units-per-insert figure in the section above is
  wrong, and the six-uploads-a-day ceiling that was built on it today was wrong too.
- `search.list` also has its own bucket: 100 calls a day.
- Everything else shares **10,000 units a day**: playlistItems.list 1, videos.list 1,
  channels.list 1, playlists.list 1, videos.update 50, thumbnails.set 50,
  captions.list 50, captions.insert 400, captions.update 450.

So the 06:00 `quotaExceeded` on a `playlistItems.list` was the general bucket running
out, and it was spent by **reads**, not uploads. `tools/api_meter.py` now records
every call with its cost to `state/api_calls.jsonl`, and `tools/quota.py` reports the
general bucket and the upload bucket separately, so the next report names the
consumer instead of guessing.

Multi-project sharding to raise the quota is explicitly against the developer
policies (owner ruling 2026-12-22): one project, and a formal quota increase request
is the only route if the general bucket turns out to be too small after the reads are
cut.
