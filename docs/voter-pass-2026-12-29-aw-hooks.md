---
id: voter-pass-2026-12-29-aw-hooks
type: procedure
---
# Voter pass, 2026-12-29 — aw hook experiment

Asked through the cloud browser on the saved sessions (ChatGPT, Gemini, Meta). grok is not
available to us and is recorded as missing. The question, verbatim, was the experiment as
main set it on 2026-12-29 02:22: a 7-day change of the opening hook on awelmarra-eg's
Shorts (belief correction instead of a curiosity question), same one Short a day, same
topics, same length band, same publish time, measured as subscribers per 1000 views
against the prior 7 days.

## Verdicts

| tool | verdict | the condition it named |
|---|---|---|
| ChatGPT | **KEEP** | sound directional test, one variable changed; the confound is topic-level appeal across seven different topics — read it as a signal, and give each Short the same time to accumulate views |
| Gemini | **NO** | 1 subscriber in 2,850 views is far too small to separate a lift from noise (needs tens of thousands of views per arm); a sequential week also confounds week-to-week variance and Shorts-feed distribution; interleave the hook styles and run until a real view/subscriber threshold |
| Meta | **NO** | at 2,850 views even hitting 2.76/1,000 predicts ~8 subscribers vs 1 — Poisson noise swamps it; and channel-level totals include older Shorts still circulating, contaminating both numerator and denominator |
| grok | missing | not available to us |

## What settles it

Two NOs, and both name a measurable fact rather than a preference:

1. **Power.** 0.35 → 2.76 per 1000 on ~2,850 views is 1 → 8 subscribers. That is inside
   the noise. TRUE, and arithmetic anyone can check.
2. **Contamination of channel totals.** The 7-day channel figure counts every Short still
   circulating, not the seven test Shorts. TRUE, and it is avoidable: the Analytics API
   gives subscribers and views per video (`tools/subs_by_video.py`).

So the experiment runs as main set it — the hook changes on aw for the week — but it is
measured **per Short**, not as a channel total, and its result is reported as directional
with the power caveat stated. The interleaving Gemini asked for would change the content
plan main gave, so it is main's call, not the gate's.

## Why this is not a vote on the content

The vote here is about whether the test can be read, not whether belief-correction hooks are
better. Nothing in these verdicts says the hook is bad; they say a week of it cannot prove
it. The channel change stands, the claim made from it is capped.

## The design changed after the vote (recorded before any result)

main, 2026-12-29 02:28: «خد التبادل… الخطة مش مقدسة». Gemini and Meta both named the same
defect — a sequential week is confounded by day-to-day variance and by which topics landed
that week — and alternating the two hooks day by day removes it without changing the content
plan's size.

So the test is: one Short a day on awelmarra-eg, hooks alternating by day (A belief
correction, B curiosity question), same topic mix, same length band, same publish time,
nothing else changed on the channel, measured per Short from `tools/subs_by_video.py`.

| day | date | hook | episode |
|---|---|---|---|
| 1 | 2026-12-29 | A | aw-010 |
| 2 | 2026-12-30 | B | aw-011 |
| 3 | 2026-12-31 | A | aw-012 |
| 4 | 2027-01-01 | B | aw-013 |
| 5 | 2027-01-02 | A | aw-014 |
| 6 | 2027-01-03 | B | aw-015 |
| 7 | 2027-01-04 | A | aw-016 |

The schedule lives in `state/aw_hook_test.json` so each morning's build reads the day's hook
instead of remembering it. The run is not stopped early if a direction shows mid-week: a
partial window is not the window the numbers are read on (main, 2026-12-29).
