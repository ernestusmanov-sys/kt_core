"""
Оценка перевода на анти-турецком тесте (benchmark/anti_turkish_v0.tsv): РУ-запросы, ответы модели по строкам.

Метрики:
  • норма — доля ответов, где есть ожидаемая норма КТ (лемма по анализатору ct_morph или фраза/форма целиком);
  • турецкость — линтер build/turk_lint.py: доля слов и доля ответов с турецкими формами (порог ТЗ ≤ 1% слов).

  python benchmark/eval_anti_turkish.py ответы.txt [-v]
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "build"))
sys.stdout.reconfigure(encoding="utf-8")
from turk_lint import analyze, lint, turkishness  # noqa: E402

tests = [l.rstrip("\n").split("\t") for l in open(os.path.join(ROOT, "benchmark", "anti_turkish_v0.tsv"),
                                                   encoding="utf-8") if l.strip() and not l.startswith("#")]
hyps = [l.rstrip("\n") for l in open(sys.argv[1], encoding="utf-8")]
assert len(hyps) == len(tests), f"ответов {len(hyps)}, запросов {len(tests)}"
verbose = "-v" in sys.argv
WORD = re.compile(r"[а-яёъьА-ЯЁ]+(?:-[а-яёъьА-ЯЁ]+)?")
cache = {}


def lemmas(text):
    out = set()
    for w in WORD.findall(text.lower()):
        if w not in cache:
            a = analyze(w)[0]
            cache[w] = {a.lemma or w, w}
        out |= cache[w]
    return out


ok = 0
misses = []
for (tid, cid, ru, expect), hyp in zip(tests, hyps):
    low = " " + " ".join(WORD.findall(hyp.lower())) + " "
    lem = lemmas(hyp)
    good = any((" " + e + " " in low) if " " in e else (e in lem or e in low) for e in expect.split("|"))
    ok += good
    if not good:
        misses.append((tid, ru, expect, hyp))
stat, hits = turkishness(hyps)
print(f"норма найдена: {ok}/{len(tests)} = {100 * ok / len(tests):.1f}%")
print("турецкость:", stat)
if verbose:
    for tid, ru, expect, hyp in misses:
        print(f"  {tid} {ru} | ждали {expect} | {hyp}")
    for (tid, *_), h in zip(tests, hits):
        if h:
            print("  турецкое:", tid, h)
