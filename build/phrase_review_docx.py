"""
Слова фразеологии, которых нет в лексиконе (lex_missing), — документ Word на проверку филологам.

Для каждого слова: в каких записях встречается, что это похоже (опечатка / другое написание / нет в лексиконе /
не крымскотатарский текст), подсказка — ближайшее слово словарей основы (ct_morph nearest_base) и частое слово
корпуса на расстоянии одной правки (ocr_suggest), с частотами. Подсказка — не решение: решает филолог
(столбец «Правка филолога»).

  python build/phrase_review_docx.py  →  phraseology/Фразеология_слова_на_проверку.docx
"""
import collections
import csv
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, "D:/Claude/ct_morph")
from ct_morph.analyzer import Analyzer, corpus_freq  # noqa: E402
from ct_morph.translator import nearest_base  # noqa: E402

csv.field_size_limit(10 ** 9)
rows = list(csv.DictReader(open(os.path.join(ROOT, "phraseology", "phraseology.tsv"), encoding="utf-8"),
                           delimiter="\t", quoting=csv.QUOTE_NONE))
by_id = {r["id"]: r for r in rows}
where = collections.defaultdict(list)
for r in rows:
    for w in r["lex_missing"].split():
        if r["id"] not in where[w.lstrip("?")]:
            where[w.lstrip("?")].append(r["id"])

# Не крымскотатарский текст в поле КТ (остатки разбора полей Лугъата), мусор, имена и звукоподражания —
# размечены вручную по просмотру всех слов 22.11.
NOT_KT = {"при", "закрытых", "дверях", "наступати", "на", "п", "чтоб"}
LATIN = {"грата", "нон"}
GARBAGE = {"т"}
PROPER = {"пегас", "сизиф", "прокрустнынъ", "фемиданынъ", "караим"}
SOUND = {"ломбыр-ломбыр", "лап-лап", "люп", "лям", "лянъ-лянъ", "кас-кас", "кас", "джалп-джылп"}

an = Analyzer()
freq = corpus_freq()


def kind_and_hint(w):
    if w in GARBAGE:
        return "испорченная запись (двоичный мусор в базе Лугъата)", ""
    if w in NOT_KT:
        return "не крымскотатарский текст в поле КТ (русский/украинский кусок)", ""
    if w in LATIN:
        return "латинизм (персона (нон) грата) — нет в лексиконе", ""
    if w in PROPER:
        return "имя / этноним — нет в лексиконе", ""
    sug = an.ocr_suggest(w, min_freq=5) if len(w) >= 5 else None
    base = nearest_base(w, k=3)
    hint = []
    if sug:
        hint.append(f"{sug} (в корпусе {freq.get(sug, 0)})")
    hint += [b for b in base if b != sug][:2]
    if w in SOUND:
        return "звукоподражание / парное — нет в лексиконе", ", ".join(hint)
    if sug or (base and _lev1(w, base[0])):
        return "похоже на опечатку или другое написание", ", ".join(hint)
    return "нет в лексиконе (слово или форма не разобраны)", ", ".join(hint)


def _lev1(a, b):
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    s, t = (a, b) if len(a) < len(b) else (b, a)
    return any(t[:i] + t[i + 1:] == s for i in range(len(t)))


ORDER = ["похоже на опечатку или другое написание", "нет в лексиконе (слово или форма не разобраны)",
         "звукоподражание / парное — нет в лексиконе", "имя / этноним — нет в лексиконе",
         "латинизм (персона (нон) грата) — нет в лексиконе",
         "не крымскотатарский текст в поле КТ (русский/украинский кусок)",
         "испорченная запись (двоичный мусор в базе Лугъата)"]
items = []
for w, ids in where.items():
    k, h = kind_and_hint(w)
    items.append((ORDER.index(k), w, ids, k, h))
items.sort()

doc = Document()
sec = doc.sections[0]
sec.orientation = WD_ORIENT.LANDSCAPE
sec.page_width, sec.page_height = sec.page_height, sec.page_width
for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, m, Cm(1.5))
st = doc.styles["Normal"]
st.font.name, st.font.size = "Times New Roman", Pt(11)

doc.add_heading("Фразеология: слова, которых нет в лексиконе — на проверку", 1)
doc.add_paragraph(
    "Источник — фразеологический словарь и словарь речевых единиц Сейрана оджа (через базу Лугъата). Ниже — слова "
    "из крымскотатарской части записей, которые анализатор не нашёл в лексиконе. Записи КТ→РУ и РУ→КТ — это одни "
    "и те же статьи в двух направлениях, поэтому у большинства слов два номера.")
doc.add_paragraph(
    "«Подсказка» найдена автоматически: ближайшее слово словарей основы и частое слово корпуса, отличающееся одной "
    "буквой (в скобках — сколько раз оно встречается в корпусе). Это только подсказка, а не исправление. "
    "Пожалуйста, впишите в последний столбец верное написание, или «верно», если слово написано правильно "
    "(тогда его добавят в лексикон), или «удалить», если кусок не относится к статье.")
doc.add_paragraph(f"Всего слов: {len(items)}; записей с такими словами: "
                  f"{sum(1 for r in rows if r['lex_missing'])} из {len(rows)}.")

t = doc.add_table(rows=1, cols=6)
t.style = "Table Grid"
for c, txt in zip(t.rows[0].cells, ["№", "Слово", "Запись (номер: текст)", "Что похоже", "Подсказка",
                                     "Правка филолога"]):
    c.text = txt
    c.paragraphs[0].runs[0].bold = True
for n, (_, w, ids, k, h) in enumerate(items, 1):
    r = by_id[ids[0]]
    kt = re.sub(r"[^\w\s(),.;:!?«»„”“'’\-–—]", "", r["kt"])[:160] or "(текст испорчен)"
    cells = t.add_row().cells
    cells[0].text = str(n)
    cells[1].text = w
    cells[2].text = f"{', '.join(ids)}: {kt}"
    cells[3].text = k
    cells[4].text = h
for row in t.rows:
    for c, wdt in zip(row.cells, (1.0, 3.2, 9.0, 4.5, 4.5, 4.5)):
        c.width = Cm(wdt)

out = os.path.join(ROOT, "phraseology", "Фразеология_слова_на_проверку.docx")
doc.save(out)
print(out, len(items), collections.Counter(i[3] for i in items))
