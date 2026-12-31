"""Fail the build when a card says something its spoken line does not say.

The rule is a string comparison, not a judgement call: every number and every
model code printed on a card has to be one the voice actually says in that
line. The narration writes numbers and codes in Arabic words, so the line is
parsed back into numbers and codes before the comparison.

Scope, stated plainly so nothing passes by accident:
  * model codes - a Latin letter followed by at least three digits, the shape
    a model number has (A1383, A1383H11, A1689) - are checked strictly;
  * numbers, including decimals, are checked strictly;
  * wattages are checked separately and against the card, because a line can
    say a number the card prints and still be about the wrong product: a line
    saying eighty watts for a card that prints eighty-seven fails here even
    though the digits themselves are not the same fault;
  * brand and shop names written in Latin (2B, USB-C, PD) and page hosts are
    printed in the report as not machine-checkable and never fail the build,
    because the voice says them as words ("تو بي", "يو إس بي سي").

Usage: python3 tools/check_cards.py --episode ep11
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

UNITS = {
    "صفر": 0, "واحد": 1, "اتنين": 2, "اثنين": 2, "تلاتة": 3, "تلات": 3, "ثلاثة": 3,
    "أربعة": 4, "اربعة": 4, "أربع": 4, "خمسة": 5, "خمس": 5, "ستة": 6, "ست": 6, "سبعة": 7,
    "سبع": 7, "تمانية": 8, "تمانينة": 8, "تمن": 8, "تسعة": 9, "تسع": 9,
}
TEENS = {
    "عشرة": 10, "حداشر": 11, "اتناشر": 12, "تلاتاشر": 13, "أربعتاشر": 14,
    "خمستاشر": 15, "ستاشر": 16, "سبعتاشر": 17, "تمنتاشر": 18, "تسعتاشر": 19,
}
TENS = {
    "عشرين": 20, "تلاتين": 30, "أربعين": 40, "خمسين": 50, "ستين": 60,
    "سبعين": 70, "تمانين": 80, "تسعين": 90,
}
HUNDREDS = {
    "مية": 100, "ميتين": 200, "تلاتمية": 300, "أربعمية": 400, "خمسمية": 500,
    "خمسماية": 500, "ستمية": 600, "ستماية": 600, "سبعمية": 700, "تمنمية": 800,
    "تسعمية": 900,
}
THOUSAND = {"ألف": 1000, "الف": 1000, "ألفين": 2000, "الفين": 2000}
THOUSAND_MULT = {"آلاف": 1000, "الاف": 1000}

LETTERS = {
    "إيه": "A", "ايه": "A", "بي": "B", "سي": "C", "دي": "D", "إتش": "H", "اتش": "H",
    "جي": "G", "كيه": "K", "إل": "L", "ام": "M", "إم": "M", "إن": "N", "ان": "N",
    "أو": "O", "او": "O", "كيو": "Q", "آر": "R", "ار": "R", "إس": "S", "اس": "S",
    "تي": "T", "يو": "U", "في": "V", "دبليو": "W", "إكس": "X", "اكس": "X",
    "إف": "F", "اف": "F",
    "واي": "Y", "زد": "Z",
}
DIGIT_WORD = {
    "صفر": "0", "واحد": "1", "اتنين": "2", "تلاتة": "3", "أربعة": "4", "خمسة": "5",
    "ستة": "6", "سبعة": "7", "تمانية": "8", "تسعة": "9",
}

NUMBER_WORDS = (set(UNITS) | set(TEENS) | set(TENS) | set(HUNDREDS) | set(THOUSAND)
                | set(THOUSAND_MULT) | {"عشر"})
VOCAB = NUMBER_WORDS | set(LETTERS) | set(DIGIT_WORD) | {"نص", "فاصلة"}

CODE_RE = re.compile(r"^[A-Za-z]\d{3,}[A-Za-z0-9]*$")

# "وفيها واحد تلاتين وات" is "there is a thirty-watt one": the واحد is the
# indefinite article, not a one. It only counts as an article when it is glued
# straight onto a tens or hundreds word with no conjunction, which is exactly
# how it is written; "واحد وتلاتين" keeps its thirty-one.
ARTICLE_ONE = re.compile(
    r"واحد\s+(?=(?:تلاتين|عشرين|أربعين|خمسين|ستين|سبعين|تمانين|تسعين|مية|ميتين|ألف|ألفين)\b)")

WATT_UNITS = ("وات", "واط")
WATT_RE = re.compile(r"(\d+)\s*(?:وات|واط)")
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.,:%\-]*")


def strip_prefix(w):
    """The article and the preposition are glued on: التلاتين, بتمانينة, وبألفين."""
    for pre in ("وبال", "بال", "وال", "لل", "ال", "و", "ب"):
        if w.startswith(pre) and len(w) > len(pre) + 1 and w[len(pre):] in VOCAB:
            return w[len(pre):]
    return w


def words(text):
    """Split into words, keeping a break marker where the writer put punctuation.

    The comma is what separates one price from the next in a spoken line, so it
    has to survive as a boundary: without it "سبعين، والتمانين" reads as one
    number.
    """
    out = []
    for raw in str(text).split():
        w = raw.strip("،.؟!:؛\"'()[]«»")
        out.append(strip_prefix(w))
        if w != raw:
            out.append("|")
    return out


def parse_int(ws):
    total = 0.0
    cur = 0.0
    started = False
    for w in ws:
        if w in THOUSAND:
            if not started:
                cur = 1.0
            if THOUSAND[w] == 2000:
                total += 2000
            else:
                total += cur * 1000
            cur = 0.0
            started = True
            continue
        if w in THOUSAND_MULT:
            total += (cur or 1.0) * 1000
            cur = 0.0
            started = True
            continue
        if w in HUNDREDS:
            # "تمانية مية" is eight hundred, not eight plus a hundred
            if w == "مية" and 0 < cur <= 9:
                cur = cur * 100
            else:
                cur += HUNDREDS[w]
            started = True
            continue
        if w in TENS:
            cur += TENS[w]
            started = True
            continue
        if w in TEENS:
            cur += TEENS[w]
            started = True
            continue
        if w == "عشر":
            cur = (cur + 10) if cur else 10
            started = True
            continue
        if w in UNITS:
            cur += UNITS[w]
            started = True
            continue
    return (total + cur) if started else None


# "الاتنين" is usually the pronoun both, not the number two: "سعة الاتنين عشر آلاف"
# read as twelve thousand, because strip_prefix turned the pronoun into a two that
# then multiplied the thousands. Dropped before the article strip, so the number
# the line actually says is the one that survives.
# "الاتنين" is "both", not the number two, and it is said with a و in front of it
# as often as not: "والاتنين 750 واط" was read as 752 (gz-165, 2026-12-16).
PRONOUN_BOTH = re.compile(r"(?<![^\s،.؟!:؛])و?ال(?:اتنين|اثنين)(?![^\s،.؟!:؛])")


def parse_numbers(text):
    """Every number the line says, as a set of floats."""
    text = PRONOUN_BOTH.sub(" ", str(text))
    text = ARTICLE_ONE.sub("", str(text))
    # "سبعمية وخمسين واط" parsed as 752: the watt unit's leading و was being read
    # as part of the number (gz-165, 2026-12-16). The unit is never a number.
    # The unit is never a number, but a blanket replace ate the "وات" inside
    # "واتنين" and turned 1992 into 1900 + 90 (aw-084, 2026-12-17). Only a
    # standalone unit token, or one glued to digits, is removed now.
    # "في المية" is the word percent, not the number 100: "من 0.2 لـ0.4 في المية"
    # was read as 0.2, 0.4 and 100 (aw-091, 2026-12-17).
    text = re.sub(r"(?:في\s+المية|بالمية|في\s+مية)", " ", text)
    text = re.sub(r"(\d)\s*(?:واط|وات)", r"\1 ", text)
    text = re.sub(r"(?<![^\s،.؟!:؛])(?:واط|وات)(?![^\s،.؟!:؛])", " ", text)
    found = set()
    run = []
    last = [None]

    def flush():
        if not run:
            return
        val = None
        if "." in run:
            i = run.index(".")
            whole = parse_int(run[:i])
            tail = run[i + 1:]
            # a decimal said digit by digit ("أربعة تمانية" for .48) is one
            # fraction, not two numbers: 504.48 was read as 504 and 40 before
            # (ez-149, 2026-12-20).
            if tail and all(w in DIGIT_WORD for w in tail):
                frac = int("".join(DIGIT_WORD[w] for w in tail))
            else:
                frac = parse_int(tail)
            if whole is not None or frac is not None:
                val = round(float("%d.%d" % (int(whole or 0), int(frac or 0))), 4)
        else:
            v = parse_int(run)
            if v is not None:
                val = round(float(v), 4)
        if val is not None:
            found.add(val)
            last[0] = val
        del run[:]

    for w in words(text):
        # Arabic glues a preposition or the article onto the number it governs:
        # «لـ6», «الـ207», «بالـ1.15». The spoken number is the same number, so
        # strip the prefix instead of dropping the number (ez-149, 2026-12-20).
        if w not in NUMBER_WORDS and not re.fullmatch(r"\d+", w):
            for pref in ("بال", "كال", "فال", "ال", "ل", "ب", "و"):
                rest = w[len(pref):]
                if rest and (rest in NUMBER_WORDS or re.fullmatch(r"\d+", rest)):
                    w = rest
                    break
        if w == "فاصلة":
            # A second decimal separator means a second number: "بين صفر فاصلة
            # اتنين وصفر فاصلة أربعة" was read as 0.6 (aw-091, 2026-12-17).
            if "." in run:
                flush()
            run.append(".")
            continue
        if w == "نص":
            # "اتنين وعشرين ونص": the half belongs to the number just said
            flush()
            if last[0] is not None:
                found.discard(last[0])
                last[0] = round(last[0] + 0.5, 4)
                found.add(last[0])
            continue
        if re.fullmatch(r"\d+", w):
            flush()
            found.add(round(float(w), 4))
            last[0] = round(float(w), 4)
            continue
        if w in NUMBER_WORDS:
            run.append(w)
            continue
        flush()
    flush()
    return found


def raw_words(text):
    """Words with their glued prefix still on, so "و" can be seen (2026-12-31).

    strip_prefix is right for reading a number, and wrong for telling a compound
    number from two counts: «مية وخمسين» is one number (150) because the second
    word carries «و», while «والاتنين تسعمية» is a count followed by a wattage.
    """
    for raw in str(text).split():
        w = raw.strip("،.؟!:؛\"'()[]«»")
        if not w:
            continue
        yield w, strip_prefix(w)


def parse_wattages(text):
    """Every wattage the line says, as a set of ints.

    This is the check the number check cannot make: a line can say a number the
    card also prints and still be talking about the wrong product. Eighty
    against a card that says eighty-seven passes the number check on the eighty
    only if the card prints eighty too - which it never does - so the wattages
    are compared against the card's own wattages, not against the product.

    How a run of number words is read (main, 2026-12-31): a run whose later words
    carry a glued «و» is one compound number («مية وخمسين» is 150, «ألف وخمسمية»
    is 1500); a run of separate numbers is a count followed by a value, and the
    last one is the value («والاتنين تسعمية واط» is 900, not 902).
    """
    out = set()
    run = []
    for raw, w in raw_words(str(text)):
        if w in WATT_UNITS:
            if run:
                compound = any(r.startswith("و") and len(r) > 2 and strip_prefix(r) in NUMBER_WORDS
                               for r, _ in run[1:])
                if compound:
                    v = parse_int([x for _, x in run if not isinstance(x, int)])
                elif isinstance(run[-1][1], int):
                    v = float(run[-1][1])
                else:
                    v = parse_int([run[-1][1]])
                if v is None:
                    v = parse_int([x for _, x in run])
                if v is not None:
                    out.add(int(round(v)))
            run = []
            continue
        if re.fullmatch(r"\d+", w):
            run.append((raw, int(w)))
            continue
        if w in NUMBER_WORDS:
            run.append((raw, w))
            continue
        run = []
    return out


def self_test():
    """The cases main named, so a change to the run rule fails loudly."""
    cases = [
        ("والاتنين تسعمية واط، يعني نفس القدرة في التسخين.", {900}),
        ("مية وخمسين واط", {150}),
        ("تسعمية واط", {900}),
        ("ألف وخمسمية واط", {1500}),
        ("قدرتها 1200 واط والجريل 1000 واط", {1200, 1000}),
        ("خمسمية وخمسين وات", {550}),
    ]
    bad = []
    for text, want in cases:
        got = parse_wattages(text)
        if got != want:
            bad.append((text, want, got))
    if bad:
        for text, want, got in bad:
            print("SELF-TEST FAIL %r: want %s, got %s" % (text, want, got))
        return 1
    print("self-test ok: %d wattage cases" % len(cases))
    return 0


def card_wattages(spec):
    txt = " ".join(str(t) for _, t in card_strings(spec))
    out = set(int(m.group(1)) for m in WATT_RE.finditer(txt))
    out |= parse_wattages(txt)
    return out


def parse_codes(text):
    """Every spoken model code the line says: letter + digit run."""
    codes = set()
    run = ""
    for w in words(text):
        if w in ("أو", "او"):
            # the word "or", not the letter O
            if run and re.search(r"\d", run):
                codes.add(run)
            run = ""
            continue
        if w in LETTERS:
            run += LETTERS[w]
            continue
        if w in DIGIT_WORD:
            run += DIGIT_WORD[w]
            continue
        if run and re.search(r"\d", run):
            codes.add(run)
        run = ""
    if run and re.search(r"\d", run):
        codes.add(run)
    return {c for c in codes if CODE_RE.match(c)}


def norm_number(tok):
    t = tok.replace(",", "").rstrip(".,:%")
    try:
        return round(float(t), 4)
    except ValueError:
        return None


def card_strings(spec):
    out = [("headline", spec.get("headline") or "")]
    for i, b in enumerate(spec.get("bullets") or []):
        out.append(("bullet %d" % (i + 1), b))
    for i, it in enumerate(spec.get("items") or []):
        out.append(("item %d code" % (i + 1), it.get("code") or ""))
        out.append(("item %d label" % (i + 1), it.get("label") or ""))
    if spec.get("subtitle"):
        out.append(("subtitle", spec["subtitle"]))
    if spec.get("footnote"):
        out.append(("footnote", spec["footnote"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=False)
    ap.add_argument("--self-test", action="store_true",
                    help="run the wattage-run cases main named on 2026-12-31 and exit")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not args.episode:
        ap.error("--episode is required unless --self-test is used")

    pkg = ROOT / "episodes" / args.episode
    content = json.loads((pkg / "content.json").read_text(encoding="utf-8"))
    narration = json.loads((pkg / "narration.json").read_text(encoding="utf-8"))
    # a line may carry field references; the check reads the words they expand to
    from expand_lines import expand, load as load_lines
    _nar, _listings = load_lines(pkg)
    lines = {k: expand(v, _nar, _listings) for k, v in narration["lines"].items()}
    slots = content["slots"]
    specs = slots.get("card_text") or []
    voices = slots.get("voice") or []
    if not specs:
        raise SystemExit("no card_text slots: nothing to check")

    # A reference that reaches a card is a broken frame: the card must print the
    # words the voice says, never {fact.x} or {listing.x}. This is not a number so
    # no number check can catch it - measured 2026-12-13, when aw-033 went public
    # with "{fact.rh}" printed where the humidity belongs.
    for i, spec in enumerate(specs):
        if not spec:
            continue
        for field in ("headline", "bullets", "text"):
            val = spec.get(field)
            if val is None:
                continue
            items = val if isinstance(val, list) else [val]
            for item in items:
                if "{" in str(item) or "}" in str(item):
                    raise SystemExit(
                        "card %02d %s carries an unexpanded reference: %r - a card prints "
                        "the spoken words, never a field reference" % (i, field, str(item)))

    # the voice file may carry a word after its number (00_opening.m4a); the
    # narration is keyed by the number alone
    sh_path = pkg / "spoken_shorthand.json"
    pairs = []
    if sh_path.exists():
        pairs = json.loads(sh_path.read_text(encoding="utf-8")).get("pairs") or []

    failures, unchecked, relaxed, watt_failures = [], [], [], []
    # every wattage any card in the episode prints - the set the voice is
    # allowed to name. A wattage said out loud that no card prints is a number
    # nobody has anchored to a product.
    episode_w = set()
    for spec in specs:
        if spec:
            episode_w |= card_wattages(spec)
    used_pairs = {}
    checked = 0
    for i, spec in enumerate(specs):
        if not spec:
            continue
        stem = Path(voices[i]).stem if i < len(voices) else "%02d" % i
        m = re.match(r"\d+", stem)
        clip = m.group(0) if m else stem
        line = lines.get(clip)
        if line is None:
            failures.append("clip %s: a card exists but the narration has no line for it" % clip)
            continue
        nums = parse_numbers(line)
        codes = parse_codes(line)
        line_w = parse_wattages(line)
        card_w = card_wattages(spec)
        stray = line_w - episode_w
        if stray:
            watt_failures.append(
                "clip %s: the line says %s watts, and no card in the episode prints that wattage"
                % (clip, ", ".join(str(x) for x in sorted(stray))))
        if card_w and line_w - card_w:
            watt_failures.append(
                "clip %s: the line says %s watts, the card says %s"
                % (clip, ", ".join(str(x) for x in sorted(line_w - card_w)),
                   ", ".join(str(x) for x in sorted(card_w))))
        for where, text in card_strings(spec):
            for tok in TOKEN_RE.findall(str(text)):
                tok = tok.rstrip(".,:%")
                if not re.search(r"\d", tok):
                    continue
                checked += 1
                if CODE_RE.match(tok):
                    if tok.upper() not in {c.upper() for c in codes}:
                        failures.append(
                            "clip %s %s: model code %s is not in the line (line says: %s)"
                            % (clip, where, tok, ", ".join(sorted(codes)) or "no code"))
                    continue
                val = norm_number(tok)
                if val is None:
                    unchecked.append("clip %s %s: %s" % (clip, where, tok))
                    continue
                if val not in nums:
                    ok = [p for p in pairs
                          if float(p.get("card")) == val and float(p.get("spoken")) in nums]
                    if ok and not str(ok[0].get("why") or "").strip():
                        # an acceptance without a reason is a defect being filed, not a difference
                        failures.append(
                            "clip %s %s: the acceptance for %s has no reason - every entry needs one"
                            % (clip, where, tok))
                        continue
                    if ok:
                        relaxed.append("clip %s %s: %s accepted as spoken %g (%s)"
                                       % (clip, where, tok, float(ok[0]["spoken"]),
                                          ok[0].get("why", "")))
                        used_pairs.setdefault(
                            "card %g / spoken %g" % (float(ok[0]["card"]), float(ok[0]["spoken"])),
                            ok[0].get("why"))
                        continue
                    failures.append(
                        "clip %s %s: number %s is not in the line (line says: %s)"
                        % (clip, where, tok, ", ".join("%g" % n for n in sorted(nums)) or "no number"))

    # ---- cards that are not one line's card -------------------------------
    # A chart or a cover is held across several lines (or is the whole package),
    # so its numbers are checked against everything the episode says rather than
    # against a single line. Only what is actually PRINTED is checked: a bar with
    # no printed value is not a number on the card.
    spoken = set()
    ep_codes = set()
    for ln in lines.values():
        spoken |= parse_numbers(ln)
        ep_codes |= parse_codes(ln)

    ep_hits = []

    def ep_check(where, text):
        for tok in TOKEN_RE.findall(str(text)):
            tok = tok.rstrip(".,:%")
            if not re.search(r"\d", tok):
                continue
            ep_hits.append(1)
            if CODE_RE.match(tok):
                if tok.upper() not in {c.upper() for c in ep_codes}:
                    failures.append("%s: model code %s is not said anywhere in the episode"
                                    % (where, tok))
                continue
            val = norm_number(tok)
            if val is None:
                unchecked.append("%s: %s" % (where, tok))
            elif val not in spoken:
                failures.append("%s: number %s is not said anywhere in the episode"
                                % (where, tok))

    stamps = []
    seen_charts = set()
    for spec in (slots.get("chart_data") or []):
        if not isinstance(spec, dict) or "series" not in spec:
            continue
        key = json.dumps(spec, sort_keys=True, ensure_ascii=False)
        if key in seen_charts:
            continue
        seen_charts.add(key)
        ep_check("chart title", spec.get("title", ""))
        for r in spec["series"]:
            printed = r.get("display") if r.get("display") is not None else r.get("value")
            ep_check("chart bar %s" % (r.get("label") or ""), printed)
        if spec.get("footer"):
            stamps.append("chart footer: %s" % spec["footer"])

    cov_path = pkg / "cover.json"
    if cov_path.exists():
        cov = json.loads(cov_path.read_text(encoding="utf-8"))
        for field in ("product", "line1", "line2", "badge", "label"):
            ep_check("cover %s" % field, cov.get(field, ""))
        if cov.get("footnote"):
            stamps.append("cover footnote: %s" % cov["footnote"])
    checked += len(ep_hits)

    for w in watt_failures:
        print("WATTAGE %s" % w)
    print("checked %d digit-bearing strings across %d cards"
          % (checked, sum(1 for s in specs if s)))
    for u in unchecked:
        print("  not machine-checkable (name or host, said as words): %s" % u)
    for r in relaxed:
        print("  rounded in the voice, card keeps the model figure: %s" % r)
    print("")
    for st in stamps:
        print("  dated stamp, checked against the fetch date and not against the voice: %s" % st)
    print("REVIEW - deliberate card/voice differences used in this episode, read once before publish:")
    if used_pairs:
        for key, why in sorted(used_pairs.items()):
            print("  %s : %s" % (key, why))
        if len(used_pairs) >= 4:
            print("  WARNING: %d entries. Four is where this list stops meaning anything -"
                  " a deliberate difference is rare, and a long list is cards being written"
                  " by hand. Read every entry before publish." % len(used_pairs))
    else:
        print("  none - every card number is said exactly as printed")
    if failures or watt_failures:
        print("")
        for f in failures:
            print("FAIL %s" % f)
        print("")
        if failures:
            print("%d card strings do not match their spoken line" % len(failures))
        if watt_failures:
            print("%d wattage problems between the voice and the cards" % len(watt_failures))
        return 1
    print("every number and model code on every card is one the line says")
    return 0


if __name__ == "__main__":
    sys.exit(main())
