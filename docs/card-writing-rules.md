# Card writing rules

The cards are what a viewer reads when the sound is off, and they are the part of
an episode that survives being screenshotted. Two rules came out of aw-091
(2026-12-17), where the narration was right and the cards were not.

## 1. A percentage names its base

`من 6 لـ10 في المية` on a card does not say 6-10 percent *of what*, so a viewer
fills in the most alarming reading. aw-091's paper reports thorium at 6-10% **of
the monazite**, not of the sand, and the card dropped the two words that made it
true.

Write `من 6 لـ10 في المية من المونازايت`, or put `من المونازايت` in the card's
second bullet so the card reads as one sentence.

Enforced by `tools/check_card_basis.py`, which fails any card whose "في المية" is
not followed by "من" and its base. Wired into render.yml.

## 2. A chemical is named as the compound the source names

The same paper reports uranium as **uranium oxide (U3O8)** at 0.2-0.4% of the
monazite. A card saying `اليورانيوم` turns an oxide share into elemental uranium,
which is a different and much more alarming claim.

Read the source's own words and carry the compound into the headline: `أكسيد
اليورانيوم`. The same goes for thorium (`أكسيد الثوريوم`, ThO2) when the source
gives the oxide.

This one cannot be checked mechanically - it needs the source - so it is a rule
for whoever writes the cards, and for whoever reviews them against the source
before dispatch.

## 3. A number on a card is a number the line says

Unchanged from `docs/gates-audit.md`: `tools/check_cards.py` compares every number
and model code on a card against the line it belongs to. A card cannot introduce
a figure the narration does not speak.
