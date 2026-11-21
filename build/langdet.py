"""
Определитель языка короткой строки: крымскотатарский / русский / украинский (кириллица).

Нужен там, где источник путает поля (в базе Лугъата у части статей РУ→КТ поле crimean_tatar содержит русский
текст, у части — нет). Каждое слово сравнивается по частоте в КТ-корпусе ct_morph и в русской половине
параллельных пар ct_mt; украинский узнаётся по буквам і/ї/є/ґ.

    from langdet import lang_of
    lang_of("авлакъ тутмакъ") -> "kt";  lang_of("держать на расстоянии") -> "ru"

Словари частот кэшируются в build/.langdet_cache.json (пересоздать — удалить файл).
"""
import collections
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".langdet_cache.json")
KT_SENT = os.environ.get("KT_SENTENCES", "D:/Claude/ct_morph/data/sentences.txt")
PAIRS = "D:/Claude/ct_mt/data/pairs_v2.tsv"
WORD = re.compile(r"[а-яёъьіїєґ]+")
UK = re.compile(r"[іїєґ]")
KT_MARK = re.compile(r"къ|гъ|нъ")      # в русском не бывает


def _build():
    kt, ru = collections.Counter(), collections.Counter()
    with open(KT_SENT, encoding="utf-8", errors="replace") as f:
        for line in f:
            kt.update(WORD.findall(line.lower()))
    with open(PAIRS, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            ru.update(WORD.findall(r["ru"].lower()))
    nkt, nru = sum(kt.values()), sum(ru.values())
    return {"kt": dict(kt), "ru": dict(ru), "nkt": nkt, "nru": nru}


_D = None


def _data():
    global _D
    if _D is None:
        if os.path.exists(CACHE):
            with open(CACHE, encoding="utf-8") as f:
                _D = json.load(f)
        else:
            _D = _build()
            with open(CACHE, "w", encoding="utf-8") as f:
                json.dump(_D, f, ensure_ascii=False)
    return _D


LAT_I = re.compile(r"(?<=[а-яёъь])i|i(?=[а-яёъь])|\bi\b")   # «вiдомо», «пiд», союз «i» — латинская i в украинском
UK_WORDS = {"нехай", "мабуть", "що", "щоб", "якщо", "тримати", "чути", "знає", "вiдає"}
# пояснения в скобках и примеры после «напр.»/«ср.» — часто на другом языке («обида (напр., джан агъыртысы япмакъ)»)
ASIDE = re.compile(r"\([^()]*\)|\b(?:напр|ср)\..*$")
UK_INF = re.compile(r"(?:а|я|и|у)ти$")
MIN_COUNT = 3    # слово, встреченное реже, не голосует: в русской половине пар попадаются КТ-примеры из словарей


def scores(text):
    """(голоса КТ, голоса РУ, слов украинских) по словам строки."""
    d = _data()
    vk = vr = uk = 0
    t = ASIDE.sub(" ", text.lower().replace("\xad", ""))
    if not WORD.search(t):          # строка целиком в скобках — тогда уж по ней
        t = text.lower().replace("\xad", "")
    for w in WORD.findall(LAT_I.sub("і", t)):
        if UK.search(w) or w in UK_WORDS:
            uk += 1
            continue
        if KT_MARK.search(w):
            vk += 1
            continue
        ck, cr = d["kt"].get(w, 0), d["ru"].get(w, 0)
        if ck < MIN_COUNT and cr < MIN_COUNT and len(w) > 5 and UK_INF.search(w):
            uk += 1             # «перебирати»: украинский инфинитив, в КТ-корпусе не встречается
            continue
        fk = ck / d["nkt"] if ck >= MIN_COUNT else 0
        fr = cr / d["nru"] if cr >= MIN_COUNT else 0
        if fk == fr == 0:
            continue
        if fk > 3 * fr:
            vk += 1
        elif fr > 3 * fk:
            vr += 1
    return vk, vr, uk


def lang_of(text):
    vk, vr, uk = scores(text)
    if uk and uk >= max(vk, vr):
        return "uk"
    if vk > vr:
        return "kt"
    if vr > vk:
        return "ru"
    return "?"
