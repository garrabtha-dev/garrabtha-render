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
