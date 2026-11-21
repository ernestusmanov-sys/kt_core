"""
Модуль 9 ядра — обучающие наборы и выгрузки в форматах ТЗ (разделы 7 и 9).

  exports/parallel/pairs_train.tsv, pairs_train.tmx — параллельный корпус КТ–РУ (только train; dev/test и
      анти-турецкий тест в выгрузки не попадают — ТЗ: тест изолирован от обучения);
  exports/instructions/*.jsonl — инструкции в формате диалога (system/user/assistant):
      translation — перевод КТ→РУ и РУ→КТ (пары ct_mt, кроме синтетики обратного перевода);
      phraseology — значение фразеологизма / устойчивого сочетания (модуль 3);
      morphology — разбор словоформы на основу и аффиксы (анализатор ct_morph по частым формам корпуса);
      contrast_fix — исправить турецкие формы в КТ-предложении (модуль 6);
  exports/preferences/contrast_pairs.jsonl — пары предпочтений: запрос, нормативный ответ, отвергнутый (турецкий).

У каждого примера: source (откуда), ref (id исходной записи), status (как у записи: «проверено (источник)»,
«черновик», «авто»), core_version. По ТЗ в обучение как норма идёт только проверенное носителем —
фильтруйте по status. Сборка: python build/export.py
"""
import csv
import html
import json
import os
import random
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
CT_MT = "D:/Claude/ct_mt"
VERSION = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.analyzer import analyze  # noqa: E402

random.seed(20)
OUT = os.path.join(ROOT, "exports")
for d in ("parallel", "instructions", "preferences"):
    os.makedirs(os.path.join(OUT, d), exist_ok=True)
SYS = "Ты — помощник по литературному крымскотатарскому языку (кириллица). Отвечай на нормативном " \
      "крымскотатарском, без турецких слов и форм."
# источники уровня 1 (словари и пособия владельца проекта / нормативные издания) — остальное «черновик»
LEVEL1 = re.compile(r"^(lugat|lexicon|seyran|d20\d\d|useinov|ozenbashli|ka_|sohtayev|phrase|berberova)")


def msg(user, assistant, **meta):
    return json.dumps({"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": user},
                                    {"role": "assistant", "content": assistant}],
                       "core_version": VERSION, **meta}, ensure_ascii=False)


# --- параллельный корпус и перевод
pairs = [r for r in csv.DictReader(open(os.path.join(CT_MT, "data", "pairs_v2.tsv"), encoding="utf-8"),
                                   delimiter="\t") if r["split"] == "train" and r["kt"].strip() and r["ru"].strip()]
test_kt = set()
for line in open(os.path.join(ROOT, "benchmark", "anti_turkish_v0.tsv"), encoding="utf-8"):
    if not line.startswith("#") and line.strip():
        test_kt.add(line.split("\t")[2].strip().lower())       # РУ-запросы теста — не допускаем в обучение
