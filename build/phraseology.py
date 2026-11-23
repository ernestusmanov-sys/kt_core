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
from phrase_fields import split_fields  # noqa: E402  (build/phrase_fields.py)

import pickle  # noqa: E402

idx = pickle.load(open(CACHE, "rb"))   # свой локальный кэш ct_morph (corpus_choice.py его строит), не чужой файл
LEMMA, OFFS = idx["lemma"], idx["offsets"]
SENT = open(os.path.join(MORPH, "data", "sentences.txt"), "rb")
FUNC = {"бир", "ве", "де", "да", "я", "ки", "иле", "ичюн", "киби", "о", "бу", "шу", "эм", "амма", "лякин", "не",
        "эмек", "олмакъ", "этмек", "мен", "сен", "биз", "сиз", "олар", "кенди", "озь", "чокъ", "пек", "даа"}


def sentence(i):
    SENT.seek(OFFS[i])
    return SENT.readline().decode("utf-8", "replace").strip()


def first_variant(kt, full=True):
    """«тилини йибере бере (йибере берди)» → «тилини йибере бере»; «шахсий яшайыш(лар)ына бурун (я да бурнуны) …»
    → без скобок. Пояснения в скобках и варианты «я да» отбрасываются для поиска (в записи остаются).
    Скобки ВНУТРИ слова — необязательная часть словоформы: раскрываются полностью (адым(лар)дан → адымлардан,
    де(ги)рменине → дегирменине: без скобок вышло бы «дерменине»). full=False — короткая форма (без них): по ней
    ищется пример в корпусе, если полная не нашлась (адым(лар)дан → адымдан)."""
    s = kt
    for _ in range(3):   # фаркъ(лар)(ы)ны — несколько подряд
        s = re.sub(r"(?<=[а-яёъьА-ЯЁ])\(([а-яёъь]+)\)", r"\1" if full else "", s)
    # растянутые буквы (но не кийик-кийик, сес-солукъ): баб-б-бам → бабам, анас-с-ыны → анасыны, гуф-ф → гуф
    s = re.sub(r"([а-яё])(?:-\1+)+-\1", r"\1", s)
    s = re.sub(r"([а-яё])(?:-\1+)+-", r"\1", s)
    s = re.sub(r"([а-яё])(?:-\1+)+(?![а-яёъь])", r"\1", s)
    s = re.sub(r"[»”“!?\d]-[а-яёъь]+", " ", s)         # аффикс к цитате/числу: «…!”-деп», «сиз»-ге», «6-гъа»
    s = re.sub(r"\bве ил\b\.?", " ", s)                 # «ве иляхре» (и т. д.)
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"(?<=[а-яёъь])\)", " ", s)            # оставшаяся непарная «)»: ара(ларын)даки)
    s = re.split(r"[;]|\bя да\b|\bа\)|\bб\)", s)[0]
    return re.sub(r"\s+", " ", s.replace("(", " ").replace(")", " ")).strip(" ,.–-")


lemma_cache = {}


def lemmas(text):
    out = []
    for w in re.findall(r"[а-яёъьА-ЯЁ]+(?:-[а-яёъь]+)?", text.lower()):
        if w not in lemma_cache:
            a = analyze(w)[0]
            lemma_cache[w] = a.lemma or ""
            if not a.lemma and "-" in w:   # парные через дефис (догру-догрудан, ломбыр-ломбыр) — по частям
                parts = [analyze(p)[0].lemma for p in w.split("-")]
                if all(parts):
                    lemma_cache[w] = "-".join(dict.fromkeys(parts))
        lem = lemma_cache[w]
        if not lem or lem in FUNC:
            continue
        if "-" in lem and lem not in LEX:   # лемма, собранная по частям, — каждую часть отдельно
            out.extend(p for p in lem.split("-") if p not in FUNC)
        else:
            out.append(lem)
    return out


# строки словарей в корпусе: «зиль тутмакъ – в унисон» — словарное тире или русские служебные слова
DICT_LINE = re.compile(r" – |;|\b(в|и|на|что|с|по|как|или|от|для|к|у|из|за|это)\b", re.I)


def stems(key):
    """Основы слов выражения для проверки порядка: первые 4 буквы (у коротких — слово целиком), без служебных."""
    ws = [w for w in re.findall(r"[а-яёъь]+", key.lower()) if w not in FUNC]
    return [w[:max(4, len(w) - 2)] if len(w) > 4 else w for w in ws]


root_cache = {}


