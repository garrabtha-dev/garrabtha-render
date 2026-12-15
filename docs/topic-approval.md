---
id: topic-approval
type: procedure
---
# What makes a topic buildable (2026-12-04, restated 2026-12-13)

Marwan's decision on 2026-12-04: «القرار قرارك». The four tools are still asked and
their verdicts are still recorded verbatim and reported, but **they have no veto**. The
unanimity rule (3/3) is retired; the queue files carried the older wording for nine days
and that was a bookkeeping error, not the rule.

## The gate is facts

A topic is buildable when all of these hold:

1. every product page was read live by us, and the page shows the named product;
2. the page is in stock (an Add to cart control, not a sold-out banner);
3. every number in the title and the hook is quoted from that read, not from a harvest
   or a reader's message;
4. the package's fact keys each carry url + read_at + quote in `sources.json`.

`check_prices`, `check_sources`, `expand_lines --check`, `check_facts`, `check_cards`
and `check_religious` (for any package that carries religious.json) are what enforce it,
and all of them now run inside `render.yml`. A gate that only exists in a doc is not a
gate: on 2026-12-13 two checks were documented but never wired in (the affiliate link
check and the religious gate), and sk2 shipped with a missing description link because
of it. The vote is not part of the gate.

## What a "no" still does

- A **no that names a fact** — wrong model, sold-out page, a claim the page does not
  support, two different product classes — stops the build. That is evidence.
- A **no that only says the voter could not open the page** is not a verdict on the
  topic. It is recorded verbatim and it does not block.
- A **no that answers about products not in the batch** is noise. Recorded as noise.

## How the batch is recorded

`vote.chatgpt`, `vote.gemini`, `vote.meta` hold the verdict and its condition word for
word. `grok` stays "missing". `voted_at` is the batch time. The topic note carries what
we read live and when, so the approval can be traced without the vote.

## Repetition

Two topics in one batch never share a product, and never two episodes of the same
product class back to back on one channel. That is Marwan's rule about identical
output, and it outranks a bigger approved count.

## Two pairs killed by their own re-read (2026-12-14, 02:00-03:00 Cairo)

- **gz-035** (Kenwood ZJM01.AOBK, two Jumia listings): written on a 49 جنيه gap, read live at 21:02 as
  **1,689** and **1,695**. Six جنيه apart is not a video. Rejected.
- **A candidate ATA vs Prifix vacuum pair** (both 2200W, 2,850 and 4,100) looked like a clean
  same-wattage comparison until the pages were read: Prifix is a **20 litre dust-tank** canister and the
  ATA page lists **1 kg** item weight with no tank at all. Different machines, so the wattage match was
  a coincidence and the pair never became a topic.
- **gz-159** (BLACK+DECKER hand blender vs GOTECH jug blender): 600W on both, but a hand blender and a
  jug blender are different classes. Rejected for the same reason.

The rule this leaves behind: a matching number is not a matching product. Read the page for what the
thing *is* before writing a topic, not just for its wattage and its price.

## The subject check, and why it is not enough on its own

`tools/check_distinct.py` now compares a candidate against the channel's last 30
published videos, titles and descriptions, not just titles. It fails on strong
evidence only: the titles are mostly the same words, or two distinctive words are
shared and one of them is in both titles. Everything weaker is printed as a
"read these before publishing" list, ranked by how many words are shared, because
"possibly the same subject" is a decision and not a string comparison.

It is a reading aid, not a verdict. On 2026-12-15 two of ten new aw topics were
repeats of published videos under new titles (aw-085, aw-095); the gate passed all
ten before this change, and after it the near-miss list still ranks the wrong video
first when several share a word. What actually caught them was listing the
channel's last 30 published titles and reading them.

So, before approving a batch for any channel: list the last 30 published titles
from the API and read them against the batch by hand. A topic may carry
`subject_waiver` with the reason a person decided the overlap is not the same
subject; the gate prints the waiver and what it found rather than going silent.
