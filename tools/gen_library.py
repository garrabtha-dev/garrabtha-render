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
RENDERABLE = {"card_hold", "caption_overlay"}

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

# situations two people can be in, for the dialogue category
SITUATIONS = [
    ("shop_return", "بيرجع منتج في المحل"),
    ("shop_haggle", "بيفاصل على السعر"),
    ("shop_warranty", "بيسأل على الضمان"),
    ("shop_upgrade_pitch", "البيّاع بيقنعه ياخد الأغلى"),
    ("shop_out_of_stock", "المنتج خلص"),
    ("home_family_argument", "خلاف في البيت على الشراء"),
    ("home_budget_talk", "كلام عن الميزانية"),
    ("home_install_fail", "التركيب مشي غلط"),
    ("tech_repair_visit", "الفني جه يصلّح"),
    ("tech_install_visit", "الفني جه يركّب"),
    ("tech_warranty_claim", "مطالبة ضمان"),
    ("family_gift_choice", "بيختاروا هدية"),
    ("family_first_phone", "أول موبايل لابنهم"),
    ("family_shared_purchase", "شراء مشترك"),
    ("buyer_first_time", "أول مرة يشتري"),
    ("buyer_regret", "ندم بعد الشراء"),
    ("buyer_two_options", "بين اختيارين"),
    ("friend_recommends", "صاحب بينصح صاحبه"),
    ("seller_pushes", "بيّاع بيضغط"),
    ("online_vs_shop", "أونلاين ولا محل"),
]

