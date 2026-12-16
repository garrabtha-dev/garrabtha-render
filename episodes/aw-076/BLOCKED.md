# Built but not dispatched: two gates still red (2026-12-16 23:20 Cairo)

Built as aw's long for the evening of 2026-12-16 under the long-first rule. It did not go out
because the day ran out with two gates still failing, and dispatching a package whose gates are
red is exactly what the gates exist to prevent.

State of the gates:
- `expand_lines --check`: one line still carries a hand-typed number.
- `check_cards`: one card string does not match its spoken line (a card still says 2010 after the
  line was reworded to drop the year).
- `check_sources --fetch`: the "loss" quote is not found verbatim on the Wikipedia page; the page
  reads "a 3,700 km2 (1,400 sq mi) net decrease in global mangrove extent from 1999 to 2019" and
  the checker wants an exact substring.
- Everything else passes: payoff ({fact.area}) at 0.00s, the Short's own title, the affiliate link,
  check_released, distinctness (4 near-misses, no fail).

Next step is mechanical: fix the card bullet, re-read the source quote from the page, re-run the
gates, then dispatch as a LONG with no upload_only. The topic aw-076 carries the same script.
