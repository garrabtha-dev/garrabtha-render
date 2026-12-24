# The horizontal Shorts: what is real, and what can actually be redone (2026-12-24)

Measured, not assumed. `/shorts/<id>` was asked for all 257 public videos in the
30-day window, every id re-asked on any answer that was not 200 or 303: no 429 and
no 5xx, nothing needed a retry. 167 answer 200 (YouTube serves them as Shorts), 90
answer 303 (it does not).

The 90 split in two:

| | count | what it is |
|---|---|---|
| Shorts, 60s or less | 58 | uploaded as Shorts, never served as one |
| Long videos, over 60s | 32 | 16:9 on purpose; not in this plan at all |

Of the 58, 14 have no episode package on disk and cannot be redone at all:
JXCDk845jlE, HF82OkHjfos, a_XljSDfNe0, gzZ8yQijruU, j9tXyG-WTkY, AgPKY4TcpkU,
MZXtR2ro6N0, 62mPABaKtOs, pZgKl9s80XY, FICQ7ecE7uc, KdArimxo8lA, KPP0N4fB4fY,
QyqRNMfQQdE, AaBwZr5moDQ (all published 14 or 19 December). They are recorded, not
guessed at.

The other 44 have a package, but a re-render does not pass today's gates. The dry
run of ez-119 (upload=false, allow_rebuild=true) stopped at:

    FAIL ez-119: the opening card is a topic title, not a hook: 'سعرين تليفزيونين نفس المقاس'

Sweeping the opening-card gate over all 44 packages: 9 pass, 35 fail for that same
reason (ez 17, aw 11, gz 7). The 9 are aw-084, ez-055, ez-121, ez-122, ez-125,
ez-127, ez-130, gz-162, gz-171. No old master is kept anywhere to re-wrap instead
(the release repo holds one test asset), so the only routes are a re-render or
rewriting the opening card of an old video - and rewriting content needs main's word.

Order of work, once it starts (main, 2026-12-24): the highest views first; the new
one is uploaded private, the old one is flipped private and read back, and only then
does the new one go public, so two public copies never exist. Before any batch flip,
the first new id must answer 200 on /shorts/<id>; if it does not, nothing else is
flipped. 2 a day per channel for the first two days, then 3 if no channel hit its
upload cap. The nightly report stays at 22:00; work done after it appears in the next
night's report.

