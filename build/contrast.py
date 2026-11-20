"""
Модуль 6 ядра — контрастная база КТ/турецкий (ТЗ, раздел 5).

Из contrast/seed.tsv собирает contrast/contrast.tsv и contrast.jsonl. Для каждой записи проверяется:
  • норма КТ: слова есть в словарях основы (ct_morph check_kt, строгий режим) и частота в корпусе;
  • турецкий вариант кириллицей: частота в корпусе (должен быть редким);
  • верный пример: check_kt не находит в нём ошибок; неверный пример — находит хотя бы что-то (не обязательно).
Статус: «проверено (источник)» — у записей Сейрана оджа; «черновик» — набросок Claude, норма подтверждена
словарём; «требует проверки» — словарь не подтвердил норму или в верном примере есть пометки.

  python build/contrast.py
"""
import csv
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.translator import check_kt  # noqa: E402

freq = {}
for line in open(os.path.join(MORPH, "data", "corpus.tsv"), encoding="utf-8"):
    w, _, n = line.rstrip("\n").partition("\t")
    if n.isdigit():
        freq[w] = int(n)


PHRASES = {}   # многословные: точная фраза в предложениях корпуса (считается одним проходом ниже)


def corpus_freq(phrase):
    """Однословные — частота слова в corpus.tsv; многословные — сколько раз фраза целиком в sentences.txt."""
    ws = re.findall(r"[а-яёъь]+(?:-[а-яёъь]+)?", phrase.lower())
    if len(ws) == 1:
        return freq.get(ws[0], 0)
    return PHRASES.setdefault(" ".join(ws), 0)


rows = []
for line in open(os.path.join(ROOT, "contrast", "seed.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    f = (line.rstrip("\n").split("\t") + [""] * 8)[:8]
    typ, tr, tr_cyr, norm, wrong, right, note, src = [x.strip() for x in f]
    level = 1 if src.startswith("seyran") else 4
    norm_flags = check_kt(norm) if norm else ["нормы нет"]
    right_flags = check_kt(right) if right else []
    wrong_flags = check_kt(wrong) if wrong else []
    first_tr = re.split(r"[,(]", tr_cyr)[0].strip()
    first_norm = re.split(r"[,(]", norm)[0].strip()
    r = {"id": f"c{len(rows) + 1:04d}", "type": typ, "tr": tr, "tr_cyr": tr_cyr, "kt_norm": norm,
         "wrong_example": wrong, "right_example": right, "comment": note, "source": src, "source_level": level,
         "freq_kt_norm": corpus_freq(first_norm) if first_norm else 0,
         "freq_tr_cyr": corpus_freq(first_tr) if first_tr else 0,
         "check_norm": "; ".join(norm_flags), "check_right": "; ".join(right_flags),
         "check_wrong": "; ".join(wrong_flags)}
    if level == 1:
        r["status"] = "проверено (источник)"
    elif not norm_flags and not right_flags:
        r["status"] = "черновик"
    else:
        r["status"] = "требует проверки"
    rows.append(r)

# второй проход: точные фразы
if PHRASES:
    keys = list(PHRASES)
    for line in open(os.path.join(MORPH, "data", "sentences.txt"), encoding="utf-8"):
        low = " " + " ".join(re.findall(r"[а-яёъь]+(?:-[а-яёъь]+)?", line.lower())) + " "
        for k in keys:
            if " " + k + " " in low:
                PHRASES[k] += 1
    for r in rows:
        for fld, src_ in (("freq_kt_norm", r["kt_norm"]), ("freq_tr_cyr", r["tr_cyr"])):
            first = re.split(r"[,(]", src_)[0].strip()
            ws = re.findall(r"[а-яёъь]+(?:-[а-яёъь]+)?", first.lower())
            if len(ws) > 1:
                r[fld] = PHRASES.get(" ".join(ws), 0)
# турецкий вариант встречается в корпусе не реже 10% нормы — правило сомнительно (слово может быть и нашим)
for r in rows:
    if r["status"] == "черновик" and r["freq_tr_cyr"] > 0.1 * max(1, r["freq_kt_norm"]) and r["freq_tr_cyr"] >= 10:
        r["status"] = "требует проверки"
        r["check_norm"] = (r["check_norm"] + "; " if r["check_norm"] else "") +             f"турецкий вариант в корпусе {r['freq_tr_cyr']} раз при норме {r['freq_kt_norm']}"
cols = list(rows[0].keys())
with open(os.path.join(ROOT, "contrast", "contrast.tsv"), "w", encoding="utf-8", newline="\n") as fo:
    fo.write("\t".join(cols) + "\n")
    for r in rows:
        fo.write("\t".join(str(r[c]).replace("\t", " ") for c in cols) + "\n")
with open(os.path.join(ROOT, "contrast", "contrast.jsonl"), "w", encoding="utf-8", newline="\n") as fo:
    for r in rows:
        fo.write(json.dumps(r, ensure_ascii=False) + "\n")
st = {}
for r in rows:
    st[r["status"]] = st.get(r["status"], 0) + 1
print("записей", len(rows), st)
for r in rows:
    if r["status"] == "требует проверки":
        print(f"{r['id']} {r['tr_cyr']} → {r['kt_norm']} | {r['check_norm'][:140]} | {r['check_right'][:100]}")
