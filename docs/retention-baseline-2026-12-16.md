---
id: retention-baseline-2026-12-16
type: procedure
---
# Retention baseline, measured 2026-12-16

Read from the YouTube Analytics API at 2026-12-16T01:48Z. Per video, window 2026-11-15 to 2026-12-15, videos with at least 10 views. This is the "before" curve for the second-beat test; the comparison after twenty new videos must be measured the same way, or it is not a comparison.

## Where the audience leaves

Median share of the starting audience still watching, across 23 videos (7 ezaytekhtar, 8 awelmarra, 8 ganyahziyada):

| position in the video | still watching |
| --- | --- |
| 1% | 1.05 |
| 2% | 1.05 |
| 5% | 1.04 |
| 10% | 1.00 |
| 20% | 0.58 |
| 30% | 0.31 |
| 50% | 0.21 |
| 75% | 0.12 |
| 90% | 0.10 |

Above 1 early on is Shorts looping. The opening holds. The audience collapses between 10% and 30%: half gone by 20%, two thirds by 30%. On a twenty-second Short that is between about two and six seconds.

## Channel medians

| channel | averageViewPercentage | averageViewDuration | views | videos with 10+ views |
| --- | --- | --- | --- | --- |
| ezaytekhtar | 28.0% | 13.0s | 30 | 34 |
| awelmarra | 46.5% | 9.0s | 237 | 21 |
| ganyahziyada | 27.1% | 9.5s | 222 | 14 |
| سكينة | 37.8% | 11.0s | 920 | 2 |

gz wins on reach, aw wins on retention. Two jobs, not a contradiction. Do not copy gz's pacing onto aw.

## The shape that works

The top of the list is same product, two listings, one price difference:

- 188.1% — فرق 1,469 جنيه على نفس الغلاية، في نفس اليوم (ez, 11 views)
- 165.7% — نفس المكواة: 1,371 ولا 1,499؟ (gz, 273 views)
- 87.1% — غسالتين 7 كيلو: الفرق 5,745 جنيه في السعر (gz, 181 views)
- 87.0% — R50i ولا R50i NC: تدفع 444 زيادة ليه؟ (ez, 68 views)

The bottom is dominated by same-product-different-brand comparisons and by episodes whose opening claim is a category rather than a number:

- 19.3% — Soundcore R50i NC ضد Soundcore R60i NC (ez, 877 views, the most-watched video in the set and one of the worst held)
- 15.7% — خلاطين بنفس القدرة: الفرق في السعر مش في الواط (ez)
- 13.9% — توستر 900 واط: براون ولا RAF؟ (ez)

## The test this baseline exists for

Change one thing on new builds: the first concrete number lands at about 1.5 to 2 seconds instead of 3 to 4. In practice the opening line carries the number (the gap or the price difference) and nothing sits between it and the first price.

A package opts in with `"second_beat": "number_first"` in its narration.json. `tools/check_second_beat.py` refuses an opted-in package whose opening line carries no field reference or whose opening audio clip runs longer than two seconds. Packages that do not opt in are untouched, so the comparison stays honest.

After twenty new videos across the channels, re-measure the same curve with the same method. If the 20% mark moves, keep it. If not, the leak is somewhere else and this page is how we will know.
