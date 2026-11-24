"""
Школьный учебник (текстовый слой/OCR) → рамки-правила: в текстовом слое учебников «Букрек» рамка правила
начинается значком «Ґ V.» (или «Ґ N»), строки рамки обрамлены «^». Берём текст от значка до ближайшего задания
(«12-иш.») или урока; заголовки уроков — отдельно. Итог — черновик для ручного переноса в ядро.

  python build/school_boxes.py <txt> <out.md> "<заголовок>"
"""
import re
import sys

src, out, title = sys.argv[1], sys.argv[2], sys.argv[3]
t = open(src, encoding="utf-8", errors="replace").read()
t = re.sub(r"\b([А-ЯЁЪЬ]) (?=[а-яёъь])", r"\1", t)          # «М етинни» → «Метинни»
t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", t)
flat = re.sub(r"\s+", " ", t)
LES = re.compile(r"\d{1,2}\s*-\s*(?:нджы|нджи|инджи|ынджы|юнджи|унджы)\s+ДЕРС\S*\s+((?:Нутукъ инкишафы дерси\s+)?"
                 r"[^.?!]{3,90}?)(?=\s+(?:\d{1,3}\s*-?\s*иш|[А-ЯЁ][а-яё]+ [а-яё]+ [а-яё]+ ))")
BOX = re.compile(r"(?:Ґ\s*[VN]?\.?|\^)\s*(.{30,1500}?)(?=\d{1,3}\s*-\s*иш|\d{1,3}иш|\d{1,2}\s*-\s*\w+\s+ДЕРС|Ґ|$)")
items = [(m.start(), "\n## " + m.group(1).strip()) for m in LES.finditer(flat)]
items += [(m.start(), "- " + m.group(1).replace("^", "").replace("_", "").strip()) for m in BOX.finditer(flat)]
items.sort()
res = [f"# {title}: рамки-правила (черновик, автоматическая выборка)"] + [s for _, s in items]
open(out, "w", encoding="utf-8").write("\n".join(res) + "\n")
print(out, "уроков", sum(s.startswith("\n##") for _, s in items), "рамок", sum(s.startswith("- ") for _, s in items))
