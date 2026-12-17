# Reading a price (rules from 2026-12-17, publisher's read of the MC-YL635)

## 1. Every number comes from its own listing page, at the same moment

The search results card and the listing page disagree by a few pounds for the same ad:
the MC-YL635 read **8,899** on the search card and **8,998** on its own page within the same
minute. A card price is a lead, never the number that goes into a video, a description or a
card image. Read each listing's own page, and say when.

## 2. The struck-through price is the least stable thing on the page

The same listing's "was" price moved from **12,000 to 9,999 in two hours** on 2026-12-17.
A video that leans on the discount ages in hours; a video that leans on the selling price
lives as long as the price does. Use the selling price as the fact. When the struck price is
shown at all, it carries the read time to the minute like every other number.

## 3. When a model sits on more than two listings, the video is the range

The strongest shape is not "two ads" but "the same thing is on N listings and the spread is
X". Publisher's read of the MC-YL635 at 21:45 on 2026-12-17:

```
8,899 / 8,999 / 9,059 / 9,199 / 9,330 / 9,399 / 9,699 / 10,575     (eight ads, spread 1,676)
```
plus a ninth at 9,499 whose model is **MC-YL635T747** - a different suffix, so it is a
different model until someone proves otherwise. A suffix is part of the model number.

So the harvest filter is the spread, not the existence of a pair: same model, three or more
listings, and a spread worth a video. Two listings is the floor, not the target.

## 4. What this changed

ez-143 (published 2026-12-17 19:55Z) showed two of those listings, 8,999 against 9,699, read
at 21:30 and re-read unchanged at 21:46. It is accurate and it understates the story; it was
left alone because it was already scheduled, and the next episode on this model - if there is
one - is the range.

## The category map (2026-12-18)

One price channel cannot publish ten a day out of distinct categories: ten a day for a week
is seventy categories, and Jumia does not have seventy categories that carry a real
same-model spread. So the harvest reads a map instead of searching from scratch.

`state/category_map.json`, built by `tools/category_map.py` from probe rows plus the channel's
own last-seven-days history:

- **available** - a model on three or more listings with a spread worth a video, and nothing
  in that category published in the last seven days;
- **used** - published inside the seven-day window, with the date;
- **empty** - no model group with a real spread on the search page;
- **rejected** - a group that looked like a model but is not one.

A group only counts when the listings are actually the same thing: same model code and the
titles share two content words. Spec tokens ("BANK10000MAH", "POTS18", "PRO80") otherwise
group ten different products and report a spread that is not a spread - three of them were
caught this way on the first pass.

The consequence is a publishing rule, not just a tool: **ez publishes fewer than ten when the
map has fewer than ten available categories.** Filling the day with repeats is the thing the
owner ruled out.
