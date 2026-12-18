# The comment handle, and how to switch it

The cloud browser is signed in once, to garrabtha@gmail.com, and that Google
account owns all four channels: @ezaytekhtar, @sakina-egypt, @awelmarra-eg,
@ganyahziyada. YouTube posts a comment under whichever channel is *active* in
the session, not under the video's channel. Left alone, every comment lands as
@ezaytekhtar.

Switch the session to the video's own channel before commenting. Verified
working on 2026-12-17:

1. Open https://www.youtube.com/ and click the account menu
   (`button "قائمة الحسابات"`).
2. Click `link "تبديل الحساب"`.
3. On the panel (or at https://www.youtube.com/channel_switcher) the channel
   rows are `ytd-account-item-renderer` elements whose text holds the handle.
   They are not exposed as links or buttons in the accessibility tree, so click
   the row from the page: select the `ytd-account-item-renderer` whose text
   matches the handle and call `.click()` on it.
4. Confirm: open the account menu again. The first line is now
   "<channel name> @<handle>". Record that handle.
5. Post the comment as usual (box, focus #contenteditable-root, keystrokes,
   click تعليق), then verify it in the video's own comment list.
6. Switch back to @ezaytekhtar the same way and confirm the menu reads
   "إزاي تختار @ezaytekhtar".

Everything runs inside one Google account, so no sign-in or 2FA is involved.

## 2026-12-18 04:40: الجلسة المحفوظة مش هي القناة

البراوزر المحفوظ بيسجّل دخول باسم **@ezaytekhtar**. الحساب الواحد مالك أربع قنوات:
@ezaytekhtar، @awelmarra-eg، @ganyahziyada، @sakina-egypt.

gz-173 اتحط تعليقه صح بس بعد ما بدّلت القناة من قائمة الحساب. لو كتبت على طول، التعليق
كان هينزل من @ezaytekhtar على فيديو gz — وده غلط مش باين، لأن الفيديو هيفضل شغال.

القاعدة:
1. قبل أي تعليق، افتح `#avatar-btn` واقرأ الاسم.
2. لو مش القناة الصح: `تبديل الحساب` → اختار القناة → أعد تحميل صفحة الفيديو.
3. بعد النشر، اتأكد من `#author-text` جوه `ytd-comment-thread-renderer` إنه القناة الصح — مش من الاسم اللي في القائمة.
4. رجّع الجلسة على @ezaytekhtar بعد ما تخلص، عشان شغل ez الجاي.
