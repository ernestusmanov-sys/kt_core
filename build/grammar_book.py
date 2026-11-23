"""
Модуль 5 ядра — полная грамматика КТ из имеющихся материалов (ТЗ, раздел 4: правила с примерами).

Источники:
  1. Методическое пособие (уроки 1–40, 92 §, систематическая грамматика; ct_morph/data/grammar/sections.json,
     извлечено из phase0/parsed/library) — основа: текст правила, примеры (латиница → кириллица, latcyr).
  2. Аффиксы анализатора ct_morph (grammar/affixes.jsonl, build/grammar.py): привязка § → аффиксы
     (ct_morph/grammar_index.TOPICS), частота в корпусе и примеры-разборы из корпуса.
  3. Разбор ошибок «Сейран оджанынъ дерслери» (corrections.json, 547 строк «неверно → верно»).
  4. «Правопис кримськотатарської мови» (2025, Минобр Украины; ct_morph/data/raw/ref/pravopis_2025_ua.txt) —
     орфография и пунктуация: заголовки § и примеры КТ (латиница → кириллица).
  5. Ссылки для сверки: Меметов «Крымскотатарский язык» (монография, OCR), «Фонетика» (КФУ 2020), учебники 5–11 кл.

Выход: grammar/grammar.md (справочник по главам), grammar/sections.jsonl (структурно), grammar/GRAMMAR_STATS.md.
Статус всех записей — «черновик (из источника уровня 1, оформлено автоматически)» до проверки филологом.

  python build/grammar_book.py
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
from ct_morph.grammar_index import TOPICS  # noqa: E402
from ct_morph.latcyr import lat2cyr  # noqa: E402

SECTIONS = json.load(open(f"{MORPH}/data/grammar/sections.json", encoding="utf-8"))
CORR = json.load(open(f"{MORPH}/data/grammar/corrections.json", encoding="utf-8"))
AFF = {a["id"]: a for a in map(json.loads, open(os.path.join(ROOT, "grammar", "affixes.jsonl"), encoding="utf-8"))}
PRAVOPIS = f"{MORPH}/data/raw/ref/pravopis_2025_ua.txt"

CHAPTERS = [   # (глава, регулярка по заголовку §) — порядок проверки важен: причастия раньше глагола
    ("Введение", r"Общие сведения"),
    ("Фонетика и орфоэпия", r"[Зз]вук|ударени|сингармонизм|[Чч]ередовани|[Фф]онетическ|[Вв]ыпадение корнев"),
    ("Синтаксис: порядок слов, сказуемость, вопрос", r"Порядок слов|[Сс]казуемост|[Вв]опросительные частицы"),
    ("Деепричастия и наречные формы глагола", r"[Дд]еепричасти|[Нн]аречные формы|[Пп]редельные"),
    ("Причастия", r"(?<![Дд]ее)[Пп]ричасти"),
    ("Глагол: времена, наклонения, залоги, формы", r"[Гг]лагол|[Вв]рем|[Нн]аклонени|[Зз]алог|[Пп]ересказательн"),
    ("Местоимения", r"[Мм]естоимени"),
    ("Числительные", r"[Чч]ислительн|[Сс]чётные|нумератив"),
    ("Прилагательные и наречия", r"[Пп]рилагательн|[Нн]аречи"),
    ("Имя существительное: число, принадлежность, падежи", r"[Сс]уществительн|[Пп]ринадлежност|[Сс]клонени"),
    ("Служебные слова: послелоги, союзы, частицы", r"[Пп]ослелог|[Сс]оюз|[Чч]астиц|ile"),
    ("Словообразование", r"[Аа]ффикс|[Сс]ловообразован|[Уу]меньшительн|[Пп]ривативн|[Уу]двоение"),
]
LAT = re.compile(r"[A-Za-zÇĞIİÑÖŞÜÂçğıñöşüâ’'][A-Za-zÇĞIİÑÖŞÜÂçğıñöşüâ’'\-]*(?:[ ,]+[A-Za-zÇĞIİÑÖŞÜÂçğıñöşüâ’'\-]+)*")


def chapter(title):
    for name, rx in CHAPTERS:
        if re.search(rx, title):
            return name
    return "Прочее"


def reflow(text):
    """Таблицы из PDF разбиты по ячейке на строку — короткие строки склеиваются; переносы слов убираются."""
    text = re.sub(r"([а-яёa-zçğıñöşü])-\n([а-яёa-zçğıñöşü])", r"\1\2", text)
    out, buf = [], []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if len(s) < 40 and not s.endswith((".", ":")):
            buf.append(s)
            continue
        if buf:
            out.append(" · ".join(buf))
            buf = []
        out.append(s)
    if buf:
        out.append(" · ".join(buf))
    return "\n".join(out)


def to_cyr(text):
    """Латинские куски (примеры КТ) → кириллица КТ; русский текст не трогается."""
    def rep(m):
        s = m.group(0)
        if len(s) <= 1 or re.fullmatch(r"[IVX]+", s):    # римские цифры лиц: I, II, III
            return s
        return lat2cyr(s)
    return LAT.sub(rep, text)


def pravopis_sections():
    lines = open(PRAVOPIS, encoding="utf-8", errors="replace").read().split("\n")
    heads = [(i, l.strip()) for i, l in enumerate(lines) if re.match(r"^§ ?\d+\.", l.strip())]
    out = []
    for k, (i, h) in enumerate(heads):
        j = heads[k + 1][0] if k + 1 < len(heads) else min(len(lines), i + 200)
        body = " ".join(lines[i + 1:j])
        # примеры КТ латиницей: слова с особыми буквами КТ или курсивные пары; берём до 10 разных
        ex = []
        for w in re.findall(r"\b[a-zçğıñöşüâ]*[çğıñöşüâ][a-zçğıñöşüâ\-]*\b", body):
            if w not in ex and len(w) > 2:
                ex.append(w)
            if len(ex) >= 10:
                break
        out.append({"pravopis": h.split(".")[0].replace("§", "").strip(), "title_ua": re.sub(r"^§ ?\d+\.\s*", "", h),
                    "examples_lat": ex, "examples_cyr": [lat2cyr(w) for w in ex]})
    return out


# Таблицы пособия — из исходных .docx (build/manual_tables.py → grammar/tables.jsonl), привязаны к §.
TABLES = collections.defaultdict(list)
_tj = os.path.join(ROOT, "grammar", "tables.jsonl")
if os.path.exists(_tj):
    for _l in open(_tj, encoding="utf-8"):
        _t = json.loads(_l)
        _t["rows_cyr"] = [["<br>".join(to_cyr(x) for x in c.split("<br>")) for c in row] for row in _t["rows"]]
        TABLES[_t["key"]].append(_t)


def md_table(rows):
    w = max(len(r) for r in rows)
    rows = [[(c.replace("|", "\\|") or " ") for c in r] + [" "] * (w - len(r)) for r in rows]
    return "\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * w]
                     + ["| " + " | ".join(r) + " |" for r in rows[1:]])


records = []
for s in SECTIONS:
    text = reflow(s["text"])
    affs = sorted(a for a in TOPICS.get(s["key"], (set(), set()))[0] if not a.startswith("*"))
    aff_info = [{"id": a, "gloss": AFF[a]["gloss"], "ru": AFF[a]["ru"], "variants": AFF[a]["variants"],
                 "corpus_uses": AFF[a]["corpus_uses"], "examples": AFF[a]["examples"]} for a in affs if a in AFF]
    records.append({"id": f"posobie:{s['key']}", "chapter": chapter(s["title"]), "lesson": s["lesson"],
                    "title": s["title"], "text_src": text, "text": to_cyr(text), "affixes": aff_info,
                    "tables": [{"n": t["n"], "rows_src": t["rows"], "rows": t["rows_cyr"]} for t in TABLES.get(s["key"], [])],
                    "source": "Методическое пособие, уроки 1–40 (phase0/parsed/library), § " + s["key"],
                    "source_level": 1, "status": "черновик (источник уровня 1, оформлено автоматически)"})

# Примеры из корпуса к каждому § пособия: формы-примеры § (латиница пособия → кириллица) ищутся в
# ct_morph/data/sentences.txt; берём до 3 коротких предложений (4–14 слов), в первую очередь с двумя и более формами.
SENT = f"{MORPH}/data/sentences.txt"
KT_LAT = re.compile(r"\b[a-zçğıñöşüâ]*[çğıñöşüâq][a-zçğıñöşüâ]*\b")
STOPF = {"ве", "бу", "бир", "о", "де", "да", "иле"}
# русские служебные слова — признак строки разговорника «рус. фраза + КТ фраза»
RU_STOP = set("мне вы так спасибо доброе добрый утро день вечер пора идти когда где живёшь работаешь свидания пока "
              "ну это что как ты я он она мы они его её их был была было есть нет да и в на с по за от до из у же "
              "только очень много можно".split()) - {"о", "да"}


def corpus_examples(records, per=3):
    want = {}
    for r in records:
        forms = {lat2cyr(w) for w in KT_LAT.findall(r["text_src"].lower()) if len(w) > 3}
        forms -= STOPF
        r["_forms"] = forms
        for f in forms:
            want.setdefault(f, []).append(r["id"])
    if not os.path.exists(SENT) or not want:
        return
    found = collections.defaultdict(list)   # id → [(кол-во форм, длина, предложение)]
    tok = re.compile(r"[а-яёъь]+")
    for line in open(SENT, encoding="utf-8"):
        st = line.strip()
        # законченное предложение: с заглавной, с точкой/!/? в конце; без словарных «слово – перевод», капса, сносок
        if not re.match(r"^[А-ЯЁ][^–=*\[\]:;]+[.!?]$", st) or st.isupper() or " - " in st:
            continue
        if re.search(r"[0-9́áéóúíý/]|\.\.", st):
            continue
        ws = tok.findall(st.lower())
        if not 5 <= len(ws) <= 14 or RU_STOP & set(ws):
            continue
        hits = {}
        for w in set(ws):
            for rid in want.get(w, ()):
                hits[rid] = hits.get(rid, 0) + 1
        for rid, n in hits.items():
            lst = found[rid]
            if len(lst) < 40:
                lst.append((n, len(ws), line.strip()))
    for r in records:
        cand = sorted(found.get(r["id"], []), key=lambda x: (-x[0], x[1]))
        out, seen = [], set()
        for _, _, s in cand:
            k = s.lower()[:30]
            if k not in seen:
                out.append(s)
                seen.add(k)
            if len(out) >= per:
                break
        r["corpus_examples"] = out
        r.pop("_forms", None)


corpus_examples(records)

prav = pravopis_sections()
# пересказ «Правописа» по-русски (grammar/pravopis_ru.md) —
# пишется в сессии по украинскому тексту; где пересказа нет — остаются заголовок и примеры
PRAV_RU = {}
_pr = os.path.join(ROOT, "grammar", "pravopis_ru.md")   # «## § N. Заголовок» + текст; {латиница} → «латиница (кириллица)»


def _lat_cyr(m):
    lat = m.group(1)
    return f"*{lat}* ({lat2cyr(lat)})"


if os.path.exists(_pr):
    for _m in re.finditer(r"(?ms)^## § (\d+)(?:–(\d+))?\. ([^\n]+)\n(.*?)(?=^## |\Z)", open(_pr, encoding="utf-8").read()):
        _a = int(_m.group(1))
        _b = int(_m.group(2) or _a)
        for _n in range(_a, _b + 1):   # «## § 23–24.» — один пересказ на несколько §
            PRAV_RU[str(_n)] = {"pravopis": str(_n),
                                "title_ru": _m.group(3).strip() + (f" (§ {_a}–{_b})" if _b > _a else ""),
                                "rule_ru": re.sub(r"\{([^}]+)\}", _lat_cyr, _m.group(4).strip())}
# глава «Синтаксис» (grammar/syntax.md, по учебнику Ислямова 1938; примеры проверены build/syntax_check.py)
_sx = os.path.join(ROOT, "grammar", "syntax.md")
SYNTAX_MD = open(_sx, encoding="utf-8").read() if os.path.exists(_sx) else ""
SYNTAX = [{"id": f"syntax:{m.group(1)}", "chapter": "Синтаксис (подробно)", "title": m.group(2).strip(),
           "text": m.group(3).strip(), "source": "Ислямов А. Грамматика. II къысым. Синтаксис (1938)",
           "source_level": 1, "status": "черновик (пересказ; примеры проверены разборщиком)"}
          for m in re.finditer(r"(?ms)^## (\d+)\. ([^\n]+)\n(.*?)(?=^## |\Z)", SYNTAX_MD)]


def norm_rubric(r):
    r = r.lower()
    if "догъру яз" in r or "янълышмайыкъ" in r or "ялгъама" in r or "дереджелик" in r:
        return "Правописание (как писать верно)"
    if "терджиме" in r:
        return "Ошибки перевода"
    return "Ошибки речи (услышанные и увиденные)"


corr = collections.defaultdict(list)
seen = set()
for c in CORR:
    t = re.sub(r"\s+", " ", c["text"]).strip()
    if t.lower() in seen or len(t) < 5:
        continue
    seen.add(t.lower())
    corr[norm_rubric(c["rubric"])].append(t)

ORDER = ["Введение", "Фонетика и орфоэпия", "Имя существительное: число, принадлежность, падежи",
         "Прилагательные и наречия", "Числительные", "Местоимения", "Глагол: времена, наклонения, залоги, формы",
         "Причастия", "Деепричастия и наречные формы глагола", "Служебные слова: послелоги, союзы, частицы",
         "Словообразование", "Синтаксис: порядок слов, сказуемость, вопрос"]
order = ORDER + [n for n, _ in CHAPTERS if n not in ORDER] + ["Прочее"]   # порядок вывода — учебный
by_ch = collections.defaultdict(list)
for r in records:
    by_ch[r["chapter"]].append(r)

os.makedirs(os.path.join(ROOT, "grammar"), exist_ok=True)
with open(os.path.join(ROOT, "grammar", "sections.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for r in SYNTAX:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for p in prav:
        ru = PRAV_RU.get(p["pravopis"], {})
        f.write(json.dumps({"id": f"pravopis:{p['pravopis']}", "chapter": "Орфография и пунктуация (Правопис 2025)",
                            **p, "title_ru": ru.get("title_ru"), "rule_ru": ru.get("rule_ru"),
                            "source": "Правопис кримськотатарської мови, 2025", "source_level": 1,
                            "status": "черновик (пересказ по-русски — проверить)" if ru else
                            "черновик (заголовок и примеры; пересказа нет)"},
                           ensure_ascii=False) + "\n")

md = ["# Грамматика крымскотатарского языка — справочник ядра\n",
      "Собрано автоматически из источников уровня 1 (см. `build/grammar_book.py`). Примеры приведены к кириллице "
      "(в пособии — латиница). Под каждым § — аффиксы анализатора ct_morph с частотой в корпусе и примерами "
      "разборов. **Статус — черновик до проверки филологом.**\n", "## Содержание\n"]
for i, ch in enumerate([c for c in order if by_ch.get(c)] + (["Синтаксис (подробно)"] if SYNTAX else [])
                       + ["Орфография и пунктуация (Правопис 2025)",
                                                              "Типичные ошибки (разбор Сейрана оджа)"], 1):
    md.append(f"{i}. {ch}")
md.append("")
for ch in order:
    if not by_ch.get(ch):
        continue
    md.append(f"\n## {ch}\n")
    for r in by_ch[ch]:
        md.append(f"### § {r['id'].split(':')[1]}. {r['title']}\n")
        md.append(r["text"] + "\n")
        for t in r.get("tables", []):
            md.append(f"**Таблица {t['n']}** (из пособия):\n\n" + md_table(t["rows"]) + "\n")
        for a in r["affixes"]:
            md.append(f"- **{a['id']}** ({a['ru']}; варианты: {a['variants']}) — в корпусе {a['corpus_uses']}; "
                      f"примеры: {a['examples']}")
        if r.get("corpus_examples"):
            md.append("\n**Из корпуса:**")
            md += [f"- {s}" for s in r["corpus_examples"]]
        md.append(f"\n_Источник: {r['source']}._\n")
if SYNTAX_MD:
    md.append("\n## Синтаксис (подробно)\n")
    body = SYNTAX_MD.split("\n", 1)[1]   # без заголовка «# Синтаксис…»
    md.append(re.sub(r"(?m)^(#{2,5}) ", lambda m: "#" + m.group(1) + " ", body))
md.append("\n## Орфография и пунктуация (Правопис 2025)\n")
md.append("«Правопис кримськотатарської мови» (2025). Текст правил — на украинском, примеры КТ даны латиницей и "
          "кириллицей. Пересказ правил по-русски — следующий шаг (после проверки).\n")
for p in prav:
    ex = "; ".join(f"{l} — {c}" for l, c in zip(p["examples_lat"], p["examples_cyr"]))
    ru = PRAV_RU.get(p["pravopis"])
    if ru:
        md.append(f"\n### § {p['pravopis']}. {ru['title_ru']}\n\n{ru['rule_ru']}\n" + (f"\nПримеры: {ex}\n" if ex else "")
                  + f"\n_Заголовок в оригинале: {p['title_ua']}._\n")
    else:
        md.append(f"- **§ {p['pravopis']}. {p['title_ua']}**" + (f" Примеры: {ex}" if ex else ""))
md.append("\n## Типичные ошибки (разбор Сейрана оджа)\n")
md.append("Из «Сейран оджанынъ дерслери» — строки вида «неверно – (как говорят) – верно».\n")
for rub, items in corr.items():
    md.append(f"\n### {rub} ({len(items)})\n")
    md += [f"- {t}" for t in items]
_appx = {"прил.1": "Новый крымскотатарский алфавит (латиница) и чтение", "прил.2": "Алфавит на арабской графической основе"}
if any(k in TABLES for k in _appx):
    md.append("\n## Приложения пособия\n")
    for k, title in _appx.items():
        for t in TABLES.get(k, []):        # без перевода в кириллицу: таблица и есть соответствие письменностей
            md.append(f"\n### {title}\n\n" + md_table(t["rows"]) + "\n")
open(os.path.join(ROOT, "grammar", "grammar.md"), "w", encoding="utf-8", newline="\n").write("\n".join(md) + "\n")

st = collections.Counter(r["chapter"] for r in records)
with open(os.path.join(ROOT, "grammar", "GRAMMAR_STATS.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# Грамматика — сводка\n\n| Глава | § пособия |\n|---|---:|\n")
    for ch in order:
        if st.get(ch):
            f.write(f"| {ch} | {st[ch]} |\n")
    f.write(f"\n§ пособия с привязкой к аффиксам анализатора: {sum(1 for r in records if r['affixes'])} из {len(records)}\n")
    f.write(f"§ пособия с примерами из корпуса: {sum(1 for r in records if r.get('corpus_examples'))} из {len(records)}\n")
    f.write(f"Таблицы пособия (из исходных .docx): {sum(len(r['tables']) for r in records)} при "
            f"{sum(1 for r in records if r['tables'])} §, приложений {sum(len(TABLES.get(k, [])) for k in _appx)}\n")
    f.write(f"Синтаксис (Ислямов 1938): разделов {len(SYNTAX)}\n")
    f.write(f"§ «Правописа» 2025: {len(prav)}, с пересказом по-русски {sum(p['pravopis'] in PRAV_RU for p in prav)}; строк разбора ошибок (без повторов): {sum(map(len, corr.values()))}\n")
print(dict(st), "правопис", len(prav), "ошибки", {k: len(v) for k, v in corr.items()})
