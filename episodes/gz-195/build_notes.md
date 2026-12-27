# gz-195 build state (27 Dec, 11:00 Cairo)

Topic: unit price inside one store, per main's 10:38 rule — «العبوة الكبيرة أوفر؟ الحساب بيقول
حاجة تانية». The two-store power-bank pair was dropped: the second store's page carried no
reviews (`docs/gz-unit-price-default-2026-12-27.md`).

Pair, both read on their own Jumia pages at 10:40 Cairo:

| | Persil 3.9L | Persil 3L |
|---|---|---|
| price | 393 (was 448) | 273 (was 328) |
| per litre | 100.8 | 91.0 |
| rating | 4.7 of 5, 20 verified | 4.9 of 5, 7 verified |
| stock | Few units left | Few units left |
| seller rating | 100% | 100% |

The finding: the bigger pack is dearer per litre by 9.8 EGP, so the pack that looks like the
saving is not the cheaper one per litre.

Done: narration (49 lines, 561 words, no hand-typed number), lines_cards (49 cards),
listings.json with the two cards, youtube.json with the affiliate block and the Amazon
sentence, cover.json on the 3.9L product photo, short.json (00, 02, 07), script_draft.md.
Gates passing: expand_lines, check_prices, check_cards, check_facts, check_card_basis,
check_opening_card, check_short_cards, check_payoff, check_derived, check_long_length.

Running: audio run 52083931035 (the second one — the first cut's price lines made the Short
29.93s, so 02 and 07 were shortened and re-recorded).

Next: when the audio lands, measure the long (needs 300s+) and the Short (00+02+07, needs
20s or less), then render with `audio_run=52083931035`, `publish_at=2026-12-27T18:00:00Z`,
`privacy=private`, `upload=true`, and confirm both ids public from the channel API after 18:00Z.
