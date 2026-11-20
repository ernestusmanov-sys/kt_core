"""
Модуль 7 ядра — метаданные монолингвального корпуса (ТЗ, раздел 6: источник, автор, год, жанр, письменность,
лицензия, способ получения, статус проверки).

Перебирает те же источники, что ct_morph/build/corpus.py, и для каждого файла пишет строку: группа источника,
файл, название/автор/год (каталог ana-yurt.com catalog.json по номеру, сортировка kirimakademiyasi по папке, имя
файла), жанр (группа каталога / папка), способ получения (текстовый слой, наш OCR Tesseract, разбор DOCX),
шумный ли (идёт в корпус через фильтр «анализатор узнаёт ≥ 75% слов»), слов, лицензия (что известно — «не
указана» там, где прав не знаем; по ТЗ без разрешения в обучающие наборы не включать).

  python build/corpus_meta.py   →  corpus/metadata.tsv, corpus/STATS.md
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
CT = "D:/Claude/ct_mt/sources"
PHASE0 = "D:/новая темка/phase0/parsed"
sys.stdout.reconfigure(encoding="utf-8")

cat = {str(x["nid"]): x for x in json.load(open(f"{CT}/anayurt/catalog.json", encoding="utf-8"))}
ka_sorted = {}
for p in glob.glob(f"{CT}/kirimakademiyasi/pdf/*/*.pdf"):
    ka_sorted[os.path.splitext(os.path.basename(p))[0]] = os.path.basename(os.path.dirname(p))
ANA_GROUP = {}
for g in ("books", "dict", "edu", "period", "phrase", "ref", "term", "yildiz"):
    for p in glob.glob(f"{CT}/anayurt/{g}/*.pdf"):
        ANA_GROUP[os.path.splitext(os.path.basename(p))[0]] = g
GENRE = {"books": "книги", "dict": "словарь", "edu": "учебник", "period": "периодика", "phrase": "разговорник",
         "ref": "справочное", "term": "терминология", "yildiz": "периодика («Йылдыз»)"}
W = re.compile(r"[а-яёъьА-ЯЁa-zA-ZçğıñöşüÇĞİÑÖŞÜ]+")
rows = []


def add(group, path, how, noisy, lic, title="", author="", year="", genre="", script="кириллица"):
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except IsADirectoryError:
        return
    if path.endswith(".json"):
        text = " ".join(re.findall(r'"([^"]{3,})"', text))
    n = len(W.findall(text))
    rows.append({"группа": group, "файл": os.path.relpath(path, "D:/").replace("\\", "/"), "название": title,
                 "автор": author, "год": year, "жанр": genre, "письменность": script, "получено": how,
                 "шумный (фильтр 75%)": "да" if noisy else "нет", "слов": n, "лицензия": lic,
                 "статус": "не проверено вручную" if "OCR" in how else "как в источнике"})


def from_catalog(stem):
    m = re.match(r"(\d+)_", stem)
    x = cat.get(m.group(1)) if m else None
    if x:
        return x.get("title", ""), x.get("author", "") or "", str(x.get("year") or "")
    y = re.search(r"(1[89]\d\d|20[0-2]\d)", stem)
    return stem.replace("_", " "), "", y.group(1) if y else ""


# 1) материалы Сейрана оджа (phase0) — уроки, детская библиотека, культура речи, фразеология
for d in ("library", "lessons", "speech-culture", "phraseology"):
    for f in sorted(glob.glob(f"{PHASE0}/{d}/*.json")):
        add("Сейран Усеинов (архив владельца)", f, "разбор DOCX", False,
            "архив владельца проекта (материалы Сейрана Усеинова)", title=os.path.basename(f)[:-5],
            author="Сейран Усеинов", genre={"library": "детская литература / пособия", "lessons": "уроки",
                                            "speech-culture": "культура речи", "phraseology": "словарь"}[d])
books = f"{MORPH}/data/raw/books"
# 2) книги в текстовом виде и уроки Сейрана оджа
for f in sorted(glob.glob(f"{books}/*.txt")):
    t, a, y = from_catalog(os.path.basename(f)[:-4])
    add("книги (текстовый слой)", f, "текстовый слой PDF (pdftotext)", False, "не указана", t, a, y)
for f in sorted(glob.glob(f"{books}/seyran_dersleri/*.txt")):
    add("Сейран оджанынъ дерслери", f, "текстовый слой", False, "архив владельца проекта",
        os.path.basename(f)[:-4], "Сейран Усеинов", "", "уроки")
# 3) «Йылдыз» (шумный)
for f in sorted(glob.glob(f"{books}/yildiz/*.txt")):
    t, a, y = from_catalog(os.path.basename(f)[:-4])
    add("журнал «Йылдыз»", f, "текстовый слой / OCR Tesseract", True, "не указана (ana-yurt.com)", t, a, y,
        "периодика («Йылдыз»)")
# 4) наш OCR сканов (шумный)
for f in sorted(glob.glob(f"{books}/tess/*.txt")):
    stem = os.path.basename(f)[:-4]
    t, a, y = from_catalog(stem)
    src = "kirimakademiyasi.ru" if stem.startswith("ka_") else "ana-yurt.com" if re.match(r"\d", stem) else "владелец"
    genre = GENRE.get(ANA_GROUP.get(stem, ""), "") or ka_sorted.get(stem, "")
    add("наш OCR сканов", f, "OCR Tesseract (rus+tat, латиница — tur+eng → кириллица)", True,
        f"не указана ({src})", t, a, y, genre)
# 5) текстовые слои PDF второго захода, kirimakademiyasi, Википедия (шумные)
for f in sorted(glob.glob(f"{CT}/text/*.txt")):
    stem = os.path.basename(f)[:-4]
    if stem == "crhwiki_cyr":
        add("crh.wikipedia", f, "дамп Википедии, латиница → кириллица (latcyr)", True, "CC BY-SA 4.0",
            "Википедия на крымскотатарском", "", "2026", "энциклопедия", "латиница → кириллица")
        continue
    t, a, y = from_catalog(stem)
    src = "kirimakademiyasi.ru" if stem.startswith("ka_") else "ana-yurt.com"
    genre = GENRE.get(ANA_GROUP.get(stem, ""), "") or ka_sorted.get(stem, "")
    add("текстовый слой PDF", f, "текстовый слой PDF", True, f"не указана ({src})", t, a, y, genre)

os.makedirs(os.path.join(ROOT, "corpus"), exist_ok=True)
cols = list(rows[0].keys())
with open(os.path.join(ROOT, "corpus", "metadata.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\t".join(cols) + "\n")
    for r in rows:
        f.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in cols) + "\n")
by = collections.defaultdict(lambda: [0, 0])
lic = collections.defaultdict(lambda: [0, 0])
for r in rows:
    by[r["группа"]][0] += 1
    by[r["группа"]][1] += r["слов"]
    k = "известна" if not r["лицензия"].startswith("не указана") else "не указана"
    lic[k][0] += 1
    lic[k][1] += r["слов"]
with open(os.path.join(ROOT, "corpus", "STATS.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# Корпус — источники и права\n\nСлова — всего в файлах-источниках (до фильтров корпуса: в корпус ct_morph "
            "попадает только крымскотатарский текст, шумные источники — через фильтр 75%).\n\n"
            "| Группа | Файлов | Слов в источниках |\n|---|---:|---:|\n")
    for g, (n, w) in sorted(by.items(), key=lambda kv: -kv[1][1]):
        f.write(f"| {g} | {n} | {w:,} |\n".replace(",", " "))
    f.write("\n| Права | Файлов | Слов |\n|---|---:|---:|\n")
    for k, (n, w) in lic.items():
        f.write(f"| {k} | {n} | {w:,} |\n".replace(",", " "))
    f.write("\nПо ТЗ (раздел 3, «Правовой статус») тексты без разрешения в обучающие наборы не включаются: "
            "для «не указана» нужны договорённости (ana-yurt.com, kirimakademiyasi.ru, издательства).\n")
print(len(rows), "файлов;", {g: v for g, v in by.items()})
