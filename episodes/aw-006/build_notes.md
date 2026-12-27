# aw-006 build state (27 Dec, 06:07 Cairo)

Topic: «كام واحد في المية من مية الأرض صالحة للشرب؟» — aw long + Short (main's
00:36 rule: the one-question test changes the Short, not the day's output).

Done and checked:

- `sources.json` — ten USGS fields, each with url, read date and the exact quote
  (`check_sources` OK, 4 fact keys used).
- `narration.json` — 41 lines, 554 words, no hand-typed number
  (`expand_lines --check` clean). `check_long_length` estimates 367-458s against the
  300s floor and the 360s target.
- `lines_cards.json` + `cards/` — 82 PNGs via `fact_cards.py`; the opening question
  card sits on the Apollo 17 Blue Marble photo (NASA, public domain, credited in
  `cover.json`), so it is not a flat card.
- `content.json` — card_hold slots for the 41 lines.
- `short.json` — clips 00, 04, 05, 09 (the question, then the fresh share, the ice
  share, the surface share); the payoff is the number in clip 04, so it lands early.
- `check_cards`, `check_card_words` (warnings only), `check_card_basis`,
  `check_opening_card`, `check_derived`, `check_facts` all pass.

Running: audio run 52054666918 (41 clips).

Next: when the audio artifact is up, render with
`audio_run=52054666918`, `publish_at=2026-12-27T16:00:00Z`, `privacy=private`,
`upload=true`, then confirm both ids public from the channel API after 16:00Z.
