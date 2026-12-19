# سكينة topic pool

The pool lives in `queue/sakina-egypt.json`. A row there is a **writing brief**, not a buildable package: `status: briefed` means the topic and its verses are ready, not that a package exists.

Each brief carries:
- the angle in one line, which is what the episode is actually about;
- the verses, copied verbatim from `references/quran.json` at writing time, with surah and ayah;
- `hadith: []` unless a hadith has already been identified with its collection, number, grade and who graded it;
- `dates: []` unless a date has a named source.

Building from a brief: write `episodes/<id>/religious.json` from the brief, add the Tanzil credit block to every description (`docs/sakina-credit.md`), then run `tools/check_religious.py --episode <id>` before any other gate. Nothing on this channel publishes without that gate passing.

Rule for adding to the pool: a verse goes in only from `references/quran.json`, never from memory. A hadith goes in only with collection + number + grade + grader. A date goes in only with a source. If a claim cannot be sourced, it is cut from the brief, not softened.

## الهوك: سؤال أو مفاجأة، مش وصف (main، 2026-12-19 15:46)

مروان على أول حلقة: «اللي يهمني الهوك اللي يجيب مشاهدات وفلوس». الحلقة كانت «الآية بتبدأ بأصغر حاجة» — وصف، مش شد.

القاعدة للقناة كلها: **الكارت الأول يسأل أو يفاجئ، وميكونش ملخص للحلقة.**

- «أصغر كلمة في القرآن، والله حذّر منها» — مفاجأة من نص الآية نفسها.
- «كلمة واحدة بينك وبين أهلك، القرآن نزل فيها آيتين» — نفس الحكاية من غير مبالغة.

والشرط اللي ميتكسرش: المفاجأة تطلع من النص نفسه. مفيش تفسير مضاف، ومفيش رقم أو وصفة مش في الآية.
