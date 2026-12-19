# ez subject scan, 2026-12-19 12:44 Cairo

Why: two topics died on the subject gate in one day (ez-062 monitors, ez-047 Oraimo watch), and ez
went to zero approved topics. This is what the channel has actually published, so the next topic is
picked against it instead of against a hunch.

Method: the 121 public titles from `tools/channel_stats.py --account ezaytekhtar=...`, counted by
keyword. This is the channel's own list, not a guess.

| subject keyword | public videos on ez |
| --- | --- |
| مكنسة (vacuum) | 3 |
| غسالة (washing machine) | 2 |
| مكواة بخار (steam iron) | 1 |
| توستر (toaster) | 3 |
| ميكروويف (microwave) | 3 |
| قلاية (air fryer) | 2 |
| مروحة (fan) | 2 |
| شاشة / monitor | 4 (two of them 24in, ez-102 and neighbours) |
| أورايمو (Oraimo brand) | 2 (ez-106 watch generations, earbuds) |
| ساوند بار / soundbar | 2 |
| كاتل (kettle) | **0** |
| مفرمة (mincer) | **0** |
| محضر طعام (food processor) | **0** |
| شفاط (hood) | **0** |
| تكييف (aircon) | **0** |
| حلة ضغط (pressure cooker) | 0 on ez (gz-163 used it) |

So the fresh subjects for ez are: kettle, mincer, food processor, hood, aircon. Everything else in the
pending pool is either used or inside the 7-day category window.

Two rules this scan exists to enforce, both learned the hard way today:
- a brand already used twice (Oraimo) is used up, even for a different product;
- a listing page already used in a published episode (the Oraimo Watch 5 Lite OSW-804 URL in ez-106)
  cannot come back as half of a new pair.

The subject gate in `render.yml` is the only one that can check this (it needs the channel credential);
the local run skips it and prints "subject comparison SKIPPED". So a topic is not clear until CI says so.
