"""
Единая сборка трёх проектов: разборщик (ct_morph) → ядро (kt_core) → переводчик (ct_mt, данные).

Порядок — по зависимостям: корпус и модели ct_morph нужны ядру (примеры, леммы) и переводчику (фильтр пар,
выравнивание литературы). Каждый шаг — отдельная команда со своим каталогом; при ошибке сборка
останавливается, журнал — D:/Claude/logs/build_<дата>.log, последний пройденный шаг — D:/Claude/logs/build_state.json
(--resume продолжает со следующего).

  python tools/build_all.py --list                 # план
  python tools/build_all.py                        # всё
  python tools/build_all.py --only morph           # один проект (morph | core | mt), можно через запятую
  python tools/build_all.py --from core.grammar    # с шага
  python tools/build_all.py --resume               # после обрыва
  python tools/build_all.py --skip morph.corpus,morph.trigrams   # без пересборки корпуса (только модели и дальше)
  python tools/build_all.py --dry-run

Обучение NLLB (Colab/Kaggle) сюда не входит — это отдельный запуск на GPU; здесь готовятся данные для него.
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys
import time

MORPH, CORE, MT = "D:/Claude/ct_morph", "D:/Claude/kt_core", "D:/Claude/ct_mt"
PY = sys.executable
LOGDIR = "D:/Claude/logs"


def lit_steps():
    """Выравнивание художественных переводов: каждая книга, для которой есть обе стороны (sources/lit/kt|ru)."""
    out = []
    for kt in sorted(glob.glob(f"{MT}/sources/lit/kt/*.txt")):
        slug = os.path.splitext(os.path.basename(kt))[0]
        if os.path.exists(f"{MT}/sources/lit/ru/{slug}.txt"):
            out.append((f"mt.lit.{slug}", MT, [PY, "build/align_lit.py", f"sources/lit/kt/{slug}.txt",
                                               f"sources/lit/ru/{slug}.txt", f"sources/lit/pairs/{slug}.tsv", "200"]))
    return out


STEPS = [
    # --- разборщик ---
    ("morph.latin", MORPH, [PY, "build/latin_text.py"]),   # КТ-латиница → data/raw/books/latin (23.11)
    ("morph.corpus", MORPH, [PY, "build/corpus.py", "D:/новая темка/phase0/parsed", "data/raw/content.lesson_blocks.sql"]),
    ("morph.trigrams", MORPH, [PY, "build/build_trigrams.py"]),
    ("morph.train", MORPH, [PY, "build/train.py", "2"]),
    ("morph.syncope", MORPH, [PY, "build/syncope.py"]),
    ("morph.context", MORPH, [PY, "build/train_context.py", "3", "0.5"]),
    ("morph.index", MORPH, [PY, "-m", "ct_morph.corpus_choice", "build"]),
    ("morph.tests", MORPH, [PY, "-m", "pytest", "-q", "-x"]),
    ("morph.eval", MORPH, [PY, "eval/evaluate.py"]),
    ("morph.context_eval", MORPH, [PY, "eval/context_eval.py"]),
    # --- ядро ---
    ("core.phraseology", CORE, [PY, "build/phraseology.py"]),
    ("core.phrase_review", CORE, [PY, "build/phrase_review_docx.py"]),
    ("core.grammar", CORE, [PY, "build/grammar.py"]),
    ("core.manual_tables", CORE, [PY, "build/manual_tables.py"]),
    ("core.grammar_book", CORE, [PY, "build/grammar_book.py"]),
    ("core.contrast", CORE, [PY, "build/contrast.py"]),
    ("core.corpus_meta", CORE, [PY, "build/corpus_meta.py"]),
    ("core.db", CORE, [PY, "build/build_db.py"]),
    ("core.export", CORE, [PY, "build/export.py"]),
    # --- переводчик (данные) ---
    "LIT",
    ("mt.lit_pairs", MT, [PY, "build/lit_pairs.py", "0.5"]),
]


def expand():
    out = []
    for s in STEPS:
        out.extend(lit_steps() if s == "LIT" else [s])
    return out


ap = argparse.ArgumentParser()
ap.add_argument("--list", action="store_true")
ap.add_argument("--only")
ap.add_argument("--from", dest="start")
ap.add_argument("--skip", default="")
ap.add_argument("--resume", action="store_true")
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()

steps = expand()
os.makedirs(LOGDIR, exist_ok=True)
state_path = f"{LOGDIR}/build_state.json"
if a.resume and os.path.exists(state_path):
    last = json.load(open(state_path, encoding="utf-8")).get("last_ok")
    names = [s[0] for s in steps]
    if last in names:
        steps = steps[names.index(last) + 1:]
if a.start:
    names = [s[0] for s in steps]
    steps = steps[names.index(a.start):]
if a.only:
    groups = set(a.only.split(","))
    steps = [s for s in steps if s[0].split(".")[0] in groups]
skip = set(x for x in a.skip.split(",") if x)
steps = [s for s in steps if s[0] not in skip]

if a.list or a.dry_run:
    for name, cwd, cmd in steps:
        print(f"{name:28} {cwd}  {' '.join(cmd[1:])}")
    sys.exit(0)

stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
log_path = f"{LOGDIR}/build_{stamp}.log"
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
summary = []
with open(log_path, "a", encoding="utf-8") as log:
    for name, cwd, cmd in steps:
        t0 = time.time()
        head = f"\n=== {name}  {datetime.datetime.now():%H:%M:%S}  ({cwd}: {' '.join(cmd[1:])})\n"
        print(head.strip(), flush=True)
        log.write(head)
        log.flush()
        p = subprocess.run(cmd, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        dt = time.time() - t0
        summary.append((name, p.returncode, dt))
        if p.returncode != 0:
            msg = f"ОШИБКА на шаге {name} (код {p.returncode}), журнал: {log_path}"
            print(msg)
            log.write(msg + "\n")
            break
        json.dump({"last_ok": name, "at": datetime.datetime.now().isoformat(timespec="seconds"), "log": log_path},
                  open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"    готово за {dt / 60:.1f} мин", flush=True)
    log.write("\nИТОГ:\n" + "\n".join(f"  {n:28} {'ok' if c == 0 else 'ОШИБКА'}  {d / 60:.1f} мин" for n, c, d in summary) + "\n")
print("журнал:", log_path)
sys.exit(0 if all(c == 0 for _, c, _ in summary) else 1)