pairs = [r for r in pairs if r["ru"].strip().lower() not in test_kt]
with open(os.path.join(OUT, "parallel", "pairs_train.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("kt\tru\tsource\tgroup\tstatus\tcore_version\n")
    for r in pairs:
        st = "источник ур.1, извлечено автоматически" if LEVEL1.match(r["source"]) else "черновик"
        f.write(f"{r['kt']}\t{r['ru']}\t{r['source']}\t{r['group']}\t{st}\t{VERSION}\n")
with open(os.path.join(OUT, "parallel", "pairs_train.tmx"), "w", encoding="utf-8", newline="\n") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<tmx version="1.4"><header creationtool="kt_core" '
            f'creationtoolversion="{VERSION}" datatype="plaintext" segtype="sentence" adminlang="ru" srclang="crh" '
            'o-tmf="tsv"/>\n<body>\n')
    for r in pairs:
        f.write(f'<tu><prop type="source">{html.escape(r["source"])}</prop>'
                f'<tuv xml:lang="crh-Cyrl"><seg>{html.escape(r["kt"])}</seg></tuv>'
                f'<tuv xml:lang="ru"><seg>{html.escape(r["ru"])}</seg></tuv></tu>\n')
    f.write("</body></tmx>\n")
n_tr = 0
with open(os.path.join(OUT, "instructions", "translation.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for r in pairs:
        st = "источник ур.1, извлечено автоматически" if LEVEL1.match(r["source"]) else "черновик"
        ref = f"pairs_v2:{r['group']}"
        f.write(msg(f"Переведи на русский: {r['kt']}", r["ru"], task="translate_kt_ru", source=r["source"],
                    ref=ref, status=st) + "\n")
        f.write(msg(f"Переведи на крымскотатарский: {r['ru']}", r["kt"], task="translate_ru_kt",
                    source=r["source"], ref=ref, status=st) + "\n")
        n_tr += 2

# --- фразеология
n_ph = 0
with open(os.path.join(OUT, "instructions", "phraseology.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for line in open(os.path.join(ROOT, "phraseology", "phraseology.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if not r["kt"] or not r["ru"] or r["status"] == "требует проверки":   # неполные/обрезанные — не учить
            continue
        what = "фразеологизм" if r["type"] == "фразеологизм" else "устойчивое сочетание"
        ans = r["ru"] + (f"\nПример: {r['corpus_example']}" if r["corpus_example"] else "")
        f.write(msg(f"Что значит {what} «{r['kt']}»?", ans, task="phraseology_meaning", source=r["source"],
                    ref=r["id"], status=r["status"]) + "\n")
        n_ph += 1

# --- морфология: разбор частых форм корпуса (только разборы со словарным корнем и без пометок)
n_mo = 0
forms = []
for line in open(os.path.join(MORPH, "data", "corpus.tsv"), encoding="utf-8"):
    w, _, n = line.rstrip("\n").partition("\t")
    if n.isdigit() and w.isalpha() and len(w) > 3:
        forms.append(w)
    if len(forms) >= 15000:
        break
with open(os.path.join(OUT, "instructions", "morphology.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for w in forms:
        a = analyze(w)[0]
        if a.lemma is None or a.notes or len(a.segments) < 2:
            continue
        parts = " + ".join([f"{a.segments[0].text} (основа, лемма «{a.lemma}»)"] +
                           [f"{s.text} ({s.ru or s.gloss})" for s in a.segments[1:]])
        f.write(msg(f"Разбери словоформу «{w}».", parts, task="morph_analysis", source="ct_morph analyzer",
                    ref=w, status="авто") + "\n")
        n_mo += 1

# --- контрастная база: исправление и пары предпочтений
n_cf = n_pr = 0
with open(os.path.join(OUT, "instructions", "contrast_fix.jsonl"), "w", encoding="utf-8", newline="\n") as fi, \
        open(os.path.join(OUT, "preferences", "contrast_pairs.jsonl"), "w", encoding="utf-8", newline="\n") as fp:
    for line in open(os.path.join(ROOT, "contrast", "contrast.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if not r["wrong_example"] or not r["right_example"] or r["status"] == "требует проверки" \
                or r["wrong_example"] == r["right_example"]:
            continue
        fi.write(msg(f"Исправь турецкие формы в крымскотатарском тексте: {r['wrong_example']}",
                     f"{r['right_example']}\n({r['comment']})", task="fix_turkish", source=r["source"],
                     ref=r["id"], status=r["status"]) + "\n")
        fp.write(json.dumps({"prompt": "Напиши правильно по-крымскотатарски: " + r["wrong_example"],
                             "chosen": r["right_example"], "rejected": r["wrong_example"],
                             "source": r["source"], "ref": r["id"], "status": r["status"],
                             "core_version": VERSION}, ensure_ascii=False) + "\n")
        n_cf += 1
        n_pr += 1

stats = {"пар (train)": len(pairs), "инструкций перевода": n_tr, "фразеология": n_ph, "морфология": n_mo,
         "исправление тюркизмов": n_cf, "пар предпочтений": n_pr}
with open(os.path.join(OUT, "STATS.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write(f"# Выгрузки ядра, версия {VERSION}\n\n| Набор | Записей |\n|---|---:|\n")
    for k, v in stats.items():
        f.write(f"| {k} | {v} |\n")
    f.write("\nФильтр для обучения по ТЗ: status == «проверено (источник)» (дальше — «утверждено» носителем). "
            "«черновик» и «авто» — только для экспериментов.\n")
print(stats)
