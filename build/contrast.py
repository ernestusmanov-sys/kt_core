"""
Модуль 6 ядра — контрастная база КТ/турецкий (ТЗ, раздел 5).

Источники записей:
  contrast/seed.tsv, seed2.tsv — ручные записи: Сейран оджа (уровень 1) и наброски Claude (уровень 4);
  автоматически — «потеря къ/гъ/нъ» (ТЗ, раздел 2): частые словарные слова с къ/гъ/нъ, у которых написание
      без ъ не встречается в корпусе и не является другим словом (къардаш → кардаш, анъламакъ → анламакъ).

Проверки каждой записи:
  • норма КТ — check_kt (строго по словарям основы) и частота в корпусе (слово — corpus.tsv, фраза — точно в
    sentences.txt); турецкий вариант кириллицей — частота в корпусе (должен быть редким);
  • пустые примеры подбираются из корпуса: «верно» — короткое настоящее предложение с нормой, «неверно» —
    то же предложение с турецким вариантом;
  • статус: «проверено (источник)» у Сейрана оджа; «черновик» — норма подтверждена словарём, турецкий вариант
    в корпусе редок; «требует проверки» — иначе.

  python build/contrast.py [сколько всего записей=500]
"""
import json
import os
import re
import sys

TARGET = int(sys.argv[1]) if len(sys.argv) > 1 else 500
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.translator import check_kt  # noqa: E402

WORD = re.compile(r"[а-яёъь]+(?:-[а-яёъь]+)?")
DICT_LINE = re.compile(r" – |;|\b(в|и|на|что|с|по|как|или|от|для|к|у|из|за|это)\b", re.I)
freq = {}
for line in open(os.path.join(MORPH, "data", "corpus.tsv"), encoding="utf-8"):
    w, _, n = line.rstrip("\n").partition("\t")
    if n.isdigit():
        freq[w] = int(n)


def words(s):
    return WORD.findall(s.lower())


def first(s):
    return re.split(r"[,(]", s)[0].strip()


