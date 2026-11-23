"""Э. К. Акъмоллаев, «Къырымтатар тилининъ амелияты» (практикум по синтаксису) → чистый текст и разметка.

Владелец (23.11): «эту книгу нужно использовать по максимуму везде — и в ядре, и в разборщике, и в переводчике».

Вход: повторное распознавание с увеличением ×4 (ct_morph/build/ocr/akmollaev_x4.sh):
      ct_morph/data/raw/books/tess/akmollaev_ameliyat_x4/p<разворот>{L,R}.txt
Чистка (только явные ошибки распознавания, сам текст не правится):
  - латинские буквы-двойники внутри кириллических слов (Be → Ве);
  - слово, которое разборщик не знает, а замена букв, которые OCR путает на этом скане (и/н, п/л, ш/щ, з/э, ь/ъ,
    е/с …, до трёх замен), даёт частое слово корпуса с разбором, — заменяется; иначе одна правка (ocr_suggest);
  - переносы в конце строки склеиваются; номера страниц и колонтитулы убираются.
Разметка:
  - заголовки разделов (строка заглавными) → раздел;
  - упражнения «NN-мешгъ.» (мешгъулиет) → задание + пронумерованные примеры с пометой источника «(Ат. с.)»,
    «(Ш. А.)» …; «Ат. с.» — аталар сёзю (пословица).
Выход (kt_core/sources/akmollaev/):
  ameliyat.txt            — чистый текст по страницам (для корпуса ct_morph);
  sections.jsonl          — {section, page, text} теория по разделам;
  exercises.jsonl         — {n, section, page, task, examples:[{text, src}]};
  proverbs.txt            — пословицы (пример с пометой «Ат. с.»);
  STATS.md                — сколько исправлено, доля слов, узнанных разборщиком, до/после.

  python build/akmollaev.py
"""
import collections
import glob
import itertools
import json
import os
import re
import sys

sys.path.insert(0, "D:/Claude/ct_morph")
from ct_morph.analyzer import corpus_freq, default, is_known  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = "D:/Claude/ct_morph/data/raw/books/tess/akmollaev_ameliyat_x4"
OLD = "D:/Claude/ct_morph/data/raw/books/tess/akmollaev_ameliyat.txt"
OUT = os.path.join(ROOT, "sources", "akmollaev")
AN = default()
FREQ = corpus_freq()
WORD = re.compile(r"[А-ЯЁа-яёЪъЬь]+")
HOMO = str.maketrans("ABCEHKMOPTXaceopxyb", "АВСЕНКМОРТХасеорхуь")
# пары, которые OCR путает на этом скане (в обе стороны)
CONF = {"н": "и", "и": "н", "п": "л", "л": "п", "ш": "щ", "щ": "ш", "з": "э", "э": "з", "ь": "ъ", "ъ": "ь",
        "с": "е", "е": "с", "в": "з", "ы": "ь", "й": "и", "ц": "п"}
_known, _fix = {}, {}


def known(w):
    w = w.lower()
    if w not in _known:
        a = AN.analyze(w, 1)
        _known[w] = bool(a) and is_known(a[0])
    return _known[w]


def suggest(w):
    lw = w.lower()
    if lw in _fix:
        return _fix[lw]
    best = None
    pos = [i for i, c in enumerate(lw) if c in CONF]
    if len(lw) >= 3 and len(pos) <= 12:
        cands = []
        for k in (1, 2, 3):
            for idx in itertools.combinations(pos, k):
                s = list(lw)
                for i in idx:
                    s[i] = CONF[s[i]]
                c = "".join(s)
                if FREQ.get(c, 0) >= 3 and known(c):
                    cands.append((k, -FREQ[c], c))
            if cands:
                break
        if cands:
            best = min(cands)[2]
    if best is None and len(lw) >= 5:
        best = AN.ocr_suggest(lw, min_freq=20)
    _fix[lw] = best
    return best


_RU = None


def ru_known(w):
    global _RU
    if _RU is None:
        import pymorphy3
        _RU = pymorphy3.MorphAnalyzer()
    return _RU.word_is_known(w.lower())


def fix_word(m, stat):
    w = m.group(0)
    if known(w) or len(w) < 3 or ru_known(w):          # русские термины в тексте не «исправлять» под КТ
        return w
    f = suggest(w)
    if not f:
        stat["не узнано"] += 1
        return w
    stat["исправлено"] += 1
    return f[0].upper() + f[1:] if w[0].isupper() else f


