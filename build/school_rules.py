"""
Школьный учебник (текстовый слой / OCR) → выборка теории для ядра: заголовки уроков и абзацы-правила.

Абзац считается правилом, если в нём ≥ 2 грамматических термина (сес, ариф, ялгъама, джумле, муптеда …) и он не
является заданием («12-иш.», «Окъунъыз», «Язынъыз» …). Тексты упражнений (стихи, рассказы) терминов почти не
содержат и отсеиваются. Каждый абзац-правило идёт с номером строки исходника — по нему смотреть полный контекст.

  python build/school_rules.py <txt> <out.md> [--ocr-spaced]   --ocr-spaced: склеить «М етинни» → «Метинни»
"""
import re
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
TERMS = re.compile(
    r"\b(сес|сеслер|ариф|эджа|ургъу|созукъ|тутукъ|уйгъунлыкъ|ялгъама|тамыр|негиз|аффикс|сёз чешит|исим|сыфат|сайы|"
    r"замир|фииль|зарф|мунасебетчи|багълайыджы|дереджелик|нида|келиш|джумле|муптеда|хабер|тамамлайыджы|айырыджы|"
    r"ал |сёз бирикме|имля|токътав ишарет|виргюль|тире|синоним|антоним|омоним|лексика|маналы|шахыс|заман|"
    r"сыфатфииль|алфииль|исимфииль|бельги|ифаде|къаиде|къулланыл|язылыр|язылалар|айтылыр|ишлетилир)",
    re.I)
TASK = re.compile(r"^\s*(\d+\s*-?\s*\d*\s*-\s*иш|иш\.|Окъунъыз|Язынъыз|Тапынъыз|Кочюринъиз|Анълатынъыз|Суаллерге|"
                  r"Ресимге|Метинни|Шиирни|Джумлелерни|Сёзлерни)", re.I)
LESSON = re.compile(r"^\s*\d{1,2}\s*-\s*(нджы|нджи|инджи|ынджы|юнджи|унджы|ынджи)\s+дерс", re.I)

text = src.read_text(encoding="utf-8", errors="replace")
if "--ocr-spaced" in sys.argv:
    text = re.sub(r"\b([А-ЯЁЪЬA-Z]) (?=[а-яёъь])", r"\1", text)
lines = text.split("\n")
paras, cur, start = [], [], 0
for i, l in enumerate(lines, 1):
    if l.strip():
        if not cur:
            start = i
        cur.append(l.strip())
    elif cur:
        paras.append((start, " ".join(cur)))
        cur = []
if cur:
    paras.append((start, " ".join(cur)))

res, n_rule = [f"# Теория из учебника: {src.name}", ""], 0
for ln, p in paras:
    p = re.sub(r"\s+", " ", re.sub(r"(\w)- (\w)", r"\1\2", p))
    if LESSON.match(p) and len(p) < 160:
        res += ["", f"## {p}  `[{ln}]`"]
        continue
    if TASK.match(p) or len(p) < 40:
        continue
    if len(TERMS.findall(p)) >= 2:
        res.append(f"- `[{ln}]` {p}")
        n_rule += 1
out.write_text("\n".join(res) + "\n", encoding="utf-8")
print(out, "абзацев-правил", n_rule, "знаков", sum(len(x) for x in res))
