"""
Единая база ядра (ТЗ, раздел 9): SQLite-снимок всех модулей с источниками, статусами и историей правок.

  db/kt_core.sqlite — таблицы:
    meta(key, value)                         — версия ядра, дата сборки, источники
    lexicon(id, lemma, cat, gloss, latin, freq, sources, status)        — модуль 2 (+ латиница, модуль 1)
    phraseology(id, type, direction, kt, ru, uk, …, note, status)                — модуль 3
    affixes(id, gloss, ru, variants, after, leads_to, examples, status)  — модуль 4/5
    contrast(id, type, tr, tr_cyr, kt_norm, …, status)                   — модуль 6
    corpus_sources(файл, группа, название, …, лицензия)                  — модуль 7
    pairs(id, kt, ru, source, grp, status)                               — модуль 8 (только train)
    test_anti_turkish(id, contrast_id, ru, expect)  — модуль 10; НЕ для обучения (ТЗ: тест изолирован)
    history(id, tbl, record_id, field, old, new, author, at, note)       — история правок (пустая при сборке;
                                                                           правки носителей пишутся сюда)
  Статусы по ТЗ: «черновик» → «проверено» → «утверждено»; у записей из источников — откуда они.

  python build/build_db.py
"""
import csv
import datetime
import json
import os
import sqlite3
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MORPH = "D:/Claude/ct_morph"
sys.path.insert(0, MORPH)
sys.stdout.reconfigure(encoding="utf-8")
from ct_morph.cyrlat import cyr2lat  # noqa: E402

VERSION = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
os.makedirs(os.path.join(ROOT, "db"), exist_ok=True)
path = os.path.join(ROOT, "db", "kt_core.sqlite")
if os.path.exists(path):
    os.remove(path)
db = sqlite3.connect(path)
c = db.cursor()
c.executescript("""
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE lexicon(id INTEGER PRIMARY KEY, lemma TEXT, cat TEXT, gloss TEXT, latin TEXT, latin_from TEXT,
                     freq INTEGER, sources TEXT, status TEXT);
CREATE TABLE phraseology(id TEXT PRIMARY KEY, type TEXT, direction TEXT, kt TEXT, ru TEXT, uk TEXT,
                         definition TEXT, example TEXT, lemmas TEXT, lex_found TEXT, lex_missing TEXT,
                         corpus_hits INTEGER, corpus_example TEXT, corpus_hits_loose INTEGER,
                         corpus_example_loose TEXT, source TEXT, source_level INTEGER, note TEXT, status TEXT);
CREATE TABLE affixes(id TEXT PRIMARY KEY, gloss TEXT, ru TEXT, templates TEXT, variants TEXT, after TEXT,
                     leads_to TEXT, corpus_uses INTEGER, examples TEXT, source TEXT, status TEXT);
CREATE TABLE contrast(id TEXT PRIMARY KEY, type TEXT, tr TEXT, tr_cyr TEXT, kt_norm TEXT, wrong_example TEXT,
                      right_example TEXT, comment TEXT, source TEXT, source_level INTEGER, freq_kt_norm INTEGER,
                      freq_tr_cyr INTEGER, check_note TEXT, status TEXT);
CREATE TABLE corpus_sources(file TEXT PRIMARY KEY, grp TEXT, title TEXT, author TEXT, year TEXT, genre TEXT,
                            script TEXT, how TEXT, noisy TEXT, words INTEGER, license TEXT, status TEXT);
CREATE TABLE pairs(id INTEGER PRIMARY KEY, kt TEXT, ru TEXT, source TEXT, grp TEXT, status TEXT);
CREATE TABLE test_anti_turkish(id TEXT PRIMARY KEY, contrast_id TEXT, ru TEXT, expect TEXT, note TEXT);
CREATE TABLE history(id INTEGER PRIMARY KEY, tbl TEXT, record_id TEXT, field TEXT, old TEXT, new TEXT,
                     author TEXT, at TEXT, note TEXT);
CREATE INDEX lex_lemma ON lexicon(lemma);
CREATE INDEX pairs_kt ON pairs(kt);
""")
now = datetime.datetime.now().isoformat(timespec="seconds")
c.executemany("INSERT INTO meta VALUES (?,?)", [
    ("core_version", VERSION), ("built_at", now),
    ("statuses", "черновик → проверено → утверждено (ТЗ, раздел 3); «источник …» — запись из источника как есть"),
    ("sources", "ct_morph (лексикон, морфология, корпус), ct_mt (пары), Лугъат (фразеология, только чтение), "
                "архив Сейрана Усеинова (phase0), ana-yurt.com, kirimakademiyasi.ru, crh.wikipedia"),
    ("test_isolation", "test_anti_turkish не использовать для обучения")])

