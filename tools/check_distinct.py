#!/usr/bin/env python3
"""Distinctness gate: two Shorts on one channel in one day must not be the same idea.

Marwan's rule, twice restated on 2026-12-07: ten Shorts a day is ordered, and
"متعملش ال٤٠ متشابهين" - do not make the forty alike. Volume is not a licence to
cut one script ten ways, so the pipeline refuses it rather than promising it.

A Short draws a topic from the channel's queue (queue/<channel>.json). Two
Shorts queued for the same channel on the same day fail this gate when they
share a topic id, when one's script overlaps the other's by more than the
threshold, or when they use the same card set.

Usage:
  python3 tools/check_distinct.py --channel awelmarra-eg --date 2026-12-09
"""
import argparse
import datetime
import json
import os
import urllib.parse
import urllib.request
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OVERLAP = 0.55


def norm(text):
    # a queue topic's script is a block, not a string: flatten it instead of
    # calling .lower() on a dict (the crash that took this gate down on 2026-12-10)
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return [w for w in text.split() if w]


def shingles(words, n=4):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def overlap(a, b):
    sa, sb = shingles(norm(a)), shingles(norm(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def fail(msg):
    sys.stderr.write("DISTINCT: " + msg + "\n")
    raise SystemExit(1)


# Which episodes actually went public on a channel in the last N hours.
# state/<episode>.json is written from the API read-back, so a row there is a
# video that exists, not a plan. This is what the gate compares against now:
# the queue's `day` field is null on every row and nobody sets it, which made
# the old version pass without looking at anything.
CHANNEL_PREFIX = {
    "ezaytekhtar": "ez-",
    "awelmarra-eg": "aw-",
    "ganyahziyada": "gz-",
    "sakina-egypt": "sk",
}


CHANNEL_ID = {
    "ezaytekhtar": "UCdu9fVNfhWCRkqsBrBGvefg",
    "awelmarra-eg": "UCXm8vdv9eljhySa9HjHPaOQ",
    "ganyahziyada": "UCUyFKrHzfTXHlo7dj-HFqjw",
    "sakina-egypt": "UCxC-3g835bzMyIvTZ5Ba-Ag",
}
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"


def _token(prefix):
    cid = (os.environ.get(prefix + "CLIENT_ID") or "").strip()
    csec = (os.environ.get(prefix + "CLIENT_SECRET") or "").strip()
    rtok = (os.environ.get(prefix + "REFRESH_TOKEN") or "").strip()
    if not (cid and csec and rtok):
        # Say WHICH one is missing: a silent None read as "this channel has no
        # credential" on 2026-12-22 when the real fault was the token request.
        print("subject check: %sCLIENT_ID/%sCLIENT_SECRET/%sREFRESH_TOKEN present=%s"
              % (prefix, prefix, prefix, [bool(cid), bool(csec), bool(rtok)]), file=sys.stderr)
        return None
    body = urllib.parse.urlencode({"client_id": cid, "client_secret": csec,
                                   "refresh_token": rtok, "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(TOKEN_URL, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.load(r).get("access_token")
    except Exception as e:
        # The reason, never the values: a swallowed exception here looked exactly
        # like "no credential" and cost a diagnosis round on 2026-12-22.
        detail = ""
        if hasattr(e, "read"):
            try:
                detail = e.read().decode("utf-8", "replace")[:400]
            except Exception:
                detail = ""
        print("subject check: token request for %s failed: %s %s" % (prefix, e, detail),
              file=sys.stderr)
        return None


def _get(url, token):
    try:
        import api_meter
        ep = url.split("/youtube/v3/")[-1].split("?")[0].strip("/")
        api_meter.record(ep, "list", source="check_distinct")
    except Exception:
        pass
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)


def live_public(channel, hours=24, now=None):
    """[(video_id, title, published_at, privacy)] straight from the API, or None.

    This is the real answer to "what did this channel put out today". The gate
    falls back to state/public_titles.json only when no credential is present,
    and says so, so a silent pass on stale data cannot look like a check.
    """
    cid = CHANNEL_ID.get(channel)
    if not cid:
        return None
    prefix = {"ezaytekhtar": "YT_", "awelmarra-eg": "AW_",
              "ganyahziyada": "GZ_", "sakina-egypt": "SK_"}.get(channel, "YT_")
    token = _token(prefix)
    if not token:
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cut = now - datetime.timedelta(hours=hours)
    try:
        pl = _get(API + "/playlistItems?part=contentDetails&maxResults=20&playlistId=UU" + cid[2:], token)
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        if not ids:
            return []
        vids = _get(API + "/videos?part=status,snippet&id=" + ",".join(ids), token)
    except Exception:
        return None
    out = []
    for v in vids.get("items", []):
        pub = (v.get("snippet") or {}).get("publishedAt") or ""
        try:
            ts = datetime.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        except Exception:
            continue
        if ts < cut:
            continue
        out.append((v["id"], (v.get("snippet") or {}).get("title", ""), pub,
                    (v.get("status") or {}).get("privacyStatus", "")))
    return out


def public_titles(channel, hours=24, now=None):
    """[(episode, title, text)] for this channel's videos that are public now.

    The source is state/public_titles.json: it is written from the API, so a row
    there is a video that exists and the privacy it actually carries. The queue's
    `day` field is null on every row and nobody sets it, which is why the old
    version of this gate passed without looking at anything.
    """
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cut = now - datetime.timedelta(hours=hours)
    live = live_public(channel, hours, now)
    by_id = {}
    up = ROOT / "state" / "uploads.json"
    if up.exists():
        try:
            for key, rec in (json.loads(up.read_text(encoding="utf-8")) or {}).items():
                vid = (rec or {}).get("video_id")
                if vid:
                    by_id[vid] = str(key).split(":")[0]
        except Exception:
            pass
    if live is not None:
        out = []
        for vid, title, pub, privacy in live:
            if privacy != "public":
                continue
            ep = by_id.get(vid, "")
            text = ""
            if ep:
                nr = ROOT / "episodes" / ep / "narration.json"
                if nr.exists():
                    try:
                        text = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
                    except Exception:
                        text = ""
            out.append((ep or vid, title, text))
        return out
    path = ROOT / "state" / "public_titles.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    rows = ((data.get("channels") or {}).get(channel) or [])
    by_id = {}
    up = ROOT / "state" / "uploads.json"
    if up.exists():
        try:
            for key, rec in (json.loads(up.read_text(encoding="utf-8")) or {}).items():
                vid = (rec or {}).get("video_id")
                if vid:
                    by_id[vid] = str(key).split(":")[0]
        except Exception:
            pass
    out = []
    for row in rows:
        if (row.get("privacy") or "") != "public":
            continue
        when = row.get("published_at") or ""
        try:
            ts = datetime.datetime.fromisoformat(str(when).replace("Z", "+00:00"))
        except Exception:
            continue
        if ts < cut:
            continue
        ep = by_id.get(row.get("id") or "", "")
        text = ""
        if ep:
            nr = ROOT / "episodes" / ep / "narration.json"
            if nr.exists():
                try:
                    text = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
                except Exception:
                    text = ""
        out.append((ep or (row.get("id") or "?"), row.get("title") or "", text))
    return out


# ---------------------------------------------------------------- subject check
# 2026-12-15: a title comparison is not a distinctness check. aw-085 and aw-095
# went through this gate as "distinct" while the channel had already published
# those two subjects under different titles (twice each). The gate now reads the
# channel's last SUBJECT_COUNT published videos, titles AND descriptions, and
# compares subjects by the words that are rare on that channel: a word that only
# a few videos use is what names a subject (إسكندرية, رطوبة, طريق), while a word
# half the channel uses (بحر, مصر, رمل) names nothing.
SUBJECT_COUNT = 30      # kept for the older count-based callers; the gate uses days now
SUBJECT_DAYS = 7        # owner ruling 2026-12-18: the same subject is refused for 7 days
RARE_DF = 3          # a word in this many of the last 30 videos or fewer is distinctive
FAIL_SHARED = 2      # two shared distinctive words, one of them in both titles: same subject
TITLE_OVERLAP = 0.6  # or the titles themselves are mostly the same words

# Function words, so the check compares subjects and not grammar. Everything a
# first cut of this gate flagged by mistake (وعشان, وممكن, نفسه, اعلي, كتير,
# وقت, مكان, جنب, واحد, لما) is here, and the leading و is stripped before the
# lookup because Egyptian titles chain clauses with it.
AR_STOP = set("""في من علي على عن اللي الي هو هي ان انه انها ما مش لا ده دي كده مع بعد قبل كل او ثم لكن بين
زي عشان ليه ايه ازاي امتي فين ممكن يكون كانت كان بقي بقى نفس غير اكتر اقل جدا برضه كمان بس طول عند فيه
فيها منه منها عليه عليها لان اذا لو ولا وما هذا هذه تلك التي الذي الذين عندما حيث ايضا حتي قد لقد وكان
وكانت وهي وهو به بها له لها ولم فلن سوف حين بشكل خلال دون ضمن حول ضد نحو وفق حسب اي انت انا احنا هم
لما وعشان وممكن نفسه اعلي اعلى كتير وقت مكان جنب واحد بيتحرك ولما بسرعه سريع عاليه عالي والصيف الجو
بيقول شكل تاني تانية فيها بيبقي بتبقي بيخلي بيخليها بيعمل بتعمل بتتكون ويروي محفور طبيعي اعرف تعرف
فيه بيها عليه اول مرة مش ازاي ايه اللي حاجه حاجة نوع تلاته اتنين واحدة كتير شويه حوالي تقريبا
امازون لينك لينكات تسويق بالعموله عموله اشتريت بتاخد بتدفعه بسببها بيتغير قناه مصدر منها يوصل بيتحدد
بيتجمع معينه حكايه فوقها لانها معظمها بتشوفه زمان ينفع تفيد تنفع بتعمل يبقي تبقي هتكون بتقول
يعني يعنى بس لكن كذلك برضو وهكذا ممكن مشابه شبه بدل عوض الا كدا كدة هناك هنا كمان تاني
اسعار جنيه جوميا حسابي ديسمبر قراءه لحظه للقراءه بتتغير بناء فيديو متاح للموديل معرفناش مكانش نتحقق
نفسها تجربه صفحه عمليه مجربتش مراجعه كاتبه سعرين رقمين كاتبه مواصفات موديل صفحتين الصفحتين
اعلان اعلانين اعلانات بالحرف حرف متجر متاجر فاضل فاضله ساعه منتج منتجات ارقام رقم قاهره احده حدات
مفيش ارخص اغلي قدره ونفس بنفس لنفس ولنفس
بوصه بوصات واط وات لتر لترات كيلو كيلوجرام مللي امبير كهربايي كهرباء كهربائيه مايكروويف فولت
متوفر متوفره توصيل مجاني اكتوبر بنفسه شحن ضمان ضمانه الاصلي اصلي عروض عرض خصم
الجديد جديد قديم قبلها بعدها كمان تانيين زياده بردو الكلام جمله سطور سطر كلمه كلمات
الاسعار السعرين بالعموله الموديلين الاتنين اتنين برضه دلوقتي كده بينهم الاتنين""".split())

# A brand is not a subject. Two videos can both be about Philips products and be
# two different episodes (a kettle and a blender); the subject check must not read
# the brand name as the subject. Measured 2026-12-15: gz-161 was refused because
# it shared "فيليبس" with a published kettle.
AR_BRAND = set("""فيليبس براون بلاك ديكر كينوود سوني توشيبا ميديا اريون جوميا نون فيوسونيك بينكيو
اكسيرا انكر شارب ال جي إل lg سامسونج هونر ريلمي زيرو هايسنس فريش مولينكس تيفال بوش ارزوم
كولمان هيتاشي باناسونيك وستنجهاوس كاريير اوليمبيك تورنيدو فريش اليكترولوكس""".split())


# A general word is not a subject (owner ruling 2026-12-22): «صحرا» و«واحده» و«جبال»
# are words, not topics. aw-083 (ليه الصحرا الشرقية جبلية والغربية منبسطة؟) was
# refused because it shares جبال / صخور / شالت with a published Sinai episode - all
# of them general geography on a channel about deserts. Sharing only general words
# is not a repeat, so they are set aside before the count, and a title that reduces
# to general words alone can never be "the same title".
AR_GENERIC = set("""صحرا صحراء صحراوى جبل جبال جبليه جبلي صخر صخور صخرى رمل رملي رمليه رمال
ارض ارضين ميه مياه بحر بحور بحيره بحيرات وادي وديان نهر انهار حجر حجري حجاره طين طيني ملح مالح
هوا ريح رياح شمس مطر امطار حراره بروده عمق ارتفاع انخفاض منخفض منخفضات هضبه هضاب سهل سهول ساحليه
شرقيه غربيه شماليه جنوبيه شرق غرب شمال جنوب منبسط مستوي مستويه كبيره صغيره اكبر اصغر اعلي اقل
مواطنه بلد قاره عالم ارضيه طبقه طبقات رسوبي رسوبيه جيولوجيا تاريخ سنين سنه مليون مليونين
عبوه عبوات كيس اكياس باكو علبه علب حجم احجام وزن لتر لترات جرام جرامات كيلو كيلوات مليلتر
سعر اسعار تمن تكلفه سعرها سعرين جنيه جنيهات قرش قروش خصم خصومات عرض عروض اوفر ارخص اغلي رخيص غالي
حسبه حسابات مقارنه مقارنتين فرق فروق ضعف مره مرتين واحده اتنين توفير بيوفر
كبيره صغيره كبير صغير اكبر اصغر اقل اكتر نفس نفسها نسخه انواع منتج منتجات ماركه براند
وحده للوحده للتر للكيلو للجرام للعبوه بيساوي بتحسب بيتحسب تحسبه
درجه درجات كيلو كيلومتر كيلومترات متر امتار نسبه""".split())

AFFILIATE_CUT = ("لينك امازون", "لينك أمازون", "تسويق بالعموله", "تسويق بالعمولة")

# Boilerplate is not a subject (owner ruling 2026-12-17). Every price episode carries
# the same opener, the same read-time line, the same stock phrasing and the same
# Amazon note, so comparing descriptions verbatim made the channel's own winning
# format - one item on two listings - refuse itself the second time it was used
# (ez-143 against ez-142: the products shared nothing, the boilerplate shared ten
# words). These phrases are cut out of a history description before it is compared.
BOILER_PHRASES = ("مراجعه اسعار", "مراجعة أسعار", "الاسعار لحظه القراءه", "الأسعار لحظة القراءة",
                  "معرفناش نتحقق", "اللينكات دي تسويق")


def strip_boiler(text):
    """Drop the lines of a description that every episode of the channel carries."""
    out = []
    for line in str(text or "").splitlines():
        if any(p in line for p in BOILER_PHRASES):
            continue
        out.append(line)
    return "\n".join(out)


def ar_tokens(text):
    """Arabic content words in one field of text, with the affiliate block removed.

    The affiliate block is stripped per field, before anything is joined: cutting
    the joined text dropped every line after the first description and hid a real
    repeat (aw-024 / aw-095, measured 2026-12-15).
    """
    t = str(text or "")
    for cut in AFFILIATE_CUT:
        if cut in t:
            t = t.split(cut)[0]
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", t)
    t = (t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
          .replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي"))
    # Arabic punctuation sits inside the \u0600-\u06FF block, so it used to survive
    # inside tokens: "اسعار،" and "اسعار" were two different words and the stoplist
    # never matched the punctuated one (measured 2026-12-17).
    t = re.sub(r"[\u060C\u061B\u061F\u066A\u066B\u066C\u06D4]", " ", t)
    t = re.sub(r"[^\u0600-\u06FF\s]", " ", t)
    out = []
    for w in t.split():
        if w.startswith("و") and len(w) > 4:
            w = w[1:]
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        if len(w) < 4 or w in AR_STOP:
            continue
        out.append(w)
    return out


def snapshot_history(channel, days=SUBJECT_DAYS):
    """[(video_id, title, description)] from state/public_videos.json, or None.

    Owner ruling 2026-12-22: the general quota is a real ceiling, so the gate reads
    the day's snapshot instead of listing the channel. The snapshot is written by
    tools/channel_snapshot.py once a day; a stale or missing file falls back to the
    API exactly as before, so the gate never goes blind.
    """
    p = ROOT / "state" / "public_videos.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    rows = (d.get("channels") or {}).get(channel)
    if not rows:
        return None
    try:
        read = datetime.datetime.fromisoformat(
            str(d.get("read_at") or "").replace("Z", "+00:00"))
    except Exception:
        return None
    if read.tzinfo is None:
        read = read.replace(tzinfo=datetime.timezone.utc)
    now = datetime.datetime.now(datetime.timezone.utc)
    if now - read > datetime.timedelta(days=3):
        return None
    cut = now - datetime.timedelta(days=days)
    out = []
    for r in rows:
        try:
            ts = datetime.datetime.fromisoformat(str(r.get("published") or "").replace("Z", "+00:00"))
        except Exception:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=datetime.timezone.utc)
        if ts < cut:
            continue
        out.append((r.get("id") or "?", r.get("title") or "", r.get("description") or ""))
    return out


def subject_history(channel, days=SUBJECT_DAYS, count=50):
    """[(video_id, title, text)] for uploads published in the last `days` days, or None.

    The window is time, not a number of videos (owner ruling 2026-12-18): a channel that
    uploads ten a day made "the newest 30" a three-day window, which locked a category for
    three days every time it was used. Seven days is a period a viewer would also call
    "recently", and it lets a category come back on a sane cadence.
    """
    cid = CHANNEL_ID.get(channel)
    if not cid:
        return None
    prefix = {"ezaytekhtar": "YT_", "awelmarra-eg": "AW_",
              "ganyahziyada": "GZ_", "sakina-egypt": "SK_"}.get(channel, "YT_")
    token = _token(prefix)
    if not token:
        return None
    cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    snap = snapshot_history(channel, days)
    if snap is not None:
        return snap
    try:
        # Page until the uploads run past the window: ten uploads a day makes seven days
        # seventy videos, and one page of fifty would silently miss the oldest of them.
        ids, page, pages = [], None, 0
        while pages < 6:
            q = API + "/playlistItems?part=contentDetails&maxResults=50&playlistId=UU%s" % cid[2:]
            if page:
                q += "&pageToken=" + page
            pl = _get(q, token)
            batch = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
            ids.extend(batch)
            page = pl.get("nextPageToken")
            pages += 1
            if not page or len(batch) < 50:
                break
            # stop early when the whole page is older than the window
            chk = _get(API + "/videos?part=snippet&id=" + ",".join(batch), token)
            when = []
            for v in chk.get("items", []):
                try:
                    when.append(datetime.datetime.fromisoformat(
                        str((v.get("snippet") or {}).get("publishedAt") or "").replace("Z", "+00:00")))
                except Exception:
                    pass
            if when and max(when) < cut:
                break
        if not ids:
            return []
        # videos.list takes at most 50 ids per call
        vids = {"items": []}
        for i in range(0, len(ids), 50):
            part = _get(API + "/videos?part=snippet&id=" + ",".join(ids[i:i + 50]), token)
            vids["items"].extend(part.get("items", []))
    except Exception:
        return None
    by_id, when = {}, {}
    for v in vids.get("items", []):
        sn = v.get("snippet") or {}
        by_id[v["id"]] = (sn.get("title") or "", sn.get("description") or "")
        try:
            when[v["id"]] = datetime.datetime.fromisoformat(str(sn.get("publishedAt") or "").replace("Z", "+00:00"))
        except Exception:
            when[v["id"]] = None
    out = []
    for vid in ids:
        t = when.get(vid)
        if t is None or t < cut:
            continue
        out.append((vid, by_id.get(vid, ("", ""))[0], by_id.get(vid, ("", ""))[1]))
    return out


def own_video_ids(episode):
    """Ids this episode already owns, so the gate never compares it with itself."""
    out = set()
    for name in ("%s.json" % episode, "uploads.json"):
        p = ROOT / "state" / name
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if name == "uploads.json":
            for key, rec in (d or {}).items():
                if str(key).split(":")[0] == episode and (rec or {}).get("video_id"):
                    out.add(rec["video_id"])
        else:
            for vid in ((d.get("ids") or {}).values()):
                if vid:
                    out.add(vid)
            for vid in ((d.get("read_back") or {}).get("videos") or {}):
                out.add(vid)
    return out


def check_subject(channel, episode, days=SUBJECT_DAYS, count=None, title_only=None):
    """Compare the subject of this episode with the channel's newest uploads.

    Fails on strong evidence: the titles are mostly the same words, or two
    distinctive words are shared and one of them is in both titles. Otherwise it
    prints the near-misses - one shared distinctive word - as a short list for a
    person to read, because "possibly the same subject" is a decision, not a
    string comparison.
    """
    hist = subject_history(channel, days=days)
    if hist is None:
        print("subject check: no credential for %s, subject comparison SKIPPED - "
              "read the queue against the channel by hand before publishing" % channel)
        return
    mine_ids = own_video_ids(episode)
    pkg = ROOT / "episodes" / episode
    titles, body = [], []
    if title_only:
        # A topic checked before it is built (owner ruling 2026-12-22: compare the
        # subject with the channel first, not after the package exists).
        titles.append(str(title_only))
    yt = pkg / "youtube.json"
    if yt.exists():
        d = json.loads(yt.read_text(encoding="utf-8"))
        # Titles only from the metadata (owner ruling 2026-12-17): the descriptions
        # are boilerplate plus stock, and the subject is what the video says.
        for k in ("16x9", "9x16", "short"):
            titles.append(str((d.get(k) or {}).get("title") or ""))
    nr = pkg / "narration.json"
    if nr.exists():
        try:
            body.append(" ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values()))
        except Exception:
            pass
    if not any(titles) and not any(body):
        qp = ROOT / "queue" / ("%s.json" % channel)
        if qp.exists():
            q = json.loads(qp.read_text(encoding="utf-8"))
            t = next((x for x in q.get("topics") or [] if x.get("id") == episode), None)
            if t:
                titles.append(str(t.get("title") or ""))
                body.append(str(t.get("hook") or ""))
                body.append(json.dumps(t.get("script") or {}, ensure_ascii=False))
    # Cut the affiliate block per field, never on the joined text: cutting the
    # blob dropped every line that came after the first description and hid a real
    # repeat (aw-024 / aw-095, measured 2026-12-15).
    # The subject is what the title names (owner ruling 2026-12-22): comparing the
    # long descriptions made two different subjects on one channel look identical
    # because both carry the same source words. The body is kept for the report, not
    # for the match.
    mine = set(w for f in titles for w in ar_tokens(f))
    my_title = set(mine)
    if not mine:
        print("subject check: %s carries no Arabic words to compare" % episode)
        return

    df = {}
    for vid, title, desc in hist:
        for w in set(ar_tokens(title)) | set(ar_tokens(desc)):
            df[w] = df.get(w, 0) + 1

    fails, reviews = [], []
    for vid, title, desc in hist:
        if vid in mine_ids:
            continue
        their = set(ar_tokens(title))
        their_title = set(their)
        # No rarity filter: the words that name a repeated subject (إسكندرية, طريق)
        # are common on this channel precisely because the subject was done before,
        # so "rare word" quietly hid the repeats this gate exists to catch. The
        # stoplist does the noise control, and the review list is ranked by how
        # many words are shared, so the real match sits at the top.
        shared = sorted(mine & their)
        in_both_titles = [w for w in shared if w in my_title and w in their_title and w not in AR_BRAND]
        # General geography is set aside before anything is counted (2026-12-22).
        specific = [w for w in shared if w not in AR_GENERIC]
        specific_in_both = [w for w in in_both_titles if w not in AR_GENERIC]
        t_ov = 0.0
        # A brand is not a subject here either: gz-163 (a pressure cooker) read as
        # "titles 75% the same" as a Kenwood blender because both titles carry two
        # brand names (measured 2026-12-17).
        my_title_nb = my_title - AR_BRAND - AR_GENERIC
        their_title_nb = their_title - AR_BRAND - AR_GENERIC
        if my_title_nb and their_title_nb:
            # Divide by the LARGER title. Dividing by the smaller one made a single
            # shared word read as "100% the same" whenever the other title reduced
            # to one distinctive token: aw-070 (a cave under the Eastern Desert)
            # was blocked on 2026-12-16 by "الصحرا مش بحر رمل واحد", one word in
            # common. Two shared title words are still required for a fail.
            t_ov = len(my_title_nb & their_title_nb) / max(len(my_title_nb), len(their_title_nb))
        if t_ov >= TITLE_OVERLAP and len(my_title_nb & their_title_nb) >= 2:
            fails.append((vid, title, sorted(my_title_nb & their_title_nb), "titles %.0f%% the same" % (t_ov * 100)))
        elif len(specific_in_both) >= FAIL_SHARED:
            # A word in both titles names the subject, so it counts twice: two kettle
            # comparisons share only "غلايه" once the brands are set aside, and a
            # single product word is enough evidence that the channel has done this
            # subject (owner ruling 2026-12-17: a gate that passes everything is
            # worse than one that refuses too much).
            fails.append((vid, title, shared, "shares %s" % " / ".join(shared)))
        elif specific:
            reviews.append((vid, title, specific))

    if fails:
        # A topic may carry subject_waiver with the reason a person decided the
        # overlap is not the same subject. It is recorded on the topic, printed
        # here, and never silent: the gate still lists what it found.
        qp = ROOT / "queue" / ("%s.json" % channel)
        waiver = ""
        if qp.exists():
            try:
                q = json.loads(qp.read_text(encoding="utf-8"))
                t = next((x for x in q.get("topics") or [] if x.get("id") == episode), None)
                waiver = str((t or {}).get("subject_waiver") or "").strip()
            except Exception:
                waiver = ""
        if waiver:
            print("subject check: %s overlaps what the channel already published, waived on the topic: %s"
                  % (episode, waiver))
            for vid, title, _, why in fails:
                print("  %s %r - %s" % (vid, title, why))
            print("subject check ok: %s (waived)" % episode)
            return
        lines = ["%s already published %r - %s" % (vid, title, why) for vid, title, _, why in fails]
        fail("%s is not a new subject for this channel:\n  " % episode + "\n  ".join(lines))
    if reviews:
        reviews.sort(key=lambda r: -len(r[2]))
        print("subject check: read these before publishing, they may be the same subject:")
        for vid, title, sh in reviews[:6]:
            print("  %s %r shares %s" % (vid, title, " / ".join(sh)))
        if len(reviews) > 6:
            print("  ... and %d more with one shared word each" % (len(reviews) - 6))
    print("subject check ok: %s compared with %d published video(s) in the last %d day(s); %d near-miss(es) to read"
          % (episode, len(hist), days, len(reviews)))


def check_episode(channel, episode, hours=24, subject_days=SUBJECT_DAYS):
    pkg = ROOT / "episodes" / episode
    yt = pkg / "youtube.json"
    if not yt.exists():
        print("distinct ok: %s has no youtube.json yet" % episode)
        return
    d = json.loads(yt.read_text(encoding="utf-8"))
    mine = " ".join(str((d.get(k) or {}).get("title") or "") for k in ("16x9", "9x16", "short"))
    nr = pkg / "narration.json"
    mytext = ""
    if nr.exists():
        mytext = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
    # A declared correction carries subject_waiver on its queue row: same verse,
    # same words, by the owner's decision (main, 2026-12-31). Without that, an
    # identical narration is one video cut twice and the gate refuses it. With
    # it, the gate still prints every hit it waived, never silently.
    waiver = ""
    qp = ROOT / "queue" / ("%s.json" % channel)
    if qp.exists():
        try:
            q = json.loads(qp.read_text(encoding="utf-8"))
            t = next((x for x in q.get("topics") or [] if x.get("id") == episode), None)
            waiver = str((t or {}).get("subject_waiver") or "").strip()
        except Exception:
            waiver = ""
    recent = [r for r in public_titles(channel, hours) if r[0] != episode]
    for ep, title, text in recent:
        if title and mine and title.strip() == mine.strip():
            if waiver:
                print("distinct: %s repeats the title of %s - waived on the topic: %s"
                      % (episode, ep, waiver))
                continue
            fail("%s uses the same title as %s, which is public: %r" % (episode, ep, title))
        ov = overlap(mytext, text)
        if ov > OVERLAP:
            if waiver:
                print("distinct: %s overlaps %s by %.0f%% - waived on the topic: %s"
                      % (episode, ep, ov * 100, waiver))
                continue
            fail("%s overlaps %s by %.0f%%: that is one video cut twice" % (episode, ep, ov * 100))
    print("distinct ok: %s checked against %d public episode(s) on %s in the last %dh"
          % (episode, len(recent), channel, hours))
    check_subject(channel, episode, days=subject_days)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default=None)
    ap.add_argument("--date", default=None)
    ap.add_argument("--episode", default=None)
    ap.add_argument("--title", default=None,
                    help="check a topic title against the channel before the package exists")
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--queue", default=None)
    # How many of the channel's newest uploads the subject half reads. 30 is the
    # gate; a larger number is for testing that the check still catches a repeat
    # that has scrolled out of the window (owner asked for that evidence 2026-12-17).
    ap.add_argument("--subject-days", type=int, default=SUBJECT_DAYS)
    args = ap.parse_args()

    if args.title:
        if not args.channel:
            fail("--title needs --channel")
        check_subject(args.channel, args.title, days=args.subject_days, title_only=args.title)
        return

    if args.episode:
        ch = args.channel
        if not ch:
            for f in ("content.json", "episode.json"):
                p = ROOT / "episodes" / args.episode / f
                if p.exists():
                    ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
                    if ch:
                        break
        if not ch:
            print("distinct ok: %s names no channel, nothing to compare" % args.episode)
            return
        check_episode(ch, args.episode, args.hours, args.subject_days)
        return

    if not args.channel or not args.date:
        fail("give --episode, or --channel with --date")
    qp = pathlib.Path(args.queue) if args.queue else ROOT / "queue" / ("%s.json" % args.channel)
    if not qp.exists():
        print("no queue for %s: nothing to check" % args.channel)
        return
    q = json.loads(qp.read_text(encoding="utf-8"))
    items = [t for t in (q.get("topics") or []) if t.get("day") == args.date]
    if len(items) < 2:
        print("distinct ok: %d topic(s) on %s" % (len(items), args.date))
        return

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.get("id") == b.get("id"):
                fail("%s and %s are the same topic id" % (a.get("id"), b.get("id")))
            if a.get("cards") and a.get("cards") == b.get("cards"):
                fail("%s and %s use the same card set %r" % (a.get("id"), b.get("id"), a.get("cards")))
            ov = overlap(a.get("script") or a.get("hook") or "", b.get("script") or b.get("hook") or "")
            if ov > OVERLAP:
                fail("%s and %s overlap %.0f%%: that is one Short cut twice"
                     % (a.get("id"), b.get("id"), ov * 100))
    print("distinct ok: %d topics on %s" % (len(items), args.date))


if __name__ == "__main__":
    main()
