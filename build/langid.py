"""
Детектор языка (ТЗ, разделы 6 и 9): крымскотатарский (кириллица / латиница), турецкий, русский — для фильтра
корпуса и метрики «турецкость». Наивный байес на символьных n-граммах (1–4) с границами слов, без внешних
библиотек; модель — tools/langid_model.json.

Обучение и проверка:  python build/langid.py train
Использование:        from langid import detect; detect("Мен эвге кеттим.") → ("kt_cyr", {...})

Классы: kt_cyr — КТ кириллица (корпус ct_morph, чистые предложения); kt_lat — КТ латиница (crh.wikipedia, без
шаблонных статей); tr — турецкий (латинские страницы нашего OCR, признанные турецкими по формам için/gibi/-yor…,
ct_morph/build/ocr/merge_latin.py); ru — русский (русская сторона пар ct_mt и русские предложения источников).
"""
import bz2
import collections
import glob
import json
import math
import os
import random
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MODEL = os.path.join(ROOT, "tools", "langid_model.json")
N = (1, 2, 3, 4)


def grams(text):
    t = " " + re.sub(r"[^\w\s]|\d|_", " ", text.lower()) + " "
    t = re.sub(r"\s+", " ", t)
    for n in N:
        for i in range(len(t) - n + 1):
            g = t[i:i + n]
            if g.strip():
                yield g


_model = None


def _load():
    global _model
    if _model is None:
        _model = json.load(open(MODEL, encoding="utf-8"))
    return _model


def detect(text):
    m = _load()
    gs = list(grams(text))
    scores = {}
    for c, info in m["classes"].items():
        tot, V, cnt = info["total"], m["vocab"], info["counts"]
        s = math.log(info["prior"])
        for g in gs:
            s += math.log((cnt.get(g, 0) + 1) / (tot + V))
        scores[c] = s
    best = max(scores, key=scores.get)
    return best, scores


def _data():
    sys.path.insert(0, "D:/Claude/ct_morph")
    random.seed(7)
    data = collections.defaultdict(list)
    # КТ кириллица — чистые предложения (как отбор для обратного перевода)
    kt = [l.strip() for l in open("D:/Claude/ct_mt/data/bt/kt_src.txt", encoding="utf-8") if l.strip()]
    data["kt_cyr"] = random.sample(kt, 20000)
    # КТ латиница — Википедия
    raw = bz2.open("D:/Claude/ct_mt/sources/crhwiki/crhwiki-latest-pages-articles.xml.bz2", "rt",
                   encoding="utf-8").read()
    lat = []
    for m in re.finditer(r"<text[^>]*>(.*?)</text>", raw, re.S):
        for p in m.group(1).split("\n"):
            p = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]|\{\{.*?\}\}|'''|''|<.*?>|&\w+;", r"\1", p).strip()
            if 40 < len(p) < 300 and "sayısı" not in p and re.search(r"[qğñ]", p) and not re.search(r"[а-я{}|=]", p):
                lat.append(p)
    data["kt_lat"] = random.sample(lat, min(20000, len(lat)))
    # турецкий — страницы OCR, признанные турецкими (merge_latin.turkish_share > TR_MAX)
    tr_form = re.compile(r"^(için|gibi|değil|olarak|şimdi|ancak|çünkü|bütün|yok|çok|daha|sonra|kadar)$"
                         r"|(mış|miş|muş|müş)(tı|ti|tu|tü|tır|tir|tur|tür|lar|ler|sa|se)?$|(ıyor|iyor|uyor|üyor)"
                         r"|(acak|ecek)(tır|tir|lar|ler)?$|(dığı|diği|duğu|düğü|tığı|tiği)")
    trs = []
    for f in glob.glob("D:/Claude/ct_morph/data/raw/books/tess/*/p*.lat.txt"):
        t = open(f, encoding="utf-8", errors="replace").read()
        ws = re.findall(r"[a-zçğıñöşüâ]+", t.lower())
        if len(ws) >= 30 and sum(bool(tr_form.search(w)) for w in ws) / len(ws) > 0.025:
            trs += [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", t)) if 30 < len(s) < 300
                    and not re.search(r"[qñ]", s.lower())]
    data["tr"] = random.sample(trs, min(20000, len(trs)))
    # русский — русская сторона пар (от 4 слов) + русские предложения текстовых слоёв
    import csv
    ru = [r["ru"] for r in csv.DictReader(open("D:/Claude/ct_mt/data/pairs_v2.tsv", encoding="utf-8"),
                                          delimiter="\t") if len(r["ru"].split()) >= 4]
    from ct_morph.analyzer import russian_word
    for f in glob.glob("D:/Claude/ct_mt/sources/text/ka_*.txt")[:60]:
        for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", open(f, encoding="utf-8", errors="replace").read())):
            ws = re.findall(r"[а-яё]{4,}", s.lower())
            if 5 <= len(ws) <= 40 and sum(bool(russian_word(w)) for w in ws) / len(ws) > 0.9:
                ru.append(s)
    data["ru"] = random.sample(ru, min(20000, len(ru)))
    return data


def train():
    sys.stdout.reconfigure(encoding="utf-8")
    data = _data()
    print({k: len(v) for k, v in data.items()})
    split = {k: (v[: int(len(v) * .9)], v[int(len(v) * .9):]) for k, v in data.items()}
    counts = {k: collections.Counter() for k in data}
    for k, (tr, _) in split.items():
        for s in tr:
            counts[k].update(grams(s))
    vocab = set().union(*counts.values())
    # подрезаем редкие n-граммы, чтобы модель была компактной
    keep = {g for g in vocab if sum(counts[k][g] for k in counts) >= 3}
    model = {"classes": {k: {"prior": 1 / len(counts), "total": sum(v[g] for g in keep if g in v),
                             "counts": {g: v[g] for g in keep if g in v}} for k, v in counts.items()},
             "vocab": len(keep), "note": "char 1-4gram NB; build/langid.py"}
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    json.dump(model, open(MODEL, "w", encoding="utf-8"), ensure_ascii=False)
    global _model
    _model = model
    conf = collections.Counter()
    for k, (_, te) in split.items():
        for s in te:
            conf[(k, detect(s)[0])] += 1
    for k in split:
        tot = sum(v for (a, b), v in conf.items() if a == k)
        print(f"{k}: верно {conf[(k, k)]}/{tot} = {100 * conf[(k, k)] / max(1, tot):.2f}%  ошибки: "
              + ", ".join(f"{b}:{v}" for (a, b), v in conf.items() if a == k and b != k))
    print("модель:", MODEL, f"{os.path.getsize(MODEL) / 2**20:.1f} МБ")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "train":
    train()
