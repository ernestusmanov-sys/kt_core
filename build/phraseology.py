"""
Модуль 3 ядра — фразеология и устойчивые словосочетания (ТЗ «Цифровое ядро КТ», раздел 4).

Источник: база Лугъата (только чтение) — таблицы phraseology (фразеологический словарь Сейрана оджа, статьи
КТ→РУ и РУ→КТ) и collocations (его же словарь речевых единиц / устойчивых сочетаний, 2017). У статей РУ→КТ в
базе Лугъата поля перевёрнуты (crimean_tatar = русский текст) — здесь приводится к kt/ru.

Каждая запись дополняется: леммы КТ-части (анализатор ct_morph), сколько предложений корпуса содержат все
леммы выражения, и самый короткий такой пример из корпуса (проверять глазами: совпадение лемм ≠ выражение).

  python build/phraseology.py   →  phraseology/phraseology.tsv, phraseology/phraseology.jsonl, phraseology/STATS.md
"""
import collections
import json
import os
import re
import sqlite3
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
LUGAT_DB = "D:/Claude/ВАЙБ/lugat_restored_backup/data/dictionary.db"
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.analyzer import analyze  # noqa: E402
from ct_morph.corpus_choice import CACHE  # noqa: E402

import pickle  # noqa: E402

idx = pickle.load(open(CACHE, "rb"))   # свой локальный кэш ct_morph (corpus_choice.py его строит), не чужой файл
LEMMA, OFFS = idx["lemma"], idx["offsets"]
SENT = open(os.path.join(MORPH, "data", "sentences.txt"), "rb")
FUNC = {"бир", "ве", "де", "да", "я", "ки", "иле", "ичюн", "киби", "о", "бу", "шу", "эм", "амма", "лякин", "не",
        "эмек", "олмакъ", "этмек", "мен", "сен", "биз", "сиз", "олар", "кенди", "озь", "чокъ", "пек", "даа"}


def sentence(i):
    SENT.seek(OFFS[i])
    return SENT.readline().decode("utf-8", "replace").strip()


def first_variant(kt):
    """«тилини йибере бере (йибере берди)» → «тилини йибере бере»; «шахсий яшайыш(лар)ына бурун (я да бурнуны) …»
    → без скобок. Пояснения в скобках и варианты «я да» отбрасываются для поиска (в записи остаются)."""
    s = re.sub(r"\([^)]*\)", " ", kt)
    s = re.split(r"[;]|\bя да\b|\bа\)|\bб\)", s)[0]
    return re.sub(r"\s+", " ", s.replace("(", " ").replace(")", " ")).strip(" ,.–-")


lemma_cache = {}


def lemmas(text):
    out = []
    for w in re.findall(r"[а-яёъьА-ЯЁ]+(?:-[а-яёъь]+)?", text.lower()):
        if w not in lemma_cache:
            a = analyze(w)[0]
            lemma_cache[w] = a.lemma or ""
        if lemma_cache[w] and lemma_cache[w] not in FUNC:
            out.append(lemma_cache[w])
    return out


# строки словарей в корпусе: «зиль тутмакъ – в унисон» — словарное тире или русские служебные слова
DICT_LINE = re.compile(r" – |;|\b(в|и|на|что|с|по|как|или|от|для|к|у|из|за|это)\b", re.I)


def stems(key):
    """Основы слов выражения для проверки порядка: первые 4 буквы (у коротких — слово целиком), без служебных."""
    ws = [w for w in re.findall(r"[а-яёъь]+", key.lower()) if w not in FUNC]
    return [w[:max(4, len(w) - 2)] if len(w) > 4 else w for w in ws]


def near_in_order(sent, st):
    """Основы идут по порядку, между соседними не больше 2 слов (сувукъ къоллу, агъзы сютке пишкен)."""
    toks = re.findall(r"[а-яёъь]+", sent.lower())
    for start in range(len(toks)):
        if not toks[start].startswith(st[0]):
            continue
        pos, ok = start, True
        for s_ in st[1:]:
            nxt = next((j for j in range(pos + 1, min(pos + 4, len(toks))) if toks[j].startswith(s_)), None)
            if nxt is None:
                ok = False
                break
            pos = nxt
        if ok:
            return True
    return False


