#!/usr/bin/env python3
"""Expand a narration line into the words the narrator says.

A narration line is a template. Prices, wattages, capacities and model codes are
field references, never typed into the line: {listing.listing_twob1.price},
{fact.watt87}, {fact.model87}. The words come from tools/arabic_numbers.py, so
the spoken number and the number in the data file cannot disagree - nobody wrote
the words twice.

A literal number in a line fails the build. That is the check that would have
caught every wrong price this channel has shipped: a number typed by hand into a
line, next to a card that said something else.

  python3 tools/expand_lines.py --episode ep11 --check   # fail on literals
  python3 tools/expand_lines.py --episode ep11           # print the expanded lines
"""
import argparse
import ast
import json
import operator
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arabic_numbers import to_words  # noqa: E402
from check_cards import CODE_RE, LETTERS, DIGIT_WORD, NUMBER_WORDS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REF = re.compile(r"\{([^{}]+)\}")
# the voice says إيه, not ايه: prefer the hamza spelling where the map has both
SPELL = {}
for _k, _v in LETTERS.items():
    if _v not in SPELL or _k.startswith("إ"):
        SPELL[_v] = _k
DIGIT_SPELL = {v: k for k, v in DIGIT_WORD.items()}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
       ast.Mult: operator.mul, ast.Div: operator.truediv}


def spell_code(code):
    """A1383 -> إيه واحد تلاتة تمانية تلاتة, the way the voice says a model number."""
    out = []
    for ch in str(code):
        if ch.isalpha():
            out.append(SPELL.get(ch.upper(), ch))
        elif ch.isdigit():
            out.append(DIGIT_SPELL[ch])
    return " ".join(out)


def _dotted(node):
    """listing.jumia9.price is two Attributes deep: flatten it back to the key."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return ".".join(reversed(parts))


def _eval(node, names):
    if isinstance(node, ast.Expression):
        return _eval(node.body, names)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, ast.Attribute):
        key = _dotted(node)
        if key is not None:
            return names[key]
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left, names), _eval(node.right, names))
    raise ValueError("a fact expression may only add, subtract, multiply or divide prices")


def load(pkg):
    narration = json.loads((pkg / "narration.json").read_text(encoding="utf-8"))
    listings = {}
    lp = pkg / "listings.json"
    if lp.exists():
        listings = {c["id"]: c for c in json.loads(lp.read_text(encoding="utf-8")).get("cards", [])}
    return narration, listings


def resolve(ref, narration, listings):
    """One reference, in the words the voice says."""
    if ref.startswith("listing."):
        _, card_id, field = ref.split(".")
        if card_id not in listings:
            raise KeyError("no listing %r in listings.json" % card_id)
        val = listings[card_id].get(field)
        if val is None:
            raise KeyError("listing %r has no %r" % (card_id, field))
        return to_words(val)
    if ref.startswith("fact."):
        name = ref[5:]
        facts = narration.get("facts") or {}
        if name not in facts:
            raise KeyError("no fact %r in narration.json" % name)
        fact = facts[name]
        if isinstance(fact, dict) and "expr" in fact:
            names = {}
            for cid, c in listings.items():
                # the expression is written the way a line writes it: listing.<id>.price
                # any other numeric field (a per-kilo figure, a pack size) works too
                for field, value in c.items():
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        names["listing.%s.%s" % (cid, field)] = value
                        names["%s.%s" % (cid, field)] = value
            return to_words(_eval(ast.parse(str(fact["expr"]), mode="eval"), names))
        # a model number is a string of letters and digits, not a quantity: a
        # fact marked {"spell": "SAF80W-B5"} is read out letter by letter even
        # when its shape is not the A1234 shape spell_code was first written for
        if isinstance(fact, dict) and "spell" in fact:
            return spell_code(str(fact["spell"]))
        if isinstance(fact, str) and CODE_RE.match(fact):
            return spell_code(fact)
        return to_words(fact)
    raise KeyError("unknown reference {%s}" % ref)


def expand(line, narration, listings):
    return REF.sub(lambda m: resolve(m.group(1).strip(), narration, listings), str(line))


IDIOM_NUMBERS = {"واحد", "واحدة"}


def is_number_word(tok):
    """A whole number word, not a number hiding inside a longer word.

    The old check split every token on «و» to catch compounds like «سبعة وتمانين»,
    which made «يومية» a number because it splits into «» + «مية»: sk-013's line
    «الحياة اليومية» was refused and the line had to be rewritten around the bug
    (main, 2026-12-28: "صلّح البارسر نفسه، مش النص"). Now a token counts only when
    the whole token is a number word, when it is one behind a leading «و», or when
    every part of a «و» compound is a number word.
    """
    # «واحد» and «واحدة» are how the lines say "a single one" - «خط واحد», «ركن
    # واحد», «نهر واحد». They are not a quantity typed by hand, and flagging them
    # would push the writer to change good Arabic to please the checker, which is
    # the thing main objected to (2026-12-28). No episode has ever carried a price
    # of one pound.
    if tok in IDIOM_NUMBERS:
        return False
    if tok in NUMBER_WORDS:
        return True
    core = tok[1:] if tok.startswith("و") and len(tok) > 1 else tok
    if core in NUMBER_WORDS:
        return True
    parts = [p for p in tok.split("و") if p]
    return len(parts) >= 2 and all(p in NUMBER_WORDS for p in parts)


def literals(line):
    """Number words or digits left in the line once the references are taken out."""
    bare = REF.sub(" ", str(line))
    found = []
    for tok in re.findall(r"[^\s،.:؛!؟]+", bare):
        if re.search(r"\d", tok):
            found.append(tok)
        elif is_number_word(tok):
            found.append(tok)
    return found


def self_test():
    """The two cases main named, plus the compounds the old check existed for."""
    cases = [
        ("الحياة اليومية", 0),          # «مية» inside a word is not a number
        ("مية جنيه", 1),                # a whole number word still stops the build
        ("سبعة وتمانين", 2),   # two tokens, both numbers
        ("ميةوتمانين", 1),
        ("قيمة أعلى", 0),
        ("أمة ومهمة", 0),
        ("منمية", 0),
        ("٢٥ جنيه", 1),                 # digits, Arabic-Indic
        ("ميتين وخمسين", 2),
        ("الكمية مش السعر", 0),
        ("خط واحد بين الجبال والسهل", 0),   # idiom, not a quantity
        ("نهر واحد", 0),
    ]
    bad = 0
    for text, want in cases:
        got = len(literals(text))
        ok = got == want
        print("%s %-22s -> %d%s" % ("ok  " if ok else "FAIL", text, got,
                                    "" if ok else " (wanted %d)" % want))
        bad += 0 if ok else 1
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--self-test", action="store_true",
                    help="check the number-word matcher and exit")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    pkg = ROOT / "episodes" / args.episode
    narration, listings = load(pkg)
    lines = narration["lines"]

    if args.check:
        bad = []
        for clip in sorted(lines, key=lambda k: int(k) if k.isdigit() else 0):
            lit = literals(lines[clip])
            if lit:
                bad.append((clip, lit, lines[clip]))
        if bad:
            for clip, lit, line in bad:
                print("FAIL line %s: %s typed into the line - use a field reference (%s)"
                      % (clip, ", ".join(lit), line))
            print("")
            print("%d line%s carry a hand-typed number" % (len(bad), "" if len(bad) == 1 else "s"))
            return 1
        print("no line carries a hand-typed number")
        return 0

    for clip in sorted(lines, key=lambda k: int(k) if k.isdigit() else 0):
        print("%s | %s" % (clip, expand(lines[clip], narration, listings)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