| # | channel | package | video | published | secs | views | title |
|---|---|---|---|---|---|---|---|
| 1 | ezaytekhtar | ez-119 | FR_OqYfs0DE | 2026-12-14 | 40 | 16 | تليفزيون 43 بوصة: 8,899 ولا 10,199؟ الفرق في الضمان |
| 2 | ezaytekhtar | ez-122 | bOFnEhN7320 | 2026-12-15 | 57 | 15 | ساوند بار 120 واط: سوني بـ8,999 ولا أكسيرا بـ15,000؟ |
| 3 | ezaytekhtar | ez-127 | pO7N178ZQNc | 2026-12-16 | 35 | 14 | ماكينة قهوة 900 واط: كينوود 2,389 ولا بلاك أند ديكر  |
| 4 | ezaytekhtar | ez-024 | YLClbCz84R0 | 2026-12-10 | 48 | 13 | مضرّبة كينوود HMP20 ولا مينتا HM13429A: 1,639 ولا 1, |
| 5 | ganyahziyada | gz-171 | l4rVGt7W1TI | 2026-12-17 | 37 | 13 | خلاط: كينوود 1000 واط بـ3,099 ولا بلاك أند ديكر 600  |
| 6 | ganyahziyada | gz-162 | 5qxyqMSWY2Q | 2026-12-17 | 36 | 12 | فرن كهربائي: فريش 36 لتر بـ2,915 ولا أريون 50 لتر بـ |
| 7 | ganyahziyada | gz-024 | vgj-7TF-ftw | 2026-12-10 | 51 | 10 | نفس غلاية فيليبس HD9318/20: 2,459 على جوميا و1,899 ع |
| 8 | ezaytekhtar | ez-102 | BZN9oTtW16s | 2026-12-13 | 56 | 10 | شاشتين 24 بوصة: سامسونج 100 هرتز ولا MSI 144 هرتز؟ |
| 9 | ezaytekhtar | ez-116 | wm_3D03aCvE | 2026-12-13 | 39 | 8 | مكواة بخار بـ999 ولا 1,349: الأرخص واطه أعلى وليه ضم |
| 10 | ezaytekhtar | ez-130 | VrBSpWfR62U | 2026-12-17 | 38 | 7 | عصارة: براون موالح بـ1,999 ولا كينوود فواكه بـ3,999؟ |
| 11 | awelmarra-eg | aw-032 | GvuB7vaK0WI | 2026-12-12 | 20 | 6 | فيه مدن مصرية أسماؤها اتغيرت عبر الزمن |
| 12 | ezaytekhtar | - | AaBwZr5moDQ | 2026-12-14 | 47 | 6 | باور بانك 10,000 مللي أمبير: إيرلدوم بـ588 ولا ستارت |
| 13 | ezaytekhtar | ez-118 | BYvtmaR0s_c | 2026-12-14 | 41 | 6 | ميكروويف 25 لتر: ميكانيكي بـ4,999 ولا ديجيتال بـ6,09 |
| 14 | ezaytekhtar | ez-121 | LC4V36IsyRU | 2026-12-15 | 58 | 6 | باور بانك 20000 مللي أمبير: فيليبس بـ999 ولا أنكر بـ |
| 15 | ganyahziyada | gz-166 | t9g3XKepdO4 | 2026-12-18 | 34 | 6 | سطح طبخ كهربائي: إنفراريد 2,465 ولا إندكشن 2,249؟ |
| 16 | ganyahziyada | gz-009 | 08u-HhdJmHA | 2026-12-12 | 55 | 5 | نفس سماعة أنكر R50i: 1,255 على جوميا و1,124 على نون |
| 17 | ezaytekhtar | - | KdArimxo8lA | 2026-12-14 | 49 | 5 | شاشة 24 بوصة: فيوسونيك بـ4,333 ولا بينكيو بـ4,888؟ |
| 18 | ganyahziyada | - | QyqRNMfQQdE | 2026-12-14 | 39 | 5 | كينوود 2,099 ولا 3,479؟ الفرق مش في الضمان |
| 19 | awelmarra-eg | - | KPP0N4fB4fY | 2026-12-19 | 31 | 5 | ليه سينا فيها جبال عالية والباقي منبسط؟ |
| 20 | ezaytekhtar | ez-026 | HYIhQ6bEL-s | 2026-12-12 | 60 | 4 | أنكر R50i ولا R50i NC: نفس الاسم، موديلين وسعرين |
| 21 | awelmarra-eg | aw-048 | 2a3tQawg5iY | 2026-12-12 | 22 | 4 | فيه جبل في مصر بيغطيه تلج؟ |
| 22 | ezaytekhtar | ez-120 | pD2eNQP25Hg | 2026-12-14 | 40 | 4 | قلاية 6 لتر: جوتك بـ3,888 ولا فيليبس بـ10,000؟ |
| 23 | ganyahziyada | - | FICQ7ecE7uc | 2026-12-14 | 38 | 4 | هاند بلندر: براون 3,799 ولا فيليبس 5,799؟ |
| 24 | ezaytekhtar | ez-145 | N4UNo1hEInw | 2026-12-17 | 32 | 4 | نفس الساندوتش ميكر: 1,979 ولا 2,699؟ |
| 25 | ezaytekhtar | ez-055 | zBxsAH6fZB4 | 2026-12-17 | 38 | 4 | ساعة ذكية: أبل واتش SE بـ15,900 ولا هواوي GT 7 Pro ب |
| 26 | ezaytekhtar | ez-147 | RLsI6ZWH3mw | 2026-12-18 | 34 | 4 | نفس الممسحة: 5,389 ولا 10,999؟ |
| 27 | ezaytekhtar | ez-018 | cisIWIEUfIc | 2026-12-11 | 57 | 3 | ميكروويف 25 لتر: أريون بـ5,499 ولا فريش بـ5,270؟ |
| 28 | ezaytekhtar | ez-114 | 23Q644gRJvg | 2026-12-13 | 42 | 3 | غلاية بـ770 وغلاية بـ1,899: نفس السعة، بتدفع في إيه؟ |
| 29 | ganyahziyada | gz-037 | Ka1i1J1IVEo | 2026-12-13 | 53 | 3 | قلاية 9 لتر بـ5,649 ولا 9.5 لتر بـ13,999؟ |
| 30 | ezaytekhtar | ez-143 | 3TcfiPIqUv0 | 2026-12-17 | 33 | 3 | نفس المكنسة على جوميا: إعلان بـ8,999 وإعلان بـ9,699 |
| 31 | ezaytekhtar | ez-125 | 9SB3DyMuGpk | 2026-12-17 | 38 | 3 | محضرة طعام: أريون 1000 واط بـ1,999 ولا كينوود 650 وا |
| 32 | ganyahziyada | gz-174 | S8pV7iTYG04 | 2026-12-18 | 36 | 3 | نفس محضرة الطعام: أريون بـ1,999 ولا 2,639؟ |
| 33 | ganyahziyada | gz-173 | 5uEhkzjMV5w | 2026-12-18 | 35 | 3 | نفس جهاز البخار: 5,549 ولا 6,999؟ |
| 34 | ganyahziyada | - | 62mPABaKtOs | 2026-12-19 | 32 | 3 | مكوتين باناسونيك: 1,349 ولا 1,499؟ |
| 35 | ganyahziyada | - | pZgKl9s80XY | 2026-12-19 | 32 | 3 | تليفزيون 55 بوصة 4K: ATA بـ15,299 ولا إل جي بـ21,899 |
| 36 | ganyahziyada | gz-020 | y63YOdDxg-w | 2026-12-08 | 49 | 2 | نفس مكواة تيفال FV2831E2: 1,699 في 2B و1,759 على جوم |
| 37 | awelmarra-eg | aw-017 | 0lOF9ewiO3M | 2026-12-11 | 18 | 2 | ليه بيقولوا إن الإسكندرية بتبني على مدينة تانية؟ |
| 38 | awelmarra-eg | aw-054 | PBGY_QVBV0E | 2026-12-12 | 21 | 2 | النيل بيصب في البحر المتوسط من فرعين |
| 39 | ezaytekhtar | ez-115 | kEVJsd4eQ7g | 2026-12-13 | 41 | 2 | مكنسة بخار بـ1,999 ولا 2,899: الأرخص خزانها أكبر |
| 40 | ezaytekhtar | ez-117 | 7RbLUXDpKtA | 2026-12-14 | 41 | 2 | طباختين أرز بنفس السعة: 2,399 ولا 3,869؟ |
| 41 | ganyahziyada | - | MZXtR2ro6N0 | 2026-12-14 | 37 | 2 | مروحة 18 بوصة: 899 ولا 1,069؟ الفرق في الضمان |
| 42 | ezaytekhtar | ez-142 | 1MPU01wFNL0 | 2026-12-17 | 32 | 2 | نفس المروحة على جوميا: إعلان بـ1,450 وإعلان بـ1,399 |
| 43 | awelmarra-eg | aw-091 | 7E-xddodKy0 | 2026-12-17 | 32 | 2 | الرمل الأسود: فيه مونازايت وثوريوم |
| 44 | ezaytekhtar | ez-146 | y90ADukzbvI | 2026-12-18 | 33 | 2 | نفس حلة الضغط: 6,399 ولا 11,999؟ |
| 45 | ezaytekhtar | - | j9tXyG-WTkY | 2026-12-19 | 36 | 2 | أورج 61 مفتاح: YongMei بـ3,699 ولا Angelet بـ4,649؟ |
| 46 | ganyahziyada | - | AgPKY4TcpkU | 2026-12-19 | 35 | 2 | حلتين ضغط 6 لتر: بلاك أند ديكر بـ5,399 ولا كينوود بـ |
| 47 | ezaytekhtar | ez-148 | 2nVElwoIsoQ | 2026-12-18 | 30 | 1 | نفس الغسالة: 29,499 ولا 35,999؟ |
| 48 | awelmarra-eg | - | gzZ8yQijruU | 2026-12-19 | 51 | 1 | شعاب البحر الأحمر مش حاجزية |
| 49 | awelmarra-eg | aw-011 | UWSgc0ncSV0 | 2026-12-10 | 21 | 0 | ليه النيل بيفيض في سبتمبر مش في يوليو؟ |
| 50 | awelmarra-eg | aw-029 | LCoQ6s7cBDU | 2026-12-12 | 21 | 0 | ليه الرمل بيصفر في الصحرا وبيبيض في الشط؟ |
| 51 | awelmarra-eg | aw-076 | qhabSPml5iU | 2026-12-16 | 35 | 0 | المانجروف: الشجر اللي بينمو على السواحل |
| 52 | awelmarra-eg | aw-094 | wUiPLU2mHTY | 2026-12-17 | 29 | 0 | الضباب على الدلتا في الشتا بيحصل ليه؟ |
| 53 | awelmarra-eg | aw-078 | cAJImvjiIvI | 2026-12-17 | 34 | 0 | وادي الحيتان: حيتان في قلب الصحرا |
| 54 | awelmarra-eg | aw-084 | nV9ABm8LI50 | 2026-12-17 | 30 | 0 | فيه زلازل في مصر؟ |
| 55 | awelmarra-eg | aw-093 | MpqaM1P1a2M | 2026-12-18 | 36 | 0 | حوض تحت الأرض |
| 56 | awelmarra-eg | - | JXCDk845jlE | 2026-12-19 | 28 | 0 | المقطم كان قاع بحر |
| 57 | awelmarra-eg | - | HF82OkHjfos | 2026-12-19 | 30 | 0 | فيه براكين في مصر؟ |
| 58 | awelmarra-eg | - | a_XljSDfNe0 | 2026-12-19 | 36 | 0 | تحت مستوى البحر |

