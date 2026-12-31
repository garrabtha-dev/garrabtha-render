---
id: first-comment-scope
type: procedure
---
# The Amazon first comment: which token can post it

`commentThreads.insert` needs the `youtube.force-ssl` scope. Without it the API
answers HTTP 403, "Request had insufficient authentication scopes"
(`ACCESS_TOKEN_SCOPE_INSUFFICIENT`), and reading comments back
(`commentThreads.list`) fails the same way, so a comment id cannot be fetched
either.

State of the four channel grants on 2026-12-08:

| channel | youtube.force-ssl |
| --- | --- |
| awelmarra (أول مرة أعرف) | yes |
| سكينة | yes |
| ezaytekhtar (إزاي تختار) | **no** |
| ganyahziyada (جنيه زيادة) | **no** |

So an ezaytekhtar or ganyahziyada episode cannot get its first comment through
`tools/yt_comment.py` on the current grant.

**The standing method for those two channels is the UI route below.** It is
proven (ez-025, 2026-12-08, both videos) and the text comes from
`tools/first_comment.py`, so the affiliate tag cannot be mistyped. Do not ask the
channel owner to re-authorise the grant for this: the result is the same and it
is not work worth his attention. Raise the gap only if the UI route itself fails
or the browser session cannot reach that channel.

1. Re-mint that channel's token with `https://www.googleapis.com/auth/youtube.force-ssl`
   added (the clean fix, one consent screen for the channel owner).
2. Post it through the YouTube UI in the cloud browser. The browser session must
   be signed into **the channel that owns the video** — a comment posted from any
   other channel appears under that other channel's name:
   - open `https://www.youtube.com/`, open the account menu and read the active
     channel name at the top; switch it if it is not the right one
     («تبديل الحساب», then the channel row);
   - open the video, click «إضافة تعليق...», click into the editor, type the text
     from `tools/first_comment.py`, click «تعليق»;
   - on a Short, open `https://www.youtube.com/shorts/<id>` and click
     «عرض التعليقات» first;
   - verify with `videos.list part=statistics` (`commentCount`) and by reading the
     comment on the page;
   - **switch the session back to the channel it was on before**, then re-open the
     account menu and read the active channel name again. That read-back is what
     stops the next task from posting to the wrong channel.

Never post the comment from another channel's token or session: the comment
appears under that channel's name.

The synthetic-media status field (`containsSyntheticMedia`) stays answered
truthfully and is never turned off to hide YouTube's own "بالذكاء الاصطناعي"
label. That label is the platform's disclosure, not text of ours.

## Per-channel route, from 2026-12-13

| channel | route | what actually happened (checked 2026-12-29) |
| --- | --- | --- |
| ezaytekhtar | `comment-after-publish.yml` with the channel's token | **works.** ez-017 (JZzsuXKIDtI, jm0EluGa8BI) published 14:00Z and the cron posted both comments at 14:40Z; read back with `action=comments`: author @ezaytekhtar, text from `tools/first_comment.py` |
| awelmarra | `comment-after-publish.yml` with the channel's token | **works.** aw-010 (fGcsFfoHDRo, codqFlczkJY) published 16:00Z, commented 16:39Z |
| ganyahziyada | none by design | `channels/ganyahziyada.json` carries `upload.comments: description_only`, so `comment_after_publish.py` skips it on purpose and the affiliate link goes in the description only. Not a scope problem and not a failure |
| سكينة | `tools/yt_comment.py` with that channel's token | unchanged |

The table above used to say ezaytekhtar and ganyahziyada had no `youtube.force-ssl` and needed a browser UI route. That was wrong for ezaytekhtar on 2026-12-29: the API posted comments there with no UI step. The 403 seen at render time is the timing rule below, not a missing scope. Read the live state (`youtube.yml action=comments`) before trusting this table.

**Timing rule (learned the hard way, 2026-12-13):** post the comment only after
the video reads `public`. On a scheduled video (`privacyStatus: private` with a
`publishAt`), `commentThreads.insert` answers HTTP 403 "The comment thread could
not be created due to insufficient permissions" even on a grant that carries
`youtube.force-ssl`. The four Shorts staged on the night of 2026-12-12 all hit
this: aw-045, aw-054, aw-048 and gz-014 uploaded fine and their comment step
failed with that 403. It is a privacy-state problem, not a scope problem, on the
awelmarra and سكينة grants. So the comment is a second step, run after the flip,
never a step of the upload run.

On the UI route the session must be signed into the channel that owns the video,
and it is switched back and read back afterwards, as above.

## The link goes in the description AND the first comment (2026-12-13)

Marwan's instruction, verbatim: «واهم حاجة رابط المنتج من الافلييت» then «اول كومنت ووصف».
This replaces the older "comment only, never in the caption" rule.

