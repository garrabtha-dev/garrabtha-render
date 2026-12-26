# What the package gates actually demand (learned building ez-153, 2026-12-26)

Four things that cost a build round today. They are not style preferences: each one
is a gate, and the build stops until it is satisfied.

## 1. Every number in a narration line is a field reference

`tools/expand_lines.py --check` refuses a line that carries a hand-typed number, and
`tools/check_prices.py` reads the numbers back against the card they came from. So a
line says `{listing.philips.watt}` or `{fact.gap}`, never `2200` and never `300`.

Two traps in that check:

- **Arabic number words count as numbers.** "مية" (water) parses as 100, so
  "يومية" and "مية الحنفية" both fail. Write "مياه".
- **A field reference is converted to words, so it has to be a number.** A text
  field like `warranty: "سنة واحدة"` or a model code like `DST3020` crashes the
  expander (`could not convert string to float`). Model codes and warranty wording
  belong in the card and the description, not in the spoken line.

## 2. A price line must say its card's price

`clip_cards` in listings.json marks which clip is a listing card's line. That clip
has to contain that card's price, not its wattage. Keep `clip_cards` on the price
lines only (05 and 06 in ez-153); a spec line that is mapped to a card will fail
with "the line says 2200, the page price is 3299".

## 3. The Short carries every card, and the payoff lands inside 10 seconds

`check_short_cards.py` refuses a Short that skips a listing card, and
`check_payoff.py` refuses one where the payoff number arrives after 10s. A four-clip
Short that opened with the hook and closed with the gap measured 29s to the payoff.
The shape that passes: open with the gap itself, then the two price clips
(`["00","05","06"]`, payoff at 0.0s, 13.9-17.4s measured).

## 4. Card text must be said in its line

`check_cards.py` reads every digit on a card back against the line it sits on. A
headline "3.3 مش حكم" failed because the line carried no number. Card text is a
quotation of the line, not a second place to make a point.

Also: adjacent numbers merge when the line is parsed back ("{watt} واط و{steam} جرام"
reads as 2645, and the wattage check then sees "600 watts"). Put a word between two
numbers, and avoid the "بـ" prefix before a number.
