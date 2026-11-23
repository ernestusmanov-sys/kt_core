"""Таблицы методического пособия «Изучайте крымскотатарский язык» (уроки 1–40, 2003) — из исходных .docx.

При первом разборе (phase0/parsed/library) таблицы попали в текст сплошной строкой. Здесь они берутся
из самих .docx (python-docx), с привязкой к § пособия по порядку следования в документе: таблица
относится к последнему § выше неё. Ключ § — «том.номер», как в ct_morph/data/grammar/sections.json.

Чистка: объединённые ячейки (python-docx повторяет их текст) показываются один раз; переносы из вёрстки
(«Аффи-ксы», «Имени- тельный») склеиваются; абзацы внутри ячейки → «<br>». Сам текст (латиница пособия,
переводы) не меняется.

Вход (только чтение): D:/новая темка/phase0/docx/library-new/.../Изучайте кр тат язык/*.docx
Выход: grammar/tables.jsonl ({key, lesson, n, caption, rows}), grammar/tables.md

  python build/manual_tables.py
"""
import json
import os
import re

import docx
import pymorphy3
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = "D:/новая темка/phase0/docx/library-new/Компьютер/Мои документы/Изучайте кр тат язык"
FILES = [f"{SRC}/Ур. 1-24, Обложка/с1 по 24 урок.docx", f"{SRC}/Ур. 25-40/с 25 по 40 урок.docx"]
SECTIONS = "D:/Claude/ct_morph/data/grammar/sections.json"
PARA = re.compile(r"§\s*(\d+)\.")
APPX = re.compile(r"ПРИЛОЖЕНИЕ\s+(\d+)\s*$")
APPX_TITLE = {"прил.1": "Новый крымскотатарский алфавит", "прил.2": "Алфавит на арабской графической основе"}


MORPH = pymorphy3.MorphAnalyzer()
CYR_LOW = re.compile(r"^(\(?[а-яё]|[–—])")


def dehyphen(s):
    """Перенос из вёрстки внутри русского слова. «Имени- тельный» (дефис в конце строки ячейки) — склеить
    всегда; «ко-го», «Аффи-ксы» (ручной перенос в строке) — если склеенное слово знает pymorphy
    («Настояще-будущее», «кто-то» не склеиваются: «настоящебудущее» — не слово)."""
    def brk(m):
        a = m.group(1)                       # «Дательно-» + «направительный» — первая часть сложного слова
        if len(a) > 4 and a.lower().endswith(("о", "е")) and MORPH.word_is_known(a.lower()):
            return a + "-" + m.group(2)
        return a + m.group(2)
    while True:
        t = re.sub(r"([А-Яа-яЁё]+)-\s+([а-яё]+)", brk, s)
        if t == s:
            break
        s = t

    def fix(m):
        j = m.group(1) + m.group(2)
        return j if MORPH.word_is_known(j.lower()) else m.group(0)
    return re.sub(r"(?<![\w-])([А-Яа-яЁё]+)-([а-яё]+)(?![\w-])", fix, s)


def join_lines(lines):
    """Строки ячейки, разорванные вёрсткой («yazam – я» + «пишу»), склеить; пункты списка оставить."""
    out = []
    for x in lines:
        if out and (CYR_LOW.match(x) or out[-1].endswith(("–", "—", "-")) or out[-1].count("(") > out[-1].count(")")):
            out[-1] = re.sub(r"[–—]\s*[–—]", "–", out[-1] + " " + x)
        else:
            out.append(x)
    return out


def clean(s, join=True):
    s = s.replace(" ", " ").replace("´", "")
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in s.split("\n")]
    lines = [x for x in lines if x]
    if join:
        lines = join_lines(lines)
    s = dehyphen("<br>".join(lines).replace("-<br>", "- "))
    # латиница: «emce-<br>leri», «ken-<br>di(si)» — тоже перенос вёрстки (дефис внутри слова в пособии не пишут)
    return re.sub(r"(?<=[a-zçğıñöşüâ])- (?=[a-zçğıñöşüâ])", "", s)