def clean_page(txt, stat):
    txt = re.sub(r"(?=\w*[а-яёъь])(?=\w*[A-Za-z])\w+", lambda m: m.group(0).translate(HOMO), txt)
    txt = re.sub(r"(?<![A-Za-z])(Be|BE|Ha|He|Ho)(?![A-Za-z])", lambda m: m.group(0).translate(HOMO), txt)
    txt = re.sub(r"ъ[ъь]+|ьъ", "ъ", txt)                                                      # нъъ → нъ
    txt = re.sub(r"(?<!\S)[|!lI]\.(?=\s+[А-ЯЁ«])", "1.", txt)                                 # «|.» → «1.»
    txt = re.sub(r"(?m)^\s*[85$&%#@*S3Ş§]\s*[-.,]?\s*(\d{1,2})\s*[.,]\s+(?=[А-ЯЁ])", r"§ \1. ", txt)   # «8- 13,» → «§ 13.»
    txt = re.sub(r"\bмеш[гт][ьъ]*\.?", "мешгъ.", txt)                                          # мешгь, мештъ
    lines = [x.rstrip() for x in txt.split("\n")]
    lines = [x for x in lines if not re.fullmatch(r"\s*[-–—]?\s*\d{1,3}\s*[-–—]?\s*", x)]     # номер страницы
    out = []
    for x in lines:
        if out and out[-1].endswith("-") and x[:1].islower():                                 # перенос
            a = re.search(r"(\w+)-$", out[-1])
            b = re.match(r"(\w+)", x)
            if a and b and (known(a.group(1) + b.group(1)) or not known(a.group(1))):
                out[-1] = out[-1][:-1] + x
                continue
        out.append(x)
    txt = "\n".join(out)
    return WORD.sub(lambda m: fix_word(m, stat), txt)


RU = None


def ratio(txt):
    """Доля узнанных разборщиком среди слов ≥3 букв; русские слова (термины в скобках) не считаются."""
    global RU
    if RU is None:
        import pymorphy3
        RU = pymorphy3.MorphAnalyzer()
    ws = [w for w in WORD.findall(txt) if len(w) >= 3 and (known(w) or not RU.word_is_known(w.lower()))]
    return sum(known(w) for w in ws) / max(1, len(ws)), len(ws)


HEAD = re.compile(r"^(?:§ \d{1,2}\. )?[А-ЯЁЪЬ0-9][А-ЯЁЪЬ0-9 ,.\-–—()]{8,}$")
EX = re.compile(r"^(\d{1,3})\s*[-–—]?\s*мешгъ\.*\s*(.*)")
SRCMARK = re.compile(r"\((Ат\.\s*с\.|[А-ЯЁ][а-яё]?\.\s*(?:[А-ЯЁ][а-яёъ]?\.)?|[А-ЯЁ][а-яё]{2,4}\.)\)")