1. The link is the **product's own amazon.eg page** with `tag=1234560c6b-21`, not the
   amazon.eg home page, whenever the product has a listing.
2. It goes in **both** places: every description variant (16x9, 9x16, short) and the
   first comment, with the disclosure line.
3. Where the product genuinely has no Amazon listing, the tagged link still goes in and
   the description keeps the neutral "معرفناش نتحقق من عرض أمازون للموديل ده" sentence.
4. `tools/first_comment.py` builds the block (listings.json `amazon_links` first, then an
   Amazon card, then the tagged home page) and refuses any url without the tag.
   `tools/affiliate_link.py --episode X --check` fails when a description lacks it;
   `--write` adds it. Run `--check` as part of the gates and before an upload.
5. `tools/affiliate_link.py --episode X --check` now runs in `render.yml`'s
   fact-check gate, so a package whose description lacks the tagged link cannot
   reach the upload step on any channel. It was documented from 2026-12-13 but not
   wired in until sk2 shipped with the link in the comment only.
6. The comment is still posted only after the video reads public, and `commentCount` plus
   the comment text are read back afterwards. An upload with no confirmed comment is a
   failure to report the same day, never something to leave silent.

**Amazon is readable through the crawler, not the browser.** On 2026-12-13 the Anker A1383
product page returned "EGP2,230.00 ... In Stock" through `tools web_fetch` while the cloud
browser still could not open amazon.eg. So product links are obtainable: read the product
page with the crawler, take its `/dp/<ASIN>` url, and append the tag. The older note that
"amazon.eg is unreachable" was true of the browser only.

## Re-minting the token: declined on purpose (2026-12-13)

Re-minting an ezaytekhtar or ganyahziyada grant with `youtube.force-ssl` would fix the
API route in one step, and it is **not** the plan. It puts a consent screen in front of
Marwan for a problem the UI route already solves, so it is a decision we have taken and
closed, not a pending gap. The UI route above is the standing method for those two
channels. Do not re-open this by testing `tools/yt_comment.py` against ez or gz: the
answer is known and the call is wasted. A fresh run that finds a 403 on those two
channels should go straight to the browser.

## What the UI route actually did (2026-12-13, one pass)

- `itgHMUex-OM` (ez-013): posted as @ezaytekhtar, read back on the page with both
  Liberty 5 and Liberty 5 Pro product links.
- `TdyfvvXck1U` (ez-020): existing generic store link edited to the Kenwood BLM45
  product link; the page shows «تم تعديله».
- `TZbmfCs_-b4` (gz-014): edited to the Bosch BGS412234 and Panasonic MC-CL605 links.
- `D8boD07Xh2I`, `adQveV0JIAE`, `zeqeJ7bfBXs` (aw-045, aw-054, aw-048): **not posted**.
  All three still read `private` with `publishAt` 06:00, 08:00 and 10:00 UTC, so the
  timing rule above applies. They wait for the post-publish pass.

Working notes for the next UI pass, so it is not rediscovered:
- `studio.youtube.com/channel/<UC…>` switches the Studio channel but **not** the
  commenting identity on youtube.com. Use `https://www.youtube.com/channel_switcher` and
  read the masthead avatar back; the switch sometimes needs the click twice.
- Studio's own comments page (`/video/<id>/comments`) answers «حدث خطأ» for these
  channels. Edit from the watch page: «قائمة الإجراءات» → «تعديل», replace the editor
  text, «حفظ».
- The comment editor is not exposed as a textbox in the accessibility tree, so
  `form-input --ref` cannot target it. Click into it, select its contents and insert the
  text, then read the editor's own text back before saving.

## Update, 2026-12-13 14:33Z

The workflow's own "Post the first comment" step succeeded on ez-107 (EFxGdXOWmAE, comment id Ugw6aXK82m6GMHyQKDd4AaABAg) with the YT_REFRESH_TOKEN stored in the repo secrets, after the same step failed with ACCESS_TOKEN_SCOPE_INSUFFICIENT on ez-106 at 13:02Z. So the channel authorisation behind that secret now carries the comment scope for ezaytekhtar. Treat the API route as the first try for ez and keep the browser UI route as the fallback; check the run log each time, and when the step fails, post in the browser before calling the upload finished.

## 2026-12-24: what actually happens per channel

Measured today, with the page open in the cloud browser and the API called for the
same videos:

| channel | commentThreads.insert | visible on the page | commentThreads.list |
| --- | --- | --- | --- |
| awelmarra-eg | works | yes, 23 of 23 recent videos | works |
| ezaytekhtar | returns a comment id | **yes** (verified on two videos, tag present) | returns 0 - the read is the broken half, not the write |
| sakina-egypt | returns a comment id | **yes** (verified on four videos) | returns 0 for the new ones |
| ganyahziyada | returns a comment id | **no** - three videos checked by eye, no comment appears | 403 insufficientPermissions |

