# The listing gate: a known brand OR 50 ratings (2026-12-26)

Main, 2026-12-26 07:36 Cairo, after a scan showed almost every Jumia class refused:

> براند معروف أو 50 تقييم — مش الاتنين. السبب مش «البراند حلو»، السبب إن المنتج
> المجهول بيختفي في ساعات. فيليبس بـ6 تقييمات مش هيختفي.

## What the gate does now

- `data/known_brands.json` holds the brands that pass on their name. It is a data file,
  edited by hand, not a list buried in the code: add a brand when it is one people in
  Egypt actually know.
- A card whose brand is on that list needs **real ratings on its own product page** (any
  number above zero) and no 50.
- A card whose brand is not on the list needs **50 verified ratings**, as before.
- Either way: a stock word from the page, a price read from the product page, a URL, and
  a read inside the freshness window (3 hours at build and at the render).
- A seller rated under 75% prints a warning: swap the card if the same product has a
  better seller. It does not refuse the build on its own, because the gate cannot know
  whether an alternative exists.

## The second fix, in the same commit

Jumia's stock wording on 2026-12-26 was "3 units left", "2 units left", "Few units left",
and "كمية محدودة" on the Arabic pages. `OK_STOCK` only knew "few units left", so a card
whose page counted its units was refused for a stock word the page had printed. That is a
gate refusing real work (main, 2026-12-22), so the recognised words now include the ones
the pages actually use. The card still carries the page's exact words as evidence.

## Why it mattered

The scan in `state/class_scan_2026-12-26.json` found review bases of 21 (irons), 24 (water
dispensers), and none above 50 in blenders or canister vacuums. Under the old code only
kettles and earbuds could clear, and kettles were used the day before, which the
back-to-back rule forbids. The gate was one bad class choice away from stopping a channel.