def split_examples(body):
    """«1. Текст. (Ш. А.) 2. Текст. (Ат. с.)» → [{text, src}]"""
    parts = re.split(r"(?:(?<=\s)|^)(\d{1,2})\.\s+(?=[А-ЯЁ«—–-])", body)
    out = []
    for i in range(1, len(parts) - 1, 2):
        t = re.sub(r"\s+", " ", parts[i + 1]).strip()
        srcs = SRCMARK.findall(t)
        src = re.sub(r"\s+", " ", srcs[-1]).strip() if srcs else ""
        t = SRCMARK.sub("", t).strip()
        if t:
            out.append({"n": int(parts[i]), "text": t, "src": src})
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    stat = collections.Counter()
    pages = sorted(glob.glob(f"{SRC}/p*.txt"))
    clean = []
    for p in pages:
        raw = open(p, encoding="utf-8", errors="replace").read()
        clean.append((os.path.basename(p)[1:-4], clean_page(raw, stat)))
    with open(f"{OUT}/ameliyat.txt", "w", encoding="utf-8") as f:
        for pg, t in clean:
            f.write(f"\f[стр. {pg}]\n{t.strip()}\n")
    # разметка
    section, sections, exercises = "КИРИШ", [], []
    cur_ex, theory = None, []

    def flush_theory(pg):
        if theory:
            sections.append({"section": section, "page": pg, "text": re.sub(r"\s+", " ", " ".join(theory)).strip()})
            theory.clear()

    for pg, t in clean:
        for line in t.split("\n"):
            s = line.strip()
            if not s:
                continue
            m = EX.match(s)
            if HEAD.match(s) and not re.match(r"^\d+\.", s) and sum(c.isalpha() for c in s) >= 6:
                flush_theory(pg)
                if cur_ex:
                    exercises.append(cur_ex)
                    cur_ex = None
                section = re.sub(r"\s+", " ", s)
                continue
            if m:
                flush_theory(pg)
                if cur_ex:
                    exercises.append(cur_ex)
                cur_ex = {"n": int(m.group(1)), "section": section, "page": pg, "task": m.group(2), "body": ""}
                continue
            if cur_ex is not None:
                if not cur_ex["body"] and not re.match(r"^1\.\s", s):
                    cur_ex["task"] += " " + s                 # задание переносится на следующие строки
                    continue
                cur_ex["body"] += " " + s
            else:
                theory.append(s)
    flush_theory(clean[-1][0] if clean else "")
    if cur_ex:
        exercises.append(cur_ex)
    for e in exercises:
        e["task"] = re.sub(r"\s+", " ", e["task"]).strip()
        e["examples"] = split_examples(e.pop("body"))
    with open(f"{OUT}/sections.jsonl", "w", encoding="utf-8") as f:
        for s in sections:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    with open(f"{OUT}/exercises.jsonl", "w", encoding="utf-8") as f:
        for e in exercises:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    # пословицы — прямо по тексту: фрагмент перед «(Ат. с.)» от предыдущей пометы/номера примера
    flat = re.sub(r"(\w)-\s+(\w)", r"\1\2", re.sub(r"\s+", " ", "\n".join(t for _, t in clean)))
    flat = re.sub(r"\(\s*Ат[.,]\s*[сc©][.,]?\s*\)", "(Ат. с.)", flat)
    prov = set()
    for m in re.finditer(r"(?:^|\)|\s\d{1,2}[.,]|[:—]\s)\s*([^()]{6,160}?)\s*\(Ат\. с\.\)", flat):
        t = m.group(1).strip(" ,;")
        t = re.sub(r"^(?:\d{1,2}[.,]\s*)?[А-ЯЁ][а-яёъ]+(?:лар|лер)?(?:дан|ден|тан|тен|нен)\.\s+", "", t)   # «Сыфатлардан. »
        t = re.sub(r"^\d{1,2}[.,]\s*", "", t)
        ws = [w for w in WORD.findall(t) if len(w) >= 3]
        if t[:1].isupper() and 2 <= len(t.split()) <= 18 and ws and sum(known(w) for w in ws) / len(ws) >= 0.8:
            prov.add(t.rstrip(",") if t.endswith(",") else t)
    prov = sorted(prov)
    open(f"{OUT}/proverbs.txt", "w", encoding="utf-8").write("\n".join(prov) + "\n")
    old_r, old_n = ratio(open(OLD, encoding="utf-8", errors="replace").read())
    raw_r, raw_n = ratio("\n".join(open(p, encoding="utf-8", errors="replace").read() for p in pages))
    new_r, new_n = ratio("\n".join(t for _, t in clean))
    nex = sum(len(e["examples"]) for e in exercises)
    with open(f"{OUT}/STATS.md", "w", encoding="utf-8") as f:
        f.write("# Акъмоллаев, «Амелият» — чистка текста\n\n"
                f"| Версия | слов (≥3 букв) | узнаёт разборщик |\n|---|---|---|\n"
                f"| прежнее OCR (300 dpi) | {old_n} | {old_r:.1%} |\n| OCR ×4 по страницам | {raw_n} | {raw_r:.1%} |\n"
                f"| ×4 + исправления | {new_n} | {new_r:.1%} |\n\n"
                f"Исправлено слов: {stat['исправлено']}, не узнано и оставлено как есть: {stat['не узнано']}.\n\n"
                f"Разделов теории: {len(sections)}, упражнений: {len(exercises)}, примеров в них: {nex}, "
                f"из них пословиц (Ат. с.): {len(prov)}.\n")
    print(open(f"{OUT}/STATS.md", encoding="utf-8").read())


if __name__ == "__main__":
    main()
