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

## `check_distinct` compares the last 30 videos, not the last 24 hours (2026-12-17)

The queue note on ez-069 said "retry when the 24h window clears". That was wrong, and it
sent the pipeline waiting for a window that does not exist.

`tools/check_distinct.py` has two halves:

- the **overlap** half (`--hours 24`, default 24) compares this episode's script against the
  channel's recent uploads for near-identical wording;
- the **subject** half (`SUBJECT_COUNT = 30`) compares this episode's titles, descriptions and
  lines against the channel's **newest 30 published videos**, with no time bound at all. It
  fails when two distinctive words are shared and both sit in the titles, or when the titles
  are mostly the same words.

So a subject refusal is not a timer. Nothing opens it except a person deciding, through the
`subject_waiver` field on the queue topic, or a different topic.

Evidence: on 2026-12-17 at 18:30 the gate still refused ez-069 against `JtXtXC2EDPY` and
`KdArimxo8lA`, two 24-inch monitor comparisons **published 2026-12-14T13:11Z** - three days
old and still inside the 30-video history.

The owner's ruling the same evening: ez-069 stays unbuilt. Not because of the gate, but
because a second two-different-models-at-two-prices monitor comparison three days after the
first is the same thing to a viewer whatever the size and the price, and the shape that works
on this channel is one item on two listings. A waiver is for a genuinely different subject,
not for getting past a topic nobody wants.

Rule from here: when `check_distinct` refuses a subject, either write the reason it is a
different subject on the topic as `subject_waiver` and say so in the report, or drop the
topic. Never queue it "until the window clears".

## The subject check stopped reading boilerplate (2026-12-17, owner ruling)

`check_distinct` refused ez-143 (a Panasonic vacuum on two listings) as "not a new
subject" against ez-142 (the Arion fan on two listings, published four hours earlier).
The products shared nothing. What the gate matched was the shape and the boilerplate:

```
1MPU01wFNL0 shares اسعار، / اعلان / اعلانين / بالحرف / حاجه، / ساعه / فاضل / قاهره / متجر / منتج
```

Every price episode carries the same opener ("مراجعة أسعار، مش تجربة عملية"), the same
read-time line (الساعة … القاهرة), the same stock phrasing (فاضل منها …), the same Amazon
block, and the same shape vocabulary (إعلانين / نفس / بالحرف). So the channel's own
winning format refused itself the second time it was used. A format that cannot pass its
own gate is a tool fault, not a content fault.

What changed:

- **Arabic punctuation is stripped from tokens.** `،` sits inside the \u0600-\u06FF block,
  so "اسعار،" and "اسعار" were two different words and the stoplist never matched the
  punctuated one.
- **The description is no longer compared verbatim.** This episode's side is its titles
  and its narration lines; the history's side is its titles plus its description with the
  boilerplate lines cut (`strip_boiler`).
- **Shape and qualifier vocabulary is stoplisted**: اعلان/اعلانين/بالحرف/متجر/فاضل/منتج/
  ارقام/قاهره, and the units بوصه/واط/لتر/كيلو/امبير/كهربايي.
- **A brand no longer counts toward the title-overlap ratio** (gz-163, a pressure cooker,
  read as "titles 75% the same" as a Kenwood blender because both titles carry two brands).
- **A word in both titles counts twice** toward the fail threshold, so one product noun is
  enough. Two kettle comparisons share only "غلايه" once the brands are set aside, and the
  owner's ruling is that a gate which passes everything is worse than one that refuses too
  much.

Evidence it still refuses what it is for (`tools/test_distinct_subject.py`):

```
ok   ez-143 count=30  got PASS   (vacuum pair, different product in the same format)
ok   ez-069 count=30  got FAIL   (27-inch monitors; monitors published 3 days before)
ok   ez-137 count=200 got FAIL   (microwave; the channel published microwaves)
ok   ez-141 count=200 got FAIL   (kettle)
ok   ez-132 count=200 got FAIL   (kettle)
```

The three queue topics run with `--subject-count 200` because their repeat has scrolled out
of the 30-video window; that is the proof the rule still fires. `--subject-count` is a test
knob only: the gate itself still reads the newest 30.

Second finding the same evening: the subject half has no time bound at all, so "wait for
the 24h window" is never the answer to a subject refusal (see the section above).

## The subject window is seven days, not the newest 30 videos (2026-12-18, owner ruling)

The subject half compared against the channel's newest 30 uploads. On a channel that
publishes ten a day that is a **three-day** window, so a category was locked for three days
every time it was used - and with a handful of categories the channel runs out of subjects.

The window is time now: **the same subject is refused for the last seven days**
(`SUBJECT_DAYS = 7`). Same comparison, same stoplists, same "a word in both titles counts
twice" rule; only the window changed. The history fetch pages through the playlist and
stops when the uploads run past the window, because seven days at ten a day is about seventy
videos and one page of fifty would silently miss the oldest.

`--subject-days` replaces `--subject-count` for testing; the gate always uses seven.

Evidence it still refuses what it is for, and still lets new subjects through
(`tools/test_distinct_subject.py`, run 2026-12-18 00:35):

```
ok   ganyahziyada gz-173   got PASS   (a garment steamer - not done recently)
ok   awelmarra-eg aw-093   got PASS   (Helwan springs - not done recently)
ok   ezaytekhtar  ez-069   got FAIL   (monitors published 4 days before)
ok   ezaytekhtar  ez-144   got FAIL   (air fryers published 4 days before)
ok   ezaytekhtar  ez-137   got FAIL   (microwave)
ok   ezaytekhtar  ez-141   got FAIL   (kettle)
distinct subject self-test: 0 case(s) wrong
```

The wider window catches more, not less: ez-137 now fails against three published microwave
episodes where the 30-video window only found one.

Consequence for the harvest: a candidate category is only usable if nothing in that category
was published in the last seven days. Run `check_distinct` on the topic before writing it,
not after building it.