def roots(key):
    """Корни слов выражения по анализатору (кетирмек → кетир, козюни → коз): для нестрогого поиска, где словоформа
    в корпусе другая (кетирди, козьлеринъни). Корень короче 3 букв — первые 3 буквы слова."""
    out = []
    for w in re.findall(r"[а-яёъь]+", key.lower()):
        if w in FUNC:
            continue
        if w not in root_cache:
            a = analyze(w)[0]
            t = (a.segments[0].text if a.lemma else w).rstrip("ь")
            root_cache[w] = t if len(t) >= 3 else w[:3]
        out.append(root_cache[w])
    return out


def near_in_order(sent, st, gap=2):
    """Основы идут по порядку, между соседними не больше gap слов (сувукъ къоллу, агъзы сютке пишкен)."""
    toks = re.findall(r"[а-яёъь]+", sent.lower())
    for start in range(len(toks)):
        if not toks[start].startswith(st[0]):
            continue
        pos, ok = start, True
        for s_ in st[1:]:
            nxt = next((j for j in range(pos + 1, min(pos + 2 + gap, len(toks))) if toks[j].startswith(s_)), None)
            if nxt is None:
                ok = False
                break
            pos = nxt
        if ok:
            return True
    return False


def attest(lems, key, loose=False):
    """Сколько предложений корпуса (от 5 слов — не словарные строки) содержат выражение: все леммы + основы по
    порядку рядом; пример — самое короткое такое предложение. Проверяется не больше 3000 кандидатов.
    loose=True — по корням анализатора, слова вплотную (у трёх и больше — одно слово между): ~3/4 найденного —
    настоящие употребления (выборка 60, 22.11), поэтому в отдельное поле «проверить», не в выгрузки."""
    if not lems or any(l not in LEMMA for l in lems):
        return 0, ""
    ids = LEMMA[lems[0]]
    for l in lems[1:]:
        ids = np.intersect1d(ids, LEMMA[l], assume_unique=True)
        if not len(ids):
            return 0, ""
    st = (roots(key) if loose else stems(key)) or [key.lower()[:4]]
    if loose and len(st) < 2:
        return 0, ""
    gap = (0 if len(st) == 2 else 1) if loose else 2
    single = len(re.findall(r"[а-яёъь]+", key.lower())) == 1 and not loose
    good = []
    for i in ids[:3000]:
        sn = sentence(int(i))
        if len(sn.split()) < 5 or DICT_LINE.search(sn):
            continue
        # копии словарных статей в корпусе (скобки, «=», или ровно само выражение) — не употребление
        if re.search(r"[()=]", sn) or re.sub(r"[^а-яёъь]+", " ", sn.lower()).strip() == \
                re.sub(r"[^а-яёъь]+", " ", key.lower()).strip():
            continue
        if (key.lower() in sn.lower()) if single or len(st) < 2 else near_in_order(sn, st, gap):
            good.append(sn)
    return len(good), (min(good, key=len)[:300] if good else "")


db = sqlite3.connect(f"file:{LUGAT_DB}?mode=ro", uri=True)
rows = []
for table, kind, src in (("phraseology", "фразеологизм", "Сейран Усеинов, фразеологический словарь (через Лугъат)"),
                         ("collocations", "словосочетание", "Сейран Усеинов, речевые единицы, 2017 (через Лугъат)")):
    for rid, ct, ru, defin, ex, cat, ver, lang in db.execute(
            f"select id, crimean_tatar, russian, definition, example, category, is_verified, entry_lang from {table}"):
        f = split_fields(ct, ru, lang)      # поля в Лугъате перепутаны непоследовательно — язык по каждому куску
        status = "проверено (источник)" if ver else "черновик"
        if f["note"]:
            status = "требует проверки"
        rows.append({"id": f"{table[:4]}:{rid}", "type": kind, "kt": f["kt"], "ru": f["ru"], "uk": f["uk"],
                     "direction": "ru→kt" if lang == "ru" else "kt→ru", "definition": defin or "",
                     "example": ex or "", "source": src, "source_level": 1, "note": f["note"], "fix": f["fix"],
                     "status": status})

# пословицы (аталар сёзлери) из практикума Акъмоллаева 1989 (build/akmollaev.py; пример с пометой «Ат. с.»):
# только КТ, перевода в книге нет; если та же пословица уже есть в словаре Сейрана оджа — не дублируется
_have = {re.sub(r"[^а-яёъь]+", " ", r["kt"].lower()).strip() for r in rows}
_prov = os.path.join(ROOT, "sources", "akmollaev", "proverbs.txt")
if os.path.exists(_prov):
    for i, line in enumerate(open(_prov, encoding="utf-8")):
        kt = line.strip()
        if not kt or re.sub(r"[^а-яёъь]+", " ", kt.lower()).strip() in _have:
            continue
        rows.append({"id": f"akm:{i + 1}", "type": "аталар сёзю", "kt": kt, "ru": "", "uk": "", "direction": "kt",
                     "definition": "", "example": "", "source": "Э. Акъмоллаев, «Къырымтатар тилининъ амелияты», 1989 "
                     "(пример с пометой «Ат. с.»)", "source_level": 1,
                     "note": "текст распознан (OCR ×4 + исправления); перевод — на филолога", "fix": "",
                     "status": "требует проверки"})

