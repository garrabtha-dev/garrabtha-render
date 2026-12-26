# ez from 2026-12-26: a real long, with the Short beside it

Main, 2026-12-25: «من بكرة كل حلقة على ez فيها لونج حقيقي وشورت. الشورت يبقى معاه، مش بدله.»
The drift main measured: ez published 4 longs in the ten days to 25 Dec (19, 20, 21, 21 Dec;
472s, 320s, 319s, 384s) against 32 Shorts, and no long since 21 Dec.
(`state/ez_long_count_2026-12-25.json`)

**Corrected 2026-12-26.** That count was read from the 22 Dec snapshot
(`state/public_videos.json`), not from the channel API, so it missed three real longs:
23 Dec `kp602rcGI5o` (406s) and 24 Dec `5lVfg-rlrKU` (385s) and `fKaOO1GiNnI` (437s),
all `public` when checked with `youtube.yml action=state` on 26 Dec. The window really
held 7 longs. The drift is not "no long since 21 Dec": ez published 8 longs in the ten
days to 26 Dec (`state/ez_long_10d_2026-12-26.json`) against 31 Shorts, and those longs
took 0-5 views each (median 2) while the Shorts' median was 29. A count of published
videos comes from the API, never from a snapshot file.

## What a build has to look like now

1. **The long is the episode.** 600+ words of narration, which measures 300s+ at the 2.08 words
   a second the renders actually produce (aw-068: 803 words → 386s measured). Short packages of
   seven lines are what produced the drift; they are not a build shape any more.
2. **The Short is cut from the long**, not built instead of it: the question, the two prices, the
   gap, inside 20 seconds measured on the audio.
3. **No `short_only` key.** It exists in `check_long_length.py` and `render.yml` only for a package
   that genuinely has no long (ez-152, 25 Dec). A normal ez episode carries a long and is measured.
4. **Prices are read live in the cloud browser minutes before the render**, at build and again
   before the render, and the listing gate wants brand + 50 verified ratings + a stock word per card.

## The long's sections (the shape that clears 300s without padding)

1. **Hook + the two products** (about 6 lines): what the two are, the one number that separates them.
2. **The prices, read live** (4 lines): each price, what it was, the gap as arithmetic I did myself.
3. **What each page actually says** (10-14 lines): wattage, capacity, material, warranty, seller,
   the review base and its average, and anything one page publishes that the other does not.
4. **Where the money goes** (6-8 lines): what the more expensive one gives you, what it does not.
5. **Who should buy which** (6-8 lines): two or three concrete situations, no verdict without a reason.
6. **What we could not check** (2-3 lines): the Amazon offer when it was not readable, a spec the
   page leaves out, a price that moves.
7. **The close** (1-2 lines): the gap again, and the one fact the episode is built on.

## Topic choice for 26 Dec

Pick a class where Jumia has branded listings with real review bases. The PC-speaker class is
dead for this channel (all 40 cards are no-name with 1-7 ratings — `state/ez_slot_2026-12-25.json`).
Kettles work: Hoho 5111 ratings, Fresh 98, both branded, both in stock on 25 Dec.
For 26 Dec pick a different class than kettles so two episodes never share a product class back to
back (docs/topic-approval.md, "Repetition").

Candidates to read live: irons (Philips/Tefal), water dispensers (Arion/Jack), hand blenders
(Braun/Kenwood), fans (Tornado/Fresh), vacuum cleaners (Toshiba/Midea).