Packages on disk: **44** of the 58 videos; every one of them has `content.json` and
`short.json`, so `tools/compile.py` can rebuild `episode.json` and the 9:16 cut can be
rendered again. `tools/check_dimensions.py` must pass before the upload.

## Closed: 2026-12-24, deferred as "needs remaking"

The re-upload plan is closed. A re-cut is not a mechanical operation on an old
episode; each one needs to be made again, and none of them is worth that at 0-16
views. Measured, gate by gate:

- ez-119, after the opening card was rewritten and passed gates 18, 19 and 20,
  stopped at the listing gate: `FAIL ez-119: the prices were read 253.3 hours before
  this point (limit 3)`. Reading today's prices would put today's numbers on cards
  whose narration was recorded on 14 December, so the video would state two different
  prices. The only fix is re-recording, which is a remake.
- The other eight that passed the opening-card gate have the same problem: prices
  read 179-237 hours ago (ez-055 179, ez-121 237, ez-122 237, ez-125 188, ez-127 191,
  ez-130 184, gz-162 185, gz-171 188).
- aw-084 has no listings.json, so the price gate does not apply, but its render stops
  at: `FAIL aw-084: the long runs 30s (measured), under the 300s floor`.
- 14 of the 58 have no package at all.

So all 58 are recorded as needing a remake, deferred. This is not a failure: the gates
stopped work that was not worth doing. What protects against a repeat is the shape
gate (`tools/check_dimensions.py`) on every new render, and that stays.
