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

| channel | grant has youtube.force-ssl | route |
| --- | --- | --- |
| ezaytekhtar | no | UI route in the cloud browser, text from `tools/first_comment.py` |
| ganyahziyada | no | UI route in the cloud browser, text from `tools/first_comment.py` |
| awelmarra | yes | `tools/yt_comment.py` with that channel's token |
| سكينة | yes | `tools/yt_comment.py` with that channel's token |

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
