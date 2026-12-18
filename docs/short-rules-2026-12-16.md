---
id: short-rules-2026-12-16
type: procedure
---
# Two rules for every Short: twenty seconds, payoff before ten

From the 2026-12-16 read (docs/short-card-split-2026-12-16.md): averageViewDuration is
about 9.5 seconds in every group, whatever the video's length. The audience watches the
first ten seconds and then decides. averageViewPercentage is therefore mostly a measure
of how long the video is, and it is what the platform reads.

## Rule 1: a Short is capped at twenty seconds

A 40-second Short that holds 9.5 seconds scores about 24 percent; a 20-second one scores
about 47. Same audience, same behaviour, half the score.

- `tools/topic_package.py` now writes `max_seconds: 20`.
- `tools/check_short_length.py` fails a build whose rendered Short runs past 20.5 s, and
  warns when a package still declares the old 55. It runs in `render.yml` right after the
  render, on `out/*short*.mp4`, because the rendered master is what a viewer gets.

## Rule 2: the payoff lands before ten seconds

The payoff is what the video is for: the gap, the price, the answer. `tools/check_payoff.py`
walks the Short's clips in order, adds their durations (measured from `audio/<clip>.*` in
CI, word-count estimated when the audio is not there), and fails when the first number
lands past 10 s. A package can name the fact it is built around with `"payoff_fact": "gap"`
in `narration.json`, and then that fact is the one measured rather than any number. A Short
with no number at all warns, because a fact Short can be all prose (aw-059).

## Where the payoff actually falls in the current template

Measured from the published vertical masters, 2026-12-16, by card change:

| episode | length | running order |
| --- | --- | --- |
| ez-136 | 20.40s | hook 0-5.6, first price 5.6-14.3, gap 14.3-20.4 |
| ez-138 | 12.89s | gap 0-2, first price 2-8.4, then a prose clip to 12.9 |
| ez-139 | 16.03s | gap 0-2, first price 2-8.8, second price 8.8-16.0 |
| gz-167 | 19.40s | gap 0-2, first price 2-9.4, second price 9.4-19.4 |
| aw-059 | 17.28s | prose throughout, no number |
| aw-067 | 13.85s | speed 0-2, then two prose clips |

The builds since the second-beat test already open on the answer: the gap is spoken inside
the first two seconds, and the last price card lands at 8.4 to 9.4 seconds, just inside the
ten-second rule. ez-136, built before the test, put the gap at 14.3 of its 20.4 seconds.

The tight spot is the second price: 9.4 s of a 19.4 s Short leaves almost no room under a
twenty-second ceiling. A two-price Short needs its price clips tighter, not another clip.

## 2026-12-18: أربع كليبات على سقف الـ20 ثانية

ez-148 (غسالة أطباق، 3 إعلانات) كان الشورت فيه 4 كليبات: الافتتاح + تلات أسعار.
السقف محسوب على الصوت، والكليب عدّى 14 كلمة المحلية، بس الصوت طلع **24.79 ثانية** وفشل
البناء عند «Short length, measured on the audio».

السبب: السعر بالكلمات العربية طويل. «تسعة وعشرين ألف وأربعمية وتسعة وتسعين» لوحده
سبع كلمات، فتلات أسعار = ~12 ثانية من غير الافتتاح.

القاعدة اللي طلعت منها: **الشورت بياخد إعلانين بالكتير**. لو الحلقة فيها تلات إعلانات،
واحدة منهم بتخرج من الحلقة كلها (مش من الشورت بس) — `check_short_cards` بيرفض شورت
مش شايل كل كارت إعلان في الباكدج. الحل بدل ما تكسّر الشكل: قارن اتنين.
