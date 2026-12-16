---
id: gates-audit
type: procedure
---
# Which gates actually run, audited 2026-12-13

Two gates were found tonight that existed as documentation and not in the path that
ships videos: the affiliate description check and the religious gate. sk2 went public
on 2026-12-13 with no tagged link in its description because of the first. This page is
the audit the owner asked for: every `tools/check_*.py`, and where it runs.

| tool | runs in | on the render path? |
| --- | --- | --- |
| `check_audio.py` | `render.yml` "Verify audio" | yes |
| `check_cards.py` | `render.yml` "Check cards against the narration" | yes |
| `check_facts.py` | `render.yml` "Fact-check gate" | yes |
| `check_prices.py` | `render.yml` "Every spoken price must be the price it came from" | yes |
| `check_released.py` | `render.yml` "Refuse an episode that is already out" | yes |
| `check_sources.py` | `render.yml` fact-check step, `publish-topic.yml` "Gates" | yes |
| `check_religious.py` | **wired in tonight**: `render.yml` fact-check step | yes, from 2026-12-13 |
| `check_distinct.py` | **wired in tonight**: `render.yml` fact-check step | yes, from 2026-12-13 |

Other gate tools on the render path: `validate_repo.py`, `expand_lines.py --check`,
`gen_script.py --check`, and `affiliate_link.py --check` (wired in tonight).

## Scheduled from tonight

- `audit_public.py` now runs in `.github/workflows/audit-public.yml`, nightly at 01:30 UTC
  (03:30 Cairo), one matrix job per channel with that channel's own credential. It is
  silent when clean and red when an id contradicts `state/visibility.json` or reads
  public without being declared, which is the only failure here that cannot be undone.
- `description_stamp.py` is a repair tool, not a gate; it stays manual.
- `check_distinct.py` no longer reads the queue's `day` field (every row's is null, which
  made it pass without looking at anything). It compares the episode against what the
  channel actually put public in the last 24 hours, read from the API with that channel's
  credential, and falls back to `state/public_titles.json` only when no credential is
  present.

## The rule this leaves behind

A gate that only exists in a doc is not a gate. When one is added, the commit that adds
the tool also adds the line to `render.yml`, and the run log is the evidence it ran.

## A Short must carry every listing card the package carries (2026-12-16)

gz-167 went public on 2026-12-16 claiming a 1,200 gap while its Short showed only the
first price. Its `short.json` clips were `00,01,03`; `listings.json` `clip_cards` maps
`01 -> cheap` and `02 -> dear`, so the only clip carrying the second listing's card was
the one clip the Short skipped. The template was right, the package was right, and no
gate looked at the relationship between the two.

`tools/check_short_cards.py` closes it: for a package with two or more listings, every
clip that carries a listing card must be in the Short's clip list. One listing is a
warning (no comparison, nothing false). Wired into the fact-check step of `render.yml`
next to `check_second_beat.py`.

Scope when it was added: 51 two-listing packages in the repo skip a card clip, and 48 of
them are published. The pattern is not random - the hand-picked Short list kept
`00,02,04` (hook, first price, the gap line) and dropped `03`, the second price, in every
one of them. The long videos are unaffected: they render every clip. gz-167 was the first
re-cut; the rest are queued for a decision, since each re-cut costs one upload and
retires one public Short.
