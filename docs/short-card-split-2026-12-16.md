---
id: short-card-split-2026-12-16
type: analysis
---
# Does the missing second-price card explain the retention drop?

Read 2026-12-16T09:41Z. Every public Short whose package carries two listings, split by
whether the Short put both price cards on screen (`tools/check_short_cards.py`) or only
one. Metrics are the YouTube Analytics per-video values, all time.

Only 42 of the 63 two-listing packages could be matched to a video with analytics rows
(33 defective, 9 with both cards). Small numbers; read the caveats before the table.

| group | n | mean avgViewPercentage | median | view-weighted | avgViewDuration (s) | est. length (s) | views |
| --- | --- | --- | --- | --- | --- | --- | --- |
| both cards | 9 | 23.74 | 18.21 | 32.22 | 9.44 | 40.5 | 1170 |
| one card | 33 | 43.82 | 32.89 | 49.98 | 9.67 | 24.2 | 2108 |
| both cards, 30-50s | 7 | 30.52 | 22.18 | 32.69 | 12.14 | 40.5 | 1153 |
| one card, 30-50s | 3 | 18.77 | 19.72 | 23.76 | 9.00 | 47.9 | 1134 |

## What this says

The crude split puts the both-cards group lower, not higher: 23.74 against 43.82. That is
not the missing card. The two groups are almost disjoint in length - the both-cards
Shorts run about 40s, the one-card Shorts about 24s - and a percentage of a longer video
is mechanically smaller. Seconds watched, which does not care about length, are the same
in both groups: 9.44s against 9.67s.

At equal length the order flips: in the 30-50s band the both-cards group holds 30.52
against 18.77 for the one-card group, on n=7 against n=3. A three-video cell cannot
carry a verdict, and neither can a nine-video one.

So this data neither supports nor refutes "the missing card costs retention". It is too
small, and length has to be controlled before the question can be answered. What it does
say plainly is that the missing card is not visible in seconds watched, so re-cutting the
defective Shorts is about the claim being true, not about watch time.

## The defective Shorts worth re-cutting, by views

| episode | channel | views | avgViewPercentage | seconds watched |
| --- | --- | --- | --- | --- |
| ep12 | ezaytekhtar | 700 | 26.38 | 13.0 |
| ep13 | ezaytekhtar | 426 | 19.72 | 9.0 |
| gz-038 | ganyahziyada | 273 | 165.73 | 39.0 |
| gz-039 | ganyahziyada | 223 | 46.19 | 10.0 |
| ez-026 | ezaytekhtar | 68 | 87.00 | 24.0 |
| ez-106 | ezaytekhtar | 68 | 48.85 | 9.0 |
| ez-103 | ezaytekhtar | 62 | 27.78 | 7.0 |
| ez-107 | ezaytekhtar | 45 | 48.28 | 11.0 |
| ez-105 | ezaytekhtar | 38 | 40.95 | 8.0 |
| ez-109 | ezaytekhtar | 38 | 57.19 | 13.0 |
| ez-104 | ezaytekhtar | 30 | 67.50 | 13.0 |
| ez-110 | ezaytekhtar | 30 | 32.88 | 6.0 |
| ez-102 | ezaytekhtar | 29 | 28.50 | 7.0 |
| ez-108 | ezaytekhtar | 28 | 24.74 | 4.0 |
