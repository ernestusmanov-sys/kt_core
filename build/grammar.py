"""
Модуль 5 ядра — грамматика (ТЗ, раздел 4): правила с примерами.

  grammar/affixes.tsv, affixes.jsonl — все аффиксы морфологии ct_morph (grammar.py): глосса, значение, шаблон и
      развёрнутые варианты, после чего присоединяется и куда ведёт, сколько словоупотреблений корпуса с ним
      (по 40 тыс. частых форм) и до 6 примеров с разбором из корпуса;
  grammar/rules.md — справочник правил (из ct_morph/data/grammar_ref.md: методичка Qırım Tilim, разбор ошибок
      Сейрана оджа) + ссылки на нормативные источники для сверки.

  python build/grammar.py
"""
import collections
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.analyzer import analyze  # noqa: E402
from ct_morph.grammar import MORPHS, allomorphs  # noqa: E402

TOP = 40000
forms = []
for line in open(os.path.join(MORPH, "data", "corpus.tsv"), encoding="utf-8"):
    w, _, n = line.rstrip("\n").partition("\t")
    if n.isdigit() and w.isalpha():
        forms.append((w, int(n)))
    if len(forms) >= TOP:
        break

uses = collections.Counter()
examples = collections.defaultdict(list)
for i, (w, n) in enumerate(forms):
    a = analyze(w)[0]
    if a.lemma is None:
        continue
    seg = "-".join(s.text for s in a.segments)
    for s in a.segments[1:]:
        uses[s.id] += n
        if len(examples[s.id]) < 6:
            examples[s.id].append(f"{seg} ({a.lemma})")
    if (i + 1) % 10000 == 0:
        print("…", i + 1, flush=True)

by_id = collections.defaultdict(set)
for lst in allomorphs().values():          # варианты хранятся по состояниям-источникам
    for x in lst:
        by_id[x.morph.id].add(x.text)
rows = []
for m in MORPHS:
    variants = sorted(by_id[m.id])
    rows.append({"id": m.id, "gloss": m.gloss, "ru": m.ru, "templates": " ".join(m.templates),
                 "variants": ", ".join(variants), "after": ", ".join(m.frm), "leads_to": m.to,
                 "prior_weight": m.w, "corpus_uses": uses[m.id], "examples": "; ".join(examples[m.id]),
                 "source": "ct_morph/grammar.py (сверено с методичкой Qırım Tilim, Меметов, Сейран оджа)",
                 "status": "черновик" if not examples[m.id] else "подтверждено корпусом"})

os.makedirs(os.path.join(ROOT, "grammar"), exist_ok=True)
cols = list(rows[0].keys())
with open(os.path.join(ROOT, "grammar", "affixes.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("\t".join(cols) + "\n")
    for r in rows:
        f.write("\t".join(str(r[c]) for c in cols) + "\n")
with open(os.path.join(ROOT, "grammar", "affixes.jsonl"), "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

ref = os.path.join(MORPH, "data", "grammar_ref.md")
with open(os.path.join(ROOT, "grammar", "rules.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("<!-- Копия ct_morph/data/grammar_ref.md (сборка build/grammar.py); правьте источник, не копию. -->\n\n")
    f.write(open(ref, encoding="utf-8").read())
    f.write("\n\n## Нормативные источники для сверки (в ядре)\n\n"
            "- А. Меметов. Крымскотатарский язык (монография: история изучения, лексикология, фонетика, "
            "морфология) — OCR: ct_morph/data/raw/books/tess/memetov_monografiya.txt; сверка анализатора — "
            "ct_morph/eval/memetov_check.py.\n"
            "- Правопис кримськотатарської мови, 2025 (латиница; гармония § 1–12, слитное/дефисное/раздельное "
            "написание § 61–64, послелоги, союзы, частицы § 65–67) — ct_morph/data/raw/ref/pravopis_2025_ua.txt. "
            "Украинская латинская норма: правила переносить на кириллицу только со сверкой с корпусом.\n"
            "- Методическое пособие архива Qırım Tilim (уроки 1–40) — параграфы § в тексте выше.\n"
            "- Сейран Усеинов, «Къулагъыма ве козюме чалынгъан янълышлар» (2015) — ошибки речи; "
            "тюркизмы из него — в contrast/.\n")
done = sum(1 for r in rows if r["examples"])
print(f"аффиксов {len(rows)}, с примерами из корпуса {done}")