# --- ручные записи
rows = []
for name in ("seed.tsv", "seed2.tsv"):
    for line in open(os.path.join(ROOT, "contrast", name), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        f = [x.strip() for x in (line.rstrip("\n").split("\t") + [""] * 8)[:8]]
        rows.append(dict(zip(["type", "tr", "tr_cyr", "kt_norm", "wrong_example", "right_example", "comment",
                              "source"], f)))
manual_norms = {first(r["kt_norm"]).lower() for r in rows}

# --- автоматическая фонетика: потеря къ/гъ/нъ
lex = json.load(open(os.path.join(MORPH, "data", "lexicon.json"), encoding="utf-8"))
LEXG = {}
for e in lex:
    LEXG.setdefault(e["lemma"], []).append(((e.get("gloss") or ""), e["src"]))
lemmas = {e["lemma"] for e in lex}
BASE = {"qt", "imla", "orthoepic"}
cands = []
for e in lex:
    l = e["lemma"]
    if not re.search(r"[кгн]ъ", l) or not set(e["src"]) & BASE or l in manual_norms or "-" in l:
        continue
    f_norm = freq.get(l, 0)
    tr = re.sub(r"([кгн])ъ", r"\1", l)
    if f_norm >= 100 and tr not in lemmas and freq.get(tr, 0) <= 2:
        cands.append((f_norm, l, tr, (e.get("gloss") or "").split(";")[0][:40]))
cands.sort(reverse=True)
need = max(0, TARGET - len(rows))
seen = set()
for f_norm, l, tr, gloss in cands:
    if len([r for r in rows if r["source"] == "auto"]) >= need:
        break
    if l in seen:
        continue
    seen.add(l)
    what = ", ".join(sorted({m for m in ("къ" if "къ" in l else "", "гъ" if "гъ" in l else "",
                                         "нъ" if "нъ" in l else "") if m}))
    rows.append({"type": "фонетика (авто)", "tr": "—", "tr_cyr": tr, "kt_norm": l, "wrong_example": "",
                 "right_example": "", "comment": f"«{l}»{' — ' + gloss if gloss else ''}: потеря {what} — написание без ъ, "
                 "как в турецкой орфографии, где этих букв нет (симптом «турецкости» по ТЗ, раздел 2); "
                 "само слово не обязательно турецкое.", "source": "auto"})

# --- один проход по корпусу: точные фразы и примеры
phr_count, example = {}, {}
targets = set()
for r in rows:
    for fld in ("kt_norm", "tr_cyr"):
        ws = words(first(r[fld]))
        if ws:
            targets.add(" ".join(ws))
for line in open(os.path.join(MORPH, "data", "sentences.txt"), encoding="utf-8"):
    ws = words(line)
    if not ws:
        continue
    low = " " + " ".join(ws) + " "
    ok_ex = 4 <= len(ws) <= 14 and not DICT_LINE.search(line) and all(freq.get(w, 0) >= 8 for w in ws)
    for k in targets:
        if " " + k + " " in low:
            phr_count[k] = phr_count.get(k, 0) + 1
            if ok_ex and (k not in example or len(line) < len(example[k])):
                example[k] = line.strip()


def cfreq(s):
    ws = words(first(s))
    if not ws:
        return 0
    return freq.get(ws[0], 0) if len(ws) == 1 else phr_count.get(" ".join(ws), 0)


out = []
for i, r in enumerate(rows, 1):
    norm, trc = first(r["kt_norm"]), first(r["tr_cyr"])
    auto_ex = False
    if not r["right_example"] and norm:
        ex = example.get(" ".join(words(norm)), "")
        if ex and trc:
            r["right_example"] = ex
            auto_ex = True
            r["wrong_example"] = re.sub(rf"(?i)(?<![а-яёъь]){re.escape(norm)}(?![а-яёъь])",
                                        lambda m: trc.capitalize() if m.group(0)[0].isupper() else trc, ex)
    level = 1 if r["source"].startswith("seyran") else 4
    norm_flags = check_kt(r["kt_norm"]) if r["kt_norm"] else ["нормы нет — укажите"]
    # примеры, подобранные из корпуса, не проверяем: посторонний мусор OCR в предложении — не довод против записи
    right_flags = check_kt(r["right_example"]) if r["right_example"] and not auto_ex else []
    f_norm, f_tr = cfreq(r["kt_norm"]), cfreq(r["tr_cyr"])
    doubts = list(norm_flags) + list(right_flags)
    tr_gloss = " ".join(g for g, _ in LEXG.get(trc.lower(), []))
    if re.search(r"т[ую]ркизм", tr_gloss):
        r["comment"] += " Словарь Qırım Tilim сам помечает «" + trc + "» как тюркизм."
    elif f_tr >= 10 and f_tr > 0.1 * max(1, f_norm) and "ложный" not in r["type"]:
        doubts.append(f"турецкий вариант в корпусе {f_tr} раз при норме {f_norm}")
    status = "проверено (источник)" if level == 1 else ("черновик" if not doubts else "требует проверки")
    out.append({"id": f"c{i:04d}", **r, "source_level": level, "freq_kt_norm": f_norm, "freq_tr_cyr": f_tr,
                "check": "; ".join(doubts), "status": status})

cols = list(out[0].keys())
with open(os.path.join(ROOT, "contrast", "contrast.tsv"), "w", encoding="utf-8", newline="\n") as fo:
    fo.write("\t".join(cols) + "\n")
    for r in out:
        fo.write("\t".join(str(r[c]).replace("\t", " ").replace("\n", " ") for c in cols) + "\n")
with open(os.path.join(ROOT, "contrast", "contrast.jsonl"), "w", encoding="utf-8", newline="\n") as fo:
    for r in out:
        fo.write(json.dumps(r, ensure_ascii=False) + "\n")
st, ty = {}, {}
for r in out:
    st[r["status"]] = st.get(r["status"], 0) + 1
    ty[r["type"].split(" ")[0]] = ty.get(r["type"].split(" ")[0], 0) + 1
print("записей", len(out), st, ty, "без примера", sum(1 for r in out if not r["right_example"]))
for r in out:
    if r["status"] == "требует проверки":
        print(f"{r['id']} {r['tr_cyr']} → {r['kt_norm']} | {r['check'][:150]}")
