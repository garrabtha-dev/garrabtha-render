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

## Still not automated

- `audit_public.py` (the public-leak audit) runs only when called by hand. Its job is to
  catch a video that is public before its slot, which is exactly the failure nobody
  notices, so it belongs on a schedule rather than on the render path.
- `description_stamp.py` is a repair tool, not a gate; it stays manual.
- `check_distinct.py` reads queue rows, and every row's `day` is null, so it passes on
  every channel today. It becomes real protection the day the queue sets days again.

## The rule this leaves behind

A gate that only exists in a doc is not a gate. When one is added, the commit that adds
the tool also adds the line to `render.yml`, and the run log is the evidence it ran.
