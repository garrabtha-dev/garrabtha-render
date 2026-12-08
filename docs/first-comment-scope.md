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
`tools/yt_comment.py` until the grant is re-minted with the extra scope. Two ways
to post one in the meantime:

1. Re-mint that channel's token with `https://www.googleapis.com/auth/youtube.force-ssl`
   added (the clean fix, one consent screen for the channel owner).
2. Post it through the YouTube UI in the cloud browser: switch the signed-in
   channel to the one that owns the video, open the video, click
   «إضافة تعليق...», type the text from `tools/first_comment.py`, click «تعليق»,
   then switch the channel back. On a Short, open
   `https://www.youtube.com/shorts/<id>`, click «عرض التعليقات» first. Verify with
   `videos.list part=statistics` and read `commentCount`.

Never post the comment from another channel's token: the comment appears under
that channel's name.
