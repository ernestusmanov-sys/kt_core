"""
Линтер турецких форм и метрика «турецкость» (ТЗ, разделы 5 и 8) по контрастной базе contrast/contrast.jsonl.

Ищет в крымскотатарском тексте турецкие варианты (поле tr_cyr) целыми словами/фразами. Берутся только записи
со статусом «проверено (источник)» и «черновик»; спорные («требует проверки») и семантические (одно и то же
слово в другом значении: бардакъ, къошмакъ, огренмек) не берутся — их слово само по себе не ошибка.

Метрика: доля слов вывода, попавших в турецкие формы (порог ТЗ — не более 1%), и доля предложений хотя бы с
одной турецкой формой.

  python build/turk_lint.py файл.txt [файл2.txt …]     — отчёт по файлам (одно предложение в строке)
  from turk_lint import lint, turkishness
"""
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORD = re.compile(r"[а-яёъьА-ЯЁ]+(?:-[а-яёъьА-ЯЁ]+)?")
SKIP_TYPES = {"семантика", "ложный друг"}
# однословные турецкие варианты, совпадающие со словарным КТ-словом, отбрасываются (_is_kt_word)


sys.path.insert(0, "D:/Claude/ct_morph")
from ct_morph.analyzer import analyze, russian_word  # noqa: E402
from ct_morph.translator import in_base  # noqa: E402


def _is_kt_word(variant):
    """Однословный вариант — само по себе словарное крымскотатарское слово/форма (араба «телега», бин «садись»,
    бен «родинка», неден «отчего»): такое не считаем ошибкой, иначе линтер ругается на нормальный текст."""
    ws = WORD.findall(variant)
    if len(ws) != 1:
        return False
    a = analyze(ws[0])[0]
    return a.lemma is not None and in_base(a.lemma) and not _derived(a)


def _derived(a):
    """Разбор через словообразование (кар-даш, ан-ла-ды) — натяжка анализатора, а не настоящее слово."""
    return any(s.id.startswith("der.") for s in a.segments[1:])


def _patterns():
    pats = []
    for line in open(os.path.join(ROOT, "contrast", "contrast.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if r["status"] == "требует проверки" or r["type"] in SKIP_TYPES or "значении" in r["tr_cyr"]:
            continue
        for variant in re.split(r",\s*", r["tr_cyr"]):
            variant = re.sub(r"\(.*?\)", "", variant).strip().lower()
            if len(variant) < 3 or variant == "—" or variant == r["kt_norm"].lower() or _is_kt_word(variant):
                continue
            # однословные основы ловятся и с аффиксами (кардаш-ым, дениз-ге, анла-ды); фразы — целиком.
            # У глаголов — основа без -макъ/-мек; основа короче 4 букв — только с аффиксом и через анализатор
            stem = re.sub(r"(макъ|мек)$", "", variant) if " " not in variant else variant
            tail = r"[а-яёъь]*" if " " not in variant and len(stem) >= 3 else ""
            # (?!ъ): «халк» не должно ловить «халкъ…» — после к/г/н идёт ъ, значит написание как раз наше
            pats.append((re.compile(rf"(?<![а-яёъь]){re.escape(stem)}(?![ъь]){tail}(?![а-яёъь])"), variant, stem, r))
    pats.sort(key=lambda p: -len(p[1]))     # сначала длинные фразы
    return pats


PATTERNS = _patterns()
# турецкое настоящее на -yor (гидийорым, кельмийор, билийорсун): у нас -а/-е/-й, -макъта
YOR = re.compile(r"(?<![а-яёъь])[а-яёъь]{2,}(ийор|ыйор|уйор|юйор|йор)[а-яёъь]*(?![а-яёъь])")


_known = {}


def _kt_form(word):
    """Найденная словоформа — нормальное КТ-слово (къолхоз ≠ кол-, денъиз — норма)? Тогда не ошибка."""
    if word not in _known:
        a = analyze(word)[0]
        _known[word] = (a.lemma is not None and in_base(a.lemma) and not a.notes and not _derived(a))             or bool(russian_word(word)) or bool(russian_word(re.sub(r"(джы|джи|чы|чи|лар|лер)$", "", word)))
    return _known[word]


def lint(text):
    """[(найденная форма, норма КТ, id записи)] в тексте."""
    low = text.lower()
    hits, taken = [], []
    for rx, variant, stem, r in PATTERNS:
        for m in rx.finditer(low):
            if any(a <= m.start() < b for a, b in taken):
                continue
            frag = m.group(0)
            if " " not in frag and frag != variant and (_kt_form(frag) or len(frag) == len(stem) < 4):
                continue
            orig = text[m.start():m.end()]
            if orig[:1].isupper() and m.start() > 0 and not re.search(r"[.!?…«\"—-]\s*$", text[:m.start()]):
                continue                     # имя собственное в середине предложения (Карашаева, Магадан)
            taken.append((m.start(), m.end()))
            hits.append((text[m.start():m.end()], r["kt_norm"], r["id"]))
    for m in YOR.finditer(low):
        if not any(a <= m.start() < b for a, b in taken) and not _kt_form(m.group(0)):
            taken.append((m.start(), m.end()))
            hits.append((text[m.start():m.end()], "-а/-е/-й, -макъта (наст. вр.)", "yor"))
    return hits


def turkishness(lines):
    words = sum(len(WORD.findall(l)) for l in lines)
    hits = [lint(l) for l in lines]
    hit_words = sum(len(WORD.findall(h[0])) for hs in hits for h in hs)
    return {"предложений": len(lines), "слов": words, "турецких форм": sum(map(len, hits)),
            "доля слов, %": round(100 * hit_words / max(1, words), 2),
            "предложений с турецкой формой, %": round(100 * sum(1 for h in hits if h) / max(1, len(lines)), 1)}, hits


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for path in sys.argv[1:]:
        lines = [l.strip() for l in open(path, encoding="utf-8") if l.strip()]
        stat, hits = turkishness(lines)
        print(f"== {os.path.basename(path)}: {stat}")
        for l, hs in zip(lines, hits):
            if hs:
                print("   ", l[:90], "→", "; ".join(f"{h[0]} ⇒ {h[1]}" for h in hs))