def attest(lems, key):
    """Сколько предложений корпуса (от 5 слов — не словарные строки) содержат выражение: все леммы + основы по
    порядку рядом; пример — самое короткое такое предложение. Проверяется не больше 3000 кандидатов."""
    if not lems or any(l not in LEMMA for l in lems):
        return 0, ""
    ids = LEMMA[lems[0]]
    for l in lems[1:]:
        ids = np.intersect1d(ids, LEMMA[l], assume_unique=True)
        if not len(ids):
            return 0, ""
    st = stems(key) or [key.lower()[:4]]
    single = len(re.findall(r"[а-яёъь]+", key.lower())) == 1
    good = []
    for i in ids[:3000]:
        sn = sentence(int(i))
        if len(sn.split()) < 5 or DICT_LINE.search(sn):
            continue
        if (key.lower() in sn.lower()) if single or len(st) < 2 else near_in_order(sn, st):
            good.append(sn)
    return len(good), (min(good, key=len)[:300] if good else "")


db = sqlite3.connect(f"file:{LUGAT_DB}?mode=ro", uri=True)
rows = []
for table, kind, src in (("phraseology", "фразеологизм", "Сейран Усеинов, фразеологический словарь (через Лугъат)"),
                         ("collocations", "словосочетание", "Сейран Усеинов, речевые единицы, 2017 (через Лугъат)")):
    for rid, ct, ru, defin, ex, cat, ver, lang in db.execute(
            f"select id, crimean_tatar, russian, definition, example, category, is_verified, entry_lang from {table}"):
        kt, rus = (ru, ct) if lang == "ru" else (ct, ru)     # у РУ→КТ поля в Лугъате перевёрнуты
        rows.append({"id": f"{table[:4]}:{rid}", "type": kind, "kt": kt.strip(), "ru": rus.strip(),
                     "direction": "ru→kt" if lang == "ru" else "kt→ru", "definition": defin or "",
                     "example": ex or "", "source": src, "source_level": 1,
                     "status": "проверено (источник)" if ver else "черновик"})

n = 0
for r in rows:
    key = first_variant(r["kt"])
    lem = lemmas(key)
    cnt, ex = attest(lem, key) if len(lem) >= 1 else (0, "")
    r.update(key=key, lemmas=" ".join(lem), corpus_hits=cnt, corpus_example=ex)
    n += 1
    if n % 2000 == 0:
        print("…", n, flush=True)

os.makedirs(os.path.join(ROOT, "phraseology"), exist_ok=True)
cols = ["id", "type", "direction", "kt", "ru", "definition", "example", "key", "lemmas", "corpus_hits",
        "corpus_example", "source", "source_level", "status"]
with open(os.path.join(ROOT, "phraseology", "phraseology.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\t".join(cols) + "\n")
    for r in rows:
        f.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in cols) + "\n")
with open(os.path.join(ROOT, "phraseology", "phraseology.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps({c: r[c] for c in cols}, ensure_ascii=False) + "\n")

by = collections.Counter((r["type"], r["direction"]) for r in rows)
att = collections.Counter((r["type"], r["corpus_hits"] > 0) for r in rows)
uniq = len({(r["type"], r["key"].lower()) for r in rows})
with open(os.path.join(ROOT, "phraseology", "STATS.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# Фразеология и устойчивые сочетания — сводка\n\n| Тип | Направление статьи | Записей |\n|---|---|---:|\n")
    for (t, d), c in sorted(by.items()):
        f.write(f"| {t} | {d} | {c} |\n")
    f.write(f"\nУникальных КТ-выражений (по первому варианту): {uniq}\n\n")
    f.write("| Тип | Есть в корпусе (предложение от 5 слов, слова выражения по порядку рядом) | Нет |\n|---|---:|---:|\n")
    for t in ("фразеологизм", "словосочетание"):
        f.write(f"| {t} | {att[(t, True)]} | {att[(t, False)]} |\n")
print(dict(by), "уникальных", uniq, dict(att))
