#!/usr/bin/env python3
"""A Quran line's card has to carry the verse itself, in the verse font.

Main, 2026-12-31: «قناة دينية من غير نص الآية على الكارت مش تفصيلة، دي ثقة القناة
كلها». sk-015 shipped with a card that said «الآية كاملة» where the verse should
be, and the same hole was in sk-011 and sk-012 («الآية» alone); sk-014 carried
the verse as a bullet, which the card tool draws in Cairo — and Cairo drops the
Uthmani marks. Only sk-013 had it right.

So this gate reads religious.json, and for every Quran line it requires the
card to carry `"verse"` with the verse's own text:

  * the card must have a non-empty `verse` field. That field is what the card
    tool draws in Noto Sans Arabic (the font that keeps the marks); a verse put
    in `bullets` is drawn in Cairo and is refused here for that reason.
  * the text must equal the verse as stored in religious.json (whitespace
    collapsed) — the same text check_religious already matched against
    references/quran.json, so the card and the mushaf cannot drift apart.
  * a template placeholder is refused: a card whose only text is «الآية» or
    «الآية كاملة» is a card with no verse on it, whatever else it says.
  * the verse has to be long enough to be a verse: anything under 20 characters
    is a fragment, not the line.

Packages with no religious.json are not this gate's business and pass.

  python3 tools/check_verse_card.py --episode sk-015
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACEHOLDERS = {"الآية", "الآية كاملة", "الآية الكريمة", "نص الآية", "verse"}
MIN_VERSE = 20


def norm(s):
    return " ".join(str(s or "").split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    rel = ep / "religious.json"
    if not rel.exists():
        print("ok %s: no religious.json, no verse card to check" % a.episode)
        return 0
    religious = json.loads(rel.read_text(encoding="utf-8"))
    quran = religious.get("quran") or []
    if not quran:
        print("ok %s: religious.json carries no Quran line" % a.episode)
        return 0
    lc_path = ep / "lines_cards.json"
    if not lc_path.exists():
        print("FAIL %s: religious.json quotes Quran but there is no lines_cards.json" % a.episode)
        return 1
    cards = json.loads(lc_path.read_text(encoding="utf-8")).get("cards") or {}
    bad = []
    for entry in quran:
        key = str(entry.get("line") or "")
        text = norm(entry.get("text"))
        where = "line %s (سورة %s آية %s)" % (key, entry.get("surah"), entry.get("ayah"))
        card = cards.get(key)
        if not isinstance(card, dict):
            bad.append("%s: no card in lines_cards.json" % where)
            continue
        verse = norm(card.get("verse"))
        bullets = [norm(b) for b in (card.get("bullets") or []) if isinstance(b, str)]
        if not verse:
            if any(norm(text) == b for b in bullets):
                bad.append("%s: the verse is in `bullets`, so the card tool draws it in "
                           "Cairo and drops the Uthmani marks - move it to `verse`" % where)
            else:
                said = " / ".join([norm(card.get("headline"))] + bullets).strip(" /")
                bad.append("%s: the card carries no verse text%s" % (
                    where, (" (it says: %s)" % said[:60]) if said else ""))
            continue
        if verse in {norm(p) for p in PLACEHOLDERS}:
            bad.append("%s: the card says «%s», not the verse" % (where, verse[:40]))
            continue
        if len(verse) < MIN_VERSE:
            bad.append("%s: `verse` is %d characters - too short to be the verse"
                       % (where, len(verse)))
            continue
        if text and verse != text:
            bad.append("%s: the card's verse does not match religious.json\n"
                       "        card:  %s\n        stored: %s"
                       % (where, verse[:120], text[:120]))
    if bad:
        print("FAIL %s: the Quran card is not carrying its verse" % a.episode)
        for b in bad:
            print("  " + b)
        print("  the verse goes in lines_cards.json as \"verse\": <text as stored>, "
              "and the card tool draws it in Noto Sans Arabic")
        return 1
    print("ok %s: %d Quran line(s) carry their verse on the card"
          % (a.episode, len(quran)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