# лексикон
dic = {}
for line in open(os.path.join(MORPH, "data", "cyrlat_dict.tsv"), encoding="utf-8"):
    if not line.startswith("#") and "\t" in line:
        k, v = line.rstrip("\n").split("\t", 1)
        dic.setdefault(k, v)
BASE = {"qt", "imla", "orthoepic"}
lex = json.load(open(os.path.join(MORPH, "data", "lexicon.json"), encoding="utf-8"))
rows = []
for e in lex:
    src = set(e["src"])
    lat = dic.get(e["lemma"])
    rows.append((e["lemma"], e["cat"], e.get("gloss") or "", lat or cyr2lat(e["lemma"]),
                 "словарь" if lat else "правила (cyrlat)", e.get("freq") or 0, ",".join(e["src"]),
                 "источник (словари основы)" if src & BASE else "черновик"))
c.executemany("INSERT INTO lexicon(lemma,cat,gloss,latin,latin_from,freq,sources,status) VALUES (?,?,?,?,?,?,?,?)",
              rows)

# фразеология, аффиксы, контраст
for line in open(os.path.join(ROOT, "phraseology", "phraseology.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    c.execute("INSERT INTO phraseology VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (r["id"], r["type"], r["direction"], r["kt"], r["ru"], r["uk"], r["definition"], r["example"],
               r["lemmas"], r["lex_found"], r["lex_missing"], r["corpus_hits"], r["corpus_example"],
               r["corpus_hits_loose"], r["corpus_example_loose"], r["source"], r["source_level"], r["note"], r["status"]))
for line in open(os.path.join(ROOT, "grammar", "affixes.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    c.execute("INSERT INTO affixes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (r["id"], r["gloss"], r["ru"], r["templates"], r["variants"], r["after"], r["leads_to"],
               r["corpus_uses"], r["examples"], r["source"], r["status"]))
for line in open(os.path.join(ROOT, "contrast", "contrast.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    c.execute("INSERT INTO contrast VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (r["id"], r["type"], r["tr"], r["tr_cyr"], r["kt_norm"], r["wrong_example"], r["right_example"],
               r["comment"], r["source"], r["source_level"], r["freq_kt_norm"], r["freq_tr_cyr"], r["check"],
               r["status"]))
# корпус
for r in csv.DictReader(open(os.path.join(ROOT, "corpus", "metadata.tsv"), encoding="utf-8"), delimiter="\t",
                        quoting=csv.QUOTE_NONE):
    c.execute("INSERT OR IGNORE INTO corpus_sources VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
              (r["файл"], r["группа"], r["название"], r["автор"], r["год"], r["жанр"], r["письменность"],
               r["получено"], r["шумный (фильтр 75%)"], int(r["слов"]), r["лицензия"], r["статус"]))
# пары (train, как в выгрузке)
pt = os.path.join(ROOT, "exports", "parallel", "pairs_train.tsv")
if os.path.exists(pt):
    rd = csv.DictReader(open(pt, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)
    c.executemany("INSERT INTO pairs(kt,ru,source,grp,status) VALUES (?,?,?,?,?)",
                  ((r["kt"], r["ru"], r["source"], r["group"], r["status"]) for r in rd))
# тест
for line in open(os.path.join(ROOT, "benchmark", "anti_turkish_v0.tsv"), encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    f = line.rstrip("\n").split("\t")
    c.execute("INSERT INTO test_anti_turkish VALUES (?,?,?,?,?)",
              (f[0], f[1], f[2], f[3], "черновик Claude; не для обучения"))
db.commit()
counts = {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
          for t in ("lexicon", "phraseology", "affixes", "contrast", "corpus_sources", "pairs", "test_anti_turkish")}
c.execute("VACUUM")
db.close()
print(path, f"{os.path.getsize(path) / 2**20:.1f} МБ", counts)