def merge_columns(rows):
    """Объединения ячеек в исходнике разные в разных строках — отсюда «лишние» столбцы, где текст то в одном,
    то в соседнем. Соседние столбцы, которые ни в одной строке не заполнены оба, сливаются в один."""
    j = 1
    while rows and j < len(rows[0]):
        if not any(r[j - 1] and r[j] for r in rows):
            for r in rows:
                r[j - 1] = r[j - 1] or r[j]
                del r[j]
        else:
            j += 1
    return rows


def table_rows(t, join=True):
    rows = []
    for r in t.rows:
        seen, row = set(), []
        for c in r.cells:
            k = id(c._tc)                    # объединённая по горизонтали ячейка — один и тот же tc
            row.append("" if k in seen else clean("\n".join(p.text for p in c.paragraphs), join))
            seen.add(k)
        rows.append(row)
    while rows and not any(rows[-1]):
        rows.pop()
    w = max((len(r) for r in rows), default=0)
    return merge_columns([r + [""] * (w - len(r)) for r in rows])


def walk(path):
    d = docx.Document(path)
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield "p", Paragraph(el, d)
        elif tag == "tbl":
            yield "t", Table(el, d)


def main():
    lessons = {s["key"]: (s["lesson"], s["title"]) for s in json.load(open(SECTIONS, encoding="utf-8"))}
    out, last_p = [], ""
    for vol, f in enumerate(FILES, 1):
        key = None
        for kind, obj in walk(f):
            if kind == "p":
                txt = obj.text.strip()
                m = PARA.search(txt)
                a = APPX.match(txt)
                if a:
                    key = "прил." + a.group(1)
                elif m and f"{vol}.{m.group(1)}" in lessons:
                    key = f"{vol}.{m.group(1)}"
                if txt:
                    last_p = txt
                continue
            rows = table_rows(obj, join=not (key or "").startswith("прил."))   # в алфавитах строки ячеек — параллельные списки
            if not rows:
                continue
            out.append({"key": key, "lesson": lessons.get(key, (None,))[0], "n": 0,
                        "caption": dehyphen(re.sub(r"\s+", " ", last_p))[-200:], "rows": rows})
    per = {}
    for t in out:
        per[t["key"]] = per.get(t["key"], 0) + 1
        t["n"] = per[t["key"]]
    with open(os.path.join(ROOT, "grammar", "tables.jsonl"), "w", encoding="utf-8") as fo:
        for t in out:
            fo.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(os.path.join(ROOT, "grammar", "tables.md"), "w", encoding="utf-8") as fo:
        fo.write("# Таблицы методического пособия (уроки 1–40, 2003)\n\n"
                 "> Взяты из исходных .docx пособия (build/manual_tables.py). Латиница — как в пособии; "
                 "объединённые ячейки показаны один раз.\n\n")
        for t in out:
            title = lessons.get(t["key"], (None, "?"))[1]
            fo.write(f"## § {t['key']} {title} — таблица {t['n']} (урок {t['lesson']})\n\n")
            fo.write(render(t["rows"]) + "\n\n")
    print(f"таблиц {len(out)}, § с таблицами {sum(1 for k in per if k and not k.startswith('прил.'))}, "
          f"приложений {sum(v for k, v in per.items() if k and k.startswith('прил.'))}, без §: {per.get(None, 0)}")


def render(rows):
    w = max(len(r) for r in rows)
    rows = [r + [""] * (w - len(r)) for r in rows]
    esc = lambda x: x.replace("|", "\\|") or " "
    lines = ["| " + " | ".join(esc(x) for x in rows[0]) + " |", "|" + "---|" * w]
    lines += ["| " + " | ".join(esc(x) for x in r) + " |" for r in rows[1:]]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