LEX = {}
for e in json.load(open(os.path.join(MORPH, "data", "lexicon.json"), encoding="utf-8")):
    LEX.setdefault(e["lemma"], e)

n = 0
for r in rows:
    key = first_variant(r["kt"])
    lem = lemmas(key)
    cnt, ex = attest(lem, key) if len(lem) >= 1 else (0, "")
    short = first_variant(r["kt"], full=False)
    if not cnt and lem and short != key:
        cnt, ex = attest(lem, short)
    lcnt, lex_ = attest(lem, key, loose=True) if not cnt and lem else (0, "")
    # связь с лексиконом (модуль 2): леммы выражения, у которых есть статья, и те, у которых нет —
    # последние либо ошибка разбора/написания в статье, либо пробел в лексиконе
    # слова, которые анализатор не узнал, в lemmas не попадают (лемма пустая) — в lex_missing их словоформа
    unknown = [w for w in re.findall(r"[а-яёъьА-ЯЁ]+(?:-[а-яёъь]+)?", key.lower())
               if w not in FUNC and not lemma_cache.get(w)]
    r.update(key=key, lemmas=" ".join(lem), corpus_hits=cnt, corpus_example=ex,
             corpus_hits_loose=lcnt, corpus_example_loose=lex_,
             lex_found=" ".join(l for l in lem if l in LEX),
             lex_missing=" ".join([l for l in lem if l not in LEX] + [f"?{w}" for w in unknown]))
    n += 1
    if n % 2000 == 0:
        print("…", n, flush=True)

os.makedirs(os.path.join(ROOT, "phraseology"), exist_ok=True)
cols = ["id", "type", "direction", "kt", "ru", "uk", "definition", "example", "key", "lemmas", "lex_found",
        "lex_missing", "corpus_hits", "corpus_example", "corpus_hits_loose", "corpus_example_loose", "source", "source_level", "note", "fix", "status"]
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
    for t in ("фразеологизм", "словосочетание", "аталар сёзю"):
        f.write(f"| {t} | {att[(t, True)]} | {att[(t, False)]} |\n")
    f.write("\nКопии словарных статей в корпусе не считаются употреблением: предложение со скобками или «=», или "
            "совпадающее с выражением целиком (до 22.11 такие копии давали ~700 ложных «примеров»). Если полная форма "
            "(скобки внутри слова раскрыты: адым(лар)дан → адымлардан) не нашлась, ищется короткая (адымдан).\n")
    f.write(f"\nБез строгого примера, но с нестрогим (по корням анализатора, слова вплотную; `corpus_example_loose`, "
            f"~3/4 — настоящие употребления, проверять глазами, в выгрузки не идёт): "
            f"{sum(1 for r in rows if r['corpus_hits_loose'])}\n")
    notes =collections.Counter(x for r in rows for x in r["note"].split("; ") if x)
    lexall = sum(1 for r in rows if r["lemmas"] and not r["lex_missing"])
    f.write("\n## Качество записей\n\nПоля КТ/РУ/УК разложены по языку каждого куска (`build/phrase_fields.py`): в базе Лугъата "
            "они перепутаны непоследовательно, в трёхъязычной части словаря есть украинский перевод (столбец `uk`).\n\n"
            f"- с украинским переводом: {sum(1 for r in rows if r['uk'])}\n")
    for k, v in notes.most_common():
        f.write(f"- требует проверки — {k}: {v}\n")
    f.write(f"- поправлено механически (дописана пропущенная «(» в начале, как в исходнике): "
            f"{sum(1 for r in rows if r['fix'])}\n")
    f.write(f"\nСвязь с лексиконом: у {lexall} записей все леммы выражения есть в лексиконе; у "
            f"{sum(1 for r in rows if r['lex_missing'])} — хотя бы одной нет (`lex_missing`; «?слово» — словоформа, "
            f"которую анализатор не разобрал: опечатка/вариант написания в статье или пробел в лексиконе).\n")
    miss = collections.Counter(w for r in rows for w in r["lex_missing"].split() if w.startswith("?"))
    f.write("\nЧастые нераспознанные словоформы: " + ", ".join(f"{w[1:]} ({c})" for w, c in miss.most_common(40)) + "\n")
    f.write("\nВсе такие слова с подсказками — на проверку филологам: `phraseology/Фразеология_слова_на_проверку.docx` "
            "(`build/phrase_review_docx.py`).\n")
print(dict(by), "уникальных", uniq, dict(att))