# reaction angles: one person reacting, no second presenter
REACTION_ANGLES = [
    ("genuine_surprise", "مفاجأة حقيقية", "genuine surprise"),
    ("disappointment", "خيبة أمل", "disappointment"),
    ("i_was_wrong", "كنت غلط", "I was wrong"),
    ("worth_it", "يستاهل", "worth it"),
    ("not_worth_it", "مش يستاهل", "not worth it"),
    ("price_shock", "صدمة سعر", "price shock"),
    ("better_than_expected", "أحسن من المتوقع", "better than expected"),
    ("worse_than_expected", "أوحش من المتوقع", "worse than expected"),
    ("relief", "ارتياح", "relief"),
    ("regret", "ندم", "regret"),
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


def build_situation_template(cat, situation, angle):
    cid, car, cen = cat
    sid, sar = situation
    aid, aar, aen = angle
    return {
        "id": "%s_%s_%s" % (cid, sid, aid),
        "version": 1,
        "title": {"ar": "حوار: %s — %s" % (sar, aar), "en": "Dialogue: %s, %s" % (sid, aen)},
        "category": cid,
        "situation": sid,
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


def build_reaction_template(cat, angle):
    cid, car, cen = cat
    aid, aar, aen = angle
    return {
        "id": "reaction_%s_%s" % (cid, aid),
        "version": 1,
        "title": {"ar": "رد فعل: %s — %s" % (aar, car), "en": "Reaction: %s, %s" % (aen, cen)},
        "category": "reaction",
        "status": "defined",
        "primitives": ["broll_cutaway", "caption_overlay", "quote"],
        "shapes": ["16x9", "9x16"],
        "fps": 25,
        "slots": [
            {"id": "presenter", "kind": "character", "required": True, "role": "the person reacting"},
            {"id": "broll", "kind": "video", "required": False, "role": "the product footage being reacted to"},
            {"id": "card", "kind": "image", "required": True, "role": "product card"},
            {"id": "reaction", "kind": "text", "required": True, "max_chars": 140},
            {"id": "voice", "kind": "audio", "required": True, "role": "reaction voiceover"},
        ],
        "shots": [
            {"id": "product", "source": "card", "duration": "auto", "motion": "hold", "transition": "cut"},
            {"id": "broll", "source": "broll", "duration": "auto", "motion": "hold", "transition": "cut"},
            {"id": "reaction", "source": "card", "text_from": "reaction", "duration": "auto",
             "motion": "hold", "transition": "cut"},
        ],
        "style": {"font": "Cairo-ExtraBold.ttf", "safe_area_pct": 8, "text_align": "right"},
        "audio": {"normalize": {"I": -16, "TP": -1.5, "LRA": 11}},
        "subtitles": {"burn": True},
    }



# --- real Egyptian names, so no character is called "المراجع 3" ---
MALE_FIRST = [
    ("محمود", "Mahmoud"), ("سيد", "Sayed"), ("كريم", "Karim"), ("أحمد", "Ahmed"),
    ("مصطفى", "Mostafa"), ("عمرو", "Amr"), ("شريف", "Sherif"), ("طارق", "Tarek"),
    ("هشام", "Hesham"), ("وليد", "Walid"), ("رامي", "Ramy"), ("أيمن", "Ayman"),
    ("خالد", "Khaled"), ("إسلام", "Islam"), ("ياسر", "Yasser"), ("مينا", "Mina"),
    ("زياد", "Ziad"), ("حسام", "Hossam"), ("نادر", "Nader"), ("عصام", "Essam"),
    ("مروان", "Marawan"), ("أمير", "Amir"), ("باسم", "Bassem"), ("فادي", "Fady"),
    ("محمد", "Mohamed"), ("علي", "Ali"), ("حسن", "Hassan"), ("إبراهيم", "Ibrahim"),
    ("يوسف", "Youssef"), ("عمر", "Omar"), ("سيف", "Seif"), ("أنس", "Anas"),
]
FEMALE_FIRST = [
    ("هالة", "Hala"), ("نيرة", "Naira"), ("سارة", "Sara"), ("منى", "Mona"),
    ("دينا", "Dina"), ("ياسمين", "Yasmine"), ("نهى", "Noha"), ("رانيا", "Rania"),
    ("مي", "Mai"), ("هبة", "Heba"), ("شيماء", "Shaimaa"), ("آية", "Aya"),
    ("نور", "Nour"), ("سلمى", "Salma"), ("مريم", "Mariam"), ("فاطمة", "Fatma"),
    ("عايدة", "Aida"), ("سماح", "Samah"), ("إيمان", "Eman"), ("غادة", "Ghada"),
    ("ريم", "Reem"), ("لبنى", "Lobna"), ("أميرة", "Amira"), ("بسنت", "Basant"),
    ("جيهان", "Gehan"), ("صفاء", "Safaa"), ("هند", "Hend"), ("وفاء", "Wafaa"),
]
SURNAMES = [
    ("عبد الرحمن", "Abdelrahman"), ("السيد", "Elsayed"), ("فتحي", "Fathy"), ("شعبان", "Shaaban"),
    ("الشرقاوي", "Elsharkawy"), ("منصور", "Mansour"), ("عبد الله", "Abdullah"), ("زكي", "Zaki"),
    ("الشاذلي", "Elshazly"), ("رمضان", "Ramadan"), ("سليمان", "Soliman"), ("عبد العزيز", "Abdelaziz"),
    ("الجندي", "Elgindy"), ("مرسي", "Morsi"), ("حجازي", "Hegazy"), ("سالم", "Salem"),
    ("النجار", "Elngar"), ("عوض", "Awad"), ("بدر", "Badr"), ("الحلواني", "Elhalawany"),
    ("قنديل", "Kandil"), ("شلبي", "Shalaby"), ("الطحاوي", "Eltahawy"), ("خليل", "Khalil"),
]
BUILDS = ["متوسط البنية", "نحيف", "رياضي البنية", "ممتلئ قليلاً", "طويل ونحيف", "قصير وقوي البنية"]
WARDROBE_MALE = [
    "قميص كحلي وبنطلون بيج", "تي شيرت رمادي وجاكيت جينز", "قميص أبيض مفتوح وبنطلون أسود",
    "قميص كاروهات وبنطلون شينو", "تي شيرت أسود وجاكيت بومبر", "قميص بيج وبنطلون بني",
    "هودي رمادي وبنطلون رياضي", "قميص أخضر زيتي وبنطلون أسود", "جاكيت جلد بني وتي شيرت أبيض",
    "قميص أبيض وبنطلون كحلي", "بولو أسود وبنطلون رمادي", "جاكيت كحلي وتي شيرت أبيض",
]
WARDROBE_FEMALE = [
    "بلوزة بنفسجية وجاكيت خفيف", "بلوزة بيضاء وتنورة زيتي", "بلوزة كحلي وبنطلون أبيض",
    "قميص بني فاتح وبنطلون أسود", "بلوزة وردية وجاكيت بيج", "تي شيرت أبيض وتنورة جينز",
    "بلوزة زيتي وبنطلون بيج", "جاكيت كحلي وبلوزة بيضاء", "قميص مخطط وبنطلون رمادي",
    "بلوزة سوداء وتنورة كاروهات", "بلوزة سماوي وبنطلون كحلي", "جاكيت بيج وتي شيرت أبيض",
]
AGE_RANGE = {
    "reviewer": (26, 42), "expert": (32, 55), "blunt": (28, 48), "casual": (19, 30),
    "comparer": (25, 40), "tester": (22, 38), "tech": (27, 45), "advisor": (30, 52),
    "creator": (21, 34), "critic": (33, 58),
}


def pick_name(n, used):
    """Deterministic, unique person name for index n."""
    firsts = MALE_FIRST + FEMALE_FIRST
    for k in range(len(firsts) * len(SURNAMES)):
        i = (n * 7 + k) % len(firsts)
        j = (n * 3 + k // len(firsts) + k) % len(SURNAMES)
        first, first_en = firsts[i]
        last, last_en = SURNAMES[j]
        full = "%s %s" % (first, last)
        if full not in used:
            used.add(full)
            gender = "male" if i < len(MALE_FIRST) else "female"
            return {"ar": full, "en": "%s %s" % (first_en, last_en)}, gender
    raise SystemExit("ran out of unique names")


def build_character(arch, n, used):
    aid, aar = arch
    name, gender = pick_name(sum(ord(ch) for ch in aid) + n * 13, used)
    lo, hi = AGE_RANGE.get(aid, (24, 45))
    age = lo + ((n * 5 + len(aid)) % (hi - lo + 1))
    return {
        "id": "char_%s_%02d" % (aid, n),
        "version": 1,
        "name": name,
        "archetype": aid,
        "status": "defined",
        "profile": {
            "age": age,
            "gender": gender,
            "build": BUILDS[(n + len(aid)) % len(BUILDS)],
            "wardrobe": (WARDROBE_MALE if gender == "male" else WARDROBE_FEMALE)[
                (n * 3 + len(aid)) % len(WARDROBE_MALE)],
        },
        "voice": {"kind": "tts" if n % 2 else "recorded", "lang": "ar-EG",
                  "voice_id": "ar-EG-%s-%s-%02d" % (gender, aid, n), "speed": 1.0},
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
            templates += [build_situation_template(c, sit, a)
                          for sit in SITUATIONS for a in DIALOGUE_ANGLES]
        else:
            templates += [build_template(c, a) for a in ANGLES]
    templates += [build_reaction_template(c, a) for c in CATEGORIES if c[0] != "dialogue"
                  for a in REACTION_ANGLES]
    used = set()
    characters = [build_character(a, n, used) for a in ARCHETYPES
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
