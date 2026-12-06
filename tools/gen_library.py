#!/usr/bin/env python3
"""Generate the template library and the character records as repo data files.

Deterministic: same input, same files. Nothing here renders anything; it writes
definitions and marks each one honestly:

  status "rendered"  the renderer can draw it today with the primitives it has
  status "defined"   valid definition, waiting on a primitive that does not exist yet

  python3 tools/gen_library.py            # writes templates/ and characters/
  python3 tools/gen_library.py --dry-run  # counts only
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# what render/render.py can actually draw today
RENDERABLE = {"card_hold"}

CATEGORIES = [
    ("phones", "موبايلات", "phones"),
    ("laptops", "لابتوبات", "laptops"),
    ("audio", "سماعات", "audio gear"),
    ("appliances", "أجهزة منزلية", "home appliances"),
    ("gaming", "ألعاب", "gaming"),
    ("cameras", "كاميرات", "cameras"),
    ("watches", "ساعات", "watches"),
    ("tvs", "شاشات", "tvs"),
    ("accessories", "إكسسوارات", "accessories"),
    ("cars", "عربيات", "cars"),
    ("kitchen", "أدوات مطبخ", "kitchen tools"),
    ("care", "عناية شخصية", "personal care"),
    ("fashion", "ملابس وأحذية", "fashion"),
    ("general", "منتج عام", "general product"),
    ("dialogue", "حوار بين شخصين", "dialogue between two people"),
]

# angle -> (ar, en, primitives, extra slots, extra shots)
ANGLES = [
    ("quick", "مراجعة سريعة", "quick review", ["card_hold"], [], []),
    ("deep", "مراجعة مفصلة", "deep review", ["card_hold", "caption_overlay"],
     [{"id": "caption", "kind": "text", "required": False, "max_chars": 90}],
     [{"id": "caption", "source": "card", "text_from": "caption", "duration": "auto", "motion": "hold"}]),
    ("compare", "مقارنة", "comparison", ["split_screen"],
     [{"id": "card_b", "kind": "image", "required": True, "role": "second option"}],
     [{"id": "split", "source": "card", "duration": "auto", "motion": "hold"},
      {"id": "split_b", "source": "card_b", "duration": "auto", "motion": "hold"}]),
    ("best_worst", "الأفضل والأسوأ", "best and worst", ["split_screen", "quote"],
     [{"id": "card_b", "kind": "image", "required": True, "role": "second option"},
      {"id": "quote", "kind": "text", "required": False, "max_chars": 120}],
     [{"id": "split", "source": "card", "duration": "auto", "motion": "hold"},
      {"id": "split_b", "source": "card_b", "duration": "auto", "motion": "hold"},
      {"id": "quote", "source": "card", "text_from": "quote", "duration": "auto", "motion": "hold"}]),
    ("before_after", "قبل وبعد", "before and after", ["broll_cutaway"],
     [{"id": "broll", "kind": "video", "required": False, "role": "real footage"}],
     [{"id": "broll", "source": "broll", "duration": "auto", "motion": "hold"}]),
    ("step_by_step", "خطوة بخطوة", "step by step", ["caption_overlay"],
     [{"id": "caption", "kind": "text", "required": True, "max_chars": 90}],
     [{"id": "step", "source": "card", "text_from": "caption", "duration": "fixed", "seconds": 4.0, "motion": "hold"}]),
    ("mistakes", "أخطاء شائعة", "common mistakes", ["caption_overlay", "quote"],
     [{"id": "caption", "kind": "text", "required": True, "max_chars": 90},
      {"id": "quote", "kind": "text", "required": False, "max_chars": 120}],
     [{"id": "cap", "source": "card", "text_from": "caption", "duration": "auto", "motion": "hold"},
      {"id": "quote", "source": "card", "text_from": "quote", "duration": "auto", "motion": "hold"}]),
    ("price_value", "السعر مقابل القيمة", "price versus value", ["chart"],
     [{"id": "chart", "kind": "image", "required": False, "role": "price chart"}],
     [{"id": "chart", "source": "chart", "duration": "auto", "motion": "hold"}]),
    ("qa", "سؤال وجواب", "questions and answers", ["quote"],
     [{"id": "quote", "kind": "text", "required": True, "max_chars": 140}],
     [{"id": "quote", "source": "card", "text_from": "quote", "duration": "auto", "motion": "hold"}]),
    ("hands_on", "تجربة عملية", "hands on", ["broll_cutaway", "caption_overlay"],
     [{"id": "broll", "kind": "video", "required": False, "role": "real footage"},
      {"id": "caption", "kind": "text", "required": False, "max_chars": 90}],
     [{"id": "broll", "source": "broll", "duration": "auto", "motion": "hold"},
      {"id": "cap", "source": "card", "text_from": "caption", "duration": "auto", "motion": "hold"}]),
]

# dialogue angles: two speakers in a situation, not one narrator
DIALOGUE_ANGLES = [
    ("advice", "نصيحة", "advice"),
    ("argument", "خلاف", "argument"),
    ("explanation", "شرح", "explanation"),
    ("complaint_resolved", "شكوى اتحلت", "complaint resolved"),
    ("price_negotiation", "فصال على السعر", "price negotiation"),
    ("first_time_buyer", "أول مرة يشتري", "first-time buyer"),
    ("seller_vs_buyer", "البيّاع والمشتري", "seller versus buyer"),
    ("skeptic_convinced", "المشكك واقتنع", "skeptic convinced"),
    ("two_options", "واحد بيختار لواحد", "choosing between two"),
    ("regret", "ندم بعد الشراء", "buyer's regret"),
]

ARCHETYPES = [
    ("reviewer", "المراجع"),
    ("expert", "الخبير"),
    ("blunt", "الصريح"),
    ("casual", "المستخدم العادي"),
    ("comparer", "المقارن"),
    ("tester", "صاحب التجربة"),
    ("tech", "المعلّق التقني"),
    ("advisor", "مستشار الشراء"),
    ("creator", "صانع المحتوى"),
    ("critic", "الناقد"),
]

TONES = [
    "مصري عامي مباشر، بيشرح من غير مبالغة",
    "هادئ ومحايد، بيقول الصح حتى لو مش عاجب",
    "متحمس بس دقيق في الأرقام",
    "عملي وسريع، بيوصل للنقطة بسرعة",
    "ودود، بيحكي كأنه بينصح صاحبه",
]

PLACEHOLDER = "assets/placeholder_avatar.png"


def build_template(cat, angle):
    cid, car, cen = cat
    aid, aar, aen, prims, extra_slots, extra_shots = angle
    status = "rendered" if set(prims) <= RENDERABLE else "defined"
    slots = [{"id": "card", "kind": "image", "required": True, "role": "card"},
             {"id": "voice", "kind": "audio", "required": True, "role": "voiceover"}] + extra_slots
    shots = [{"id": "open", "source": "card", "duration": "auto", "motion": "hold",
              "transition": "cut"}] + extra_shots
    return {
        "id": "%s_%s" % (cid, aid),
        "version": 1,
        "title": {"ar": "%s — %s" % (aar, car), "en": "%s: %s" % (aen, cen)},
        "category": cid,
        "status": status,
        "primitives": prims,
        "shapes": ["16x9", "9x16"],
        "fps": 25,
        "slots": slots,
        "shots": shots,
        "style": {"font": "Cairo-ExtraBold.ttf", "safe_area_pct": 8, "text_align": "right"},
        "audio": {"normalize": {"I": -16, "TP": -1.5, "LRA": 11}},
        "subtitles": {"burn": False},
    }


def build_dialogue_template(cat, angle):
    cid, car, cen = cat
    aid, aar, aen = angle
    return {
        "id": "%s_%s" % (cid, aid),
        "version": 1,
        "title": {"ar": "حوار: %s — %s" % (aar, car), "en": "Dialogue: %s" % aen},
        "category": cid,
        "status": "defined",
        "primitives": ["dialogue_split", "caption_overlay"],
        "shapes": ["16x9", "9x16"],
        "fps": 25,
        "slots": [
            {"id": "speaker_a", "kind": "character", "required": True, "role": "first presenter"},
            {"id": "speaker_b", "kind": "character", "required": True, "role": "second presenter"},
            {"id": "lines", "kind": "text_list", "required": True, "max_items": 40, "max_chars": 160},
            {"id": "voice", "kind": "audio", "required": True, "role": "one clip per line"},
            {"id": "card", "kind": "image", "required": False, "role": "situation card"},
        ],
        "shots": [
            {"id": "open", "source": "card", "duration": "auto", "motion": "hold", "transition": "cut"},
            {"id": "exchange", "source": "card", "text_from": "lines", "duration": "auto",
             "motion": "hold", "transition": "cut"},
        ],
        "style": {"font": "Cairo-ExtraBold.ttf", "safe_area_pct": 8, "text_align": "right"},
        "audio": {"normalize": {"I": -16, "TP": -1.5, "LRA": 11}},
        "subtitles": {"burn": True},
    }


def build_character(arch, n):
    aid, aar = arch
    return {
        "id": "char_%s_%02d" % (aid, n),
        "version": 1,
        "name": {"ar": "%s %d" % (aar, n), "en": "%s %d" % (aid, n)},
        "archetype": aid,
        "status": "defined",
        "voice": {"kind": "tts" if n % 2 else "recorded", "lang": "ar-EG",
                  "voice_id": "ar-EG-%s-%02d" % (aid, n), "speed": 1.0},
        "look": {"avatar": PLACEHOLDER},
        "persona": {"tone": TONES[n % len(TONES)], "banned_phrases": []},
        "default": False,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--characters-per-archetype", type=int, default=50)
    args = ap.parse_args()

    templates = []
    for c in CATEGORIES:
        if c[0] == "dialogue":
            templates += [build_dialogue_template(c, a) for a in DIALOGUE_ANGLES]
        else:
            templates += [build_template(c, a) for a in ANGLES]
    characters = [build_character(a, n) for a in ARCHETYPES
                  for n in range(1, args.characters_per_archetype + 1)]

    rendered = sum(1 for t in templates if t["status"] == "rendered")
    print("templates: %d (rendered %d, defined %d)" % (len(templates), rendered, len(templates) - rendered))
    print("characters: %d" % len(characters))
    if args.dry_run:
        return

    tdir = ROOT / "templates"
    cdir = ROOT / "characters"
    tdir.mkdir(exist_ok=True)
    cdir.mkdir(exist_ok=True)
    for t in templates:
        (tdir / (t["id"] + ".json")).write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in characters:
        (cdir / (c["id"] + ".json")).write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written to templates/ and characters/")


if __name__ == "__main__":
    main()
