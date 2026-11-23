"""Проверка примеров главы «Синтаксис» (grammar/syntax.md): каждое слово каждого КТ-примера (*курсив*) — через
разборщик ct_morph. Печатает слова, которых разборщик не знает, с частотой в корпусе — их надо проверить
(опечатка при переносе из учебника 1938 г., устаревшее написание или редкое слово).

  python build/syntax_check.py
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
from ct_morph.analyzer import default, is_known  # noqa: E402
from ct_morph.orth import words  # noqa: E402

RU = re.compile(r"(ться|ого|ему|ыми|ость|ение|ание|ский|щий|ющ|ется|ются)$")


def main():
    text = open(os.path.join(ROOT, "grammar", "syntax.md"), encoding="utf-8").read()
    freq = {}
    for line in open(f"{MORPH}/data/corpus.tsv", encoding="utf-8"):
        w, c = line.rstrip("\n").split("\t")
        freq[w] = int(c)
    an = default()
    text = re.sub(r"\*\*[^*\n]+\*\*", " ", text)   # жирное — термины и заголовки, не примеры
    text = re.sub(r"(?m)^>.*$", " ", text)          # шапка
    text = re.sub(r"(?m)^\s*\* ", " ", text)        # маркеры списка
    ex = re.findall(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", text)
    bad, total = {}, 0
    for e in ex:
        for w in words(e):
            w = w.lower()
            if len(w) < 2 or RU.search(w):
                continue
            total += 1
            a = an.analyze(w, 1)
            if not (a and is_known(a[0])):
                bad.setdefault(w, e)
    print(f"примеров {len(ex)}, слов {total}, незнакомых {len(bad)}")
    for w, e in sorted(bad.items(), key=lambda x: -freq.get(x[0], 0)):
        print(f"{freq.get(w, 0):6d}  {w:20s}  ← {e[:70]}")


if __name__ == "__main__":
    main()
