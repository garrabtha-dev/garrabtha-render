# ez-154 build state (27 Dec, 08:12 Cairo)

Topic: heaters — «دفاية 2200 واط أرخص من 1600: بتدفع في إيه؟»
The 8L air-fryer topic (ez-004) is closed by the listing gate: no 8L model on Jumia
carries a review base (see `episodes/ez-004/research_2026-12-27.md`).

Pair, both read on their own product pages at 08:09 Cairo:

| | Grouhy GFT2160PBX | Arion Max Pro AR-301Q |
|---|---|---|
| price | 749 (was 1,050, -29%) | 849 (was 975, -13%) |
| watts | 2200 | 1600 |
| candles | 4 quartz | 4 quartz |
| rating | 4 of 5, 60 verified | 4.5 of 5, 2 verified |
| seller | ElectronicHouse, 94% | Abou Seif Group Marketplace, 92% |
| warranty | 1 year (+ "2 years life span" in the specs) | 1 year |
| stock | 2 units left | Few units left |

Gate status: Grouhy is an unknown brand with 60 ratings (needs 50) ✓; Arion is a known
brand with 2 ratings (needs 1) ✓. Both sellers are above the 75% warning line.

Done: `narration.json` (53 lines, 723 words, no hand-typed number), `lines_cards.json`
(53 cards), `listings.json`, `youtube.json` with the affiliate block and the Amazon
sentence, `cover.json` on the Grouhy product photo, `short.json` (clips 00, 04, 05),
`script_draft.md`. Gates passing: check_prices, check_cards, check_facts,
check_card_basis, check_opening_card, check_derived, check_distinct, check_short_cards,
check_payoff, expand_lines, check_long_length (476-594s estimated).

Running: audio run 52067275696.

Next, before the render: re-read both prices on the pages (the price gate wants a read
inside three hours of the render), confirm they still match `listings.json`, then render
with `audio_run=52067275696`, `publish_at=2026-12-27T14:00:00Z`, `privacy=private`,
`upload=true`, and confirm both ids public from the channel API after 14:00Z.
