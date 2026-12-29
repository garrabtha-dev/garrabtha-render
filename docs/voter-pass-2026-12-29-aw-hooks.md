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
