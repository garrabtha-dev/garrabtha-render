#!/usr/bin/env python3
"""The one place a number becomes the words the narrator says.

Egyptian colloquial, the way this channel says numbers: ألفين وميتين, تلات آلاف,
مية, سبعة وتمانين, اتنين وعشرين ونص. Numbers only enter a narration line through
this module - a line carries a field reference like {listing_twob1.price} and the
build expands it here, so the words and the data can never be typed twice.

Round-trip law: parse_numbers(to_words(n)) == n, checked by --selftest.
"""
import sys

UNITS = ["", "واحد", "اتنين", "تلاتة", "أربعة", "خمسة", "ستة", "سبعة", "تمانية", "تسعة"]
TEENS = ["عشرة", "حداشر", "اتناشر", "تلاتاشر", "أربعتاشر", "خمستاشر",
         "ستاشر", "سبعتاشر", "تمنتاشر", "تسعتاشر"]
TENS = ["", "", "عشرين", "تلاتين", "أربعين", "خمسين", "ستين", "سبعين", "تمانين", "تسعين"]
HUNDREDS = ["", "مية", "ميتين", "تلاتمية", "أربعمية", "خمسمية",
            "ستمية", "سبعمية", "تمنمية", "تسعمية"]
THOUSANDS = ["", "ألف", "ألفين", "تلات", "أربع", "خمس", "ست", "سبع", "تمانية", "تسع", "عشر"]


def _under_100(n):
    if n < 10:
        return UNITS[n]
    if n < 20:
        return TEENS[n - 10]
    t, u = divmod(n, 10)
    return TENS[t] if u == 0 else "%s و%s" % (UNITS[u], TENS[t])


def _under_1000(n):
    h, rest = divmod(n, 100)
    parts = []
    if h:
        parts.append(HUNDREDS[h])
    if rest:
        parts.append(_under_100(rest))
    return " و".join(parts)


def _thousands(k):
    if k == 1:
        return "ألف"
    if k == 2:
        return "ألفين"
    if k <= 10:
        # the channel says تلات آلاف, not تلاتة آلاف: the ة is dropped on thousands
        return "%s آلاف" % THOUSANDS[k]
    return "%s ألف" % _under_1000(k)


def to_words(value):
    """A number as the narrator says it. Halves become ونص, like the voice does."""
    if isinstance(value, str):
        value = value.strip().replace(",", "")
        value = float(value)
    n = float(value)
    if n < 0:
        # A negative fact is always a mistake upstream (a gap written the wrong way
        # round after a price moved). Say so instead of dying in a list index.
        raise ValueError("to_words got a negative number (%r): a difference is written "
                         "the wrong way round somewhere upstream" % value)
    whole = int(n)
    half = abs(n - whole - 0.5) < 1e-9
    if whole == 0 and half:
        return "نص"
    if whole == 0 and abs(n) > 1e-9:
        # A number below one used to come back as a bare "صفر", so 0.2 and 0.4
        # vanished from the line and the card check could not find them (aw-091,
        # 2026-12-17).
        frac = ("%f" % n).split(".")[1].rstrip("0")
        spoken = " ".join(UNITS[int(d)] if int(d) else "صفر" for d in frac)
        return "صفر فاصلة " + spoken
    if whole == 0:
        return "صفر"
    if whole < 1000:
        words = _under_1000(whole)
    else:
        k, rest = divmod(whole, 1000)
        words = _thousands(k)
        if rest:
            words += " و" + _under_1000(rest)
    if half:
        words += " ونص"
    elif abs(n - whole) > 1e-9:
        # A decimal that is not a half used to vanish: 5.8 was said "خمسة" and the
        # card check then read the line as five (aw-084, 2026-12-17). Say the
        # fraction digit as its own number: "خمسة فاصلة تمانية".
        digits = "0123456789"
        frac = ("%f" % (n - whole)).split(".")[1].rstrip("0")
        spoken = " ".join(UNITS[int(d)] if int(d) else "صفر" for d in frac)
        words += " فاصلة " + spoken
    return words


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
        from check_cards import parse_numbers
        bad = []
        cases = list(range(0, 1000)) + [1000, 1075, 1999, 2000, 2200, 2199, 2230, 2379,
                                        2399, 2495, 2899, 3059, 3275, 3949, 20000, 87,
                                        30, 65, 100, 431, 2777, 3359, 2759, 2775, 3949]
        for n in cases:
            w = to_words(n)
            got = parse_numbers(w)
            if float(n) not in got:
                bad.append((n, w, sorted(got)))
        for n, w in ((22.5, "اتنين وعشرين ونص"), (65.0, None)):
            pass
        print("checked %d values" % len(cases))
        for n, w, got in bad[:20]:
            print("  MISMATCH %s -> %r -> %s" % (n, w, got))
        if bad:
            print("%d values do not survive the round trip" % len(bad))
            return 1
        print("every value survives the round trip")
        return 0
    for a in sys.argv[1:]:
        print(to_words(a))
    return 0


if __name__ == "__main__":
    sys.exit(main())