So a 403 on the read is not proof that the comment is missing. Read the video page
in the browser before posting a second one, or the channel ends up with duplicates.

A token that has `youtube.force-ssl` on one channel can read **any public video's**
comments: `tools/list_comments.py --channel awelmarra-eg --video <any id>` works and
is how a channel whose own grant cannot read was checked today.

The UI identity switch is not scriptable from the page: on `/channel_switcher` and
in the account menu the channel rows are plain StaticText with no ref and no anchor,
so a JS click on them does nothing and the identity stays on the previous channel.
A comment typed after that switch posts **as the old channel** - it happened today on
tAm0JFV3tEM, was noticed because the page read back "@ezaytekhtar", and was deleted
through the comment's own action menu (قائمة الإجراءات → حذف → حذف). Verify the
author name on the page after every post; never trust that the switch took.

## 2026-12-24: the description is the commission path that works everywhere

Audited every public video in the last 30 days on all four channels through
`videos.list part=snippet` (no comment scope involved).

The first pass read only the newest 50 uploads per channel and reported 136 videos,
all carrying the tag. That was wrong: it was a page, not the window. The corrected
tool pages through the whole uploads playlist.

| channel | public videos in 30 days | description carried tag=1234560c6b-21 | now |
| --- | --- | --- | --- |
| ezaytekhtar | 121 | 115 | 121 |
| awelmarra-eg | 71 | 49 | 71 |
| ganyahziyada | 64 | 56 | 64 |
| sakina-egypt | 13 | 13 | 13 |

36 descriptions were missing the tag, all on videos published 2026-12-06..13. On the
standing instruction they were repaired through the API (a deliberate rerun with
`fix=yes`; the scheduled pass only reads), and the re-audit returned 269 of 269.
Two pages were checked by eye afterwards: the block appears once, the original
description is intact, and there is no second Amazon block.

A read straight after a write can still return the old description, so the tool now
prints what it wrote and what the read showed instead of claiming a fix it did not
see.

**ganyahziyada's comments do not appear at all.** The API accepts the insert and
returns a comment id, the page shows no comment, and the channel's own grant cannot
read comments back (403 insufficientPermissions). Three videos were checked by eye
on 2026-12-24: no comment on any of them. So on that channel the description is the
only commission path that works. Fixing it needs either the channel owner's consent
with `youtube.force-ssl` or a real (non-scripted) identity switch in the UI; neither
is worth the owner's attention right now, and the description carries the link on
all 64 videos.

## 2026-12-24: the videos that were published before the comment gate

The full-window comment audit (`comment-audit.yml`, 20:10Z) found 40 public videos
without their own channel's tagged comment:

| channel | public in window | own tagged comment | without | unreadable |
| --- | --- | --- | --- | --- |
| ezaytekhtar | 121 | 87 | 34 | 0 |
| awelmarra-eg | 71 | 65 | 6 | 0 |
| ganyahziyada | 64 | 0 | 0 | 64 |
| sakina-egypt | 13 | 13 | 0 | 0 |

All 40 were published 2026-12-06..12, the first week, before the comment became a
gate. On ez and aw the comment reads work, so the zero is a real zero (`threads seen:
0`), not an API false zero. They are recorded, not posted against: posting is a
separate deliberate step.

## الحذف: تعليقاتنا بس (main، 31 ديسمبر 2026)

السبب: تعليق الأفلييت نزل مرتين على ez-156 في 31 ديسمبر — واحد من
`comment-after-publish` بعد النشر وواحد من dispatch يدوي ما قراش التعليقات الأول.

- **`action=comment` ترفض** تكتب لو الفيديو عليه أصلًا تعليق من حساب القناة نفسه.
  الفحص جوه `tools/yt_comment.py` مش في انتباه اللي بيشغّل.
- **`action=comment-ids`** تطبع التعليقات بأرقامها وهل هي من القناة ولا لأ.
- **`action=delete-comment`** بتمسح تعليق واحد بالرقم بالظبط، وبالشروط دي:
  التعليق على نفس الفيديو، و`authorChannelId` بتاعه هو نفس رقم القناة اللي
  الـAPI بيرجعه لـ`channels.list(mine=true)` بنفس التوكن. أي تعليق لحد تاني
  بيترفض ومكتوب السبب ورقم صاحبه. مفيش «امسح كل تعليقات الفيديو».
- بعد الحذف الأداة بتقرا تعليقات الفيديو تاني وبتطبع اللي فاضل، عشان التأكيد
  يبقى من الـAPI مش من نجاح الحذف.

**تعليقات الناس مش بتاعتنا: ممنوع تتحذف** — لا بإيد agent ولا بأي أداة هنا.

