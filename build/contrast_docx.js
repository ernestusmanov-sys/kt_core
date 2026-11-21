const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  PageOrientation, AlignmentType, BorderStyle, Footer, PageNumber, VerticalAlign, HeadingLevel,
} = require("docx");

const SRC = "D:/Claude/kt_core/contrast/contrast.jsonl";
const OUT = "D:/Claude/kt_core/contrast/Контрастная_база_КТ-турецкий_на_проверку.docx";
const FONT = "Times New Roman";
const rows = fs.readFileSync(SRC, "utf8").trim().split("\n").map((l) => JSON.parse(l));

const border = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
const borders = { top: border, bottom: border, left: border, right: border };
const p = (text, o = {}) => new Paragraph({
  alignment: o.align, spacing: { before: 0, after: 0 },
  children: [new TextRun({ text, font: FONT, size: o.size || 20, bold: o.bold, italics: o.italics, color: o.color })],
});
const cell = (lines, w, o = {}) => new TableCell({
  width: { size: w, type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.TOP,
  shading: o.fill ? { fill: o.fill, type: ShadingType.CLEAR, color: "auto" } : undefined,
  margins: { top: 50, bottom: 50, left: 80, right: 80 },
  children: (Array.isArray(lines) ? lines : [lines]).map((t) => (t instanceof Paragraph ? t : p(String(t || ""), o))),
});
// №, тип, турецкое, как пролезает, норма КТ, примеры, комментарий, решение — сумма 14838 (A4 альбом, поля 1000)
const W = [500, 1100, 1500, 1700, 1700, 3300, 2738, 2300];
const head = ["№", "Тип", "Турецкое", "Как пролезает в КТ-текст", "Норма КТ", "Неверно → верно", "Комментарий", "Правка филолога"];

function table(list) {
  const hdr = new TableRow({ tableHeader: true, cantSplit: true,
    children: head.map((h, i) => cell(h, W[i], { bold: true, fill: "D9E2F3", align: AlignmentType.CENTER })) });
  const body = list.map((r, k) => new TableRow({ cantSplit: true, children: [
    cell(String(r.n), W[0], { align: AlignmentType.CENTER }),
    cell(r.type, W[1]),
    cell(r.tr, W[2], { italics: true }),
    cell(r.tr_cyr, W[3], { color: "B00000" }),
    cell(r.kt_norm || "— (укажите)", W[4], { bold: true, color: "006100" }),
    cell([p(r.wrong_example ? "✗ " + r.wrong_example : "", { color: "B00000" }),
          p(r.right_example ? "✓ " + r.right_example : "", { color: "006100" })], W[5]),
    cell([p(r.comment, { size: 18 })].concat(r.check ? [p("Сомнение: " + r.check, { size: 18, italics: true, color: "7F6000" })] : []), W[6]),
    cell("", W[7], { fill: "FFF8E1" }),
  ] }));
  return new Table({ width: { size: 14838, type: WidthType.DXA }, columnWidths: W, rows: [hdr, ...body] });
}

let n = 0;
for (const r of rows) r.n = ++n;
const seyran = rows.filter((r) => r.source_level === 1);
const doubt = rows.filter((r) => r.status === "требует проверки");
const draft = rows.filter((r) => r.source_level !== 1 && r.status !== "требует проверки" && r.source !== "auto");
const auto = rows.filter((r) => r.source === "auto" && r.status !== "требует проверки");
const H = (t) => new Paragraph({ spacing: { before: 240, after: 120 }, keepNext: true,
  children: [new TextRun({ text: t, font: FONT, size: 26, bold: true })] });
const T = (t) => new Paragraph({ spacing: { after: 80 }, children: [new TextRun({ text: t, font: FONT, size: 22 })] });

const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 22 } } } },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838, orientation: PageOrientation.LANDSCAPE },
      margin: { top: 900, bottom: 900, left: 1000, right: 1000 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
      new TextRun({ text: "Страница ", font: FONT, size: 18 }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 }),
      new TextRun({ text: " из ", font: FONT, size: 18 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], font: FONT, size: 18 })] })] }) },
    children: [
      new Paragraph({ spacing: { after: 120 }, children: [new TextRun({ text: "Контрастная база: крымскотатарский / турецкий — на проверку", font: FONT, size: 32, bold: true })] }),
      T("Перечень того, чем литературный крымскотатарский отличается от турецкого: турецкие слова и формы, которые пролезают в крымскотатарский текст, и нормативная замена. По ней будет проверяться перевод модели («турецкость»)."),
      T("Как проверять: в последнем столбце «Правка филолога» (жёлтый) напишите «да» — запись верна; «нет» — это не тюркизм или не ошибка; либо впишите исправленную норму или пример. Пустая клетка — пока не решено. Остальные столбцы, пожалуйста, не меняйте."),
      T(`Всего ${rows.length} записей: ${seyran.length} из пособия Сейрана Усеинова по культуре речи (2015), ${doubt.length} спорных, ${draft.length} — набросок Claude и ${auto.length} подобранных автоматически (потеря къ/гъ/нъ); всё сверено со словарями и корпусом, но не проверено носителем. Примеры «верно» взяты из настоящих текстов корпуса.`),
      H(`1. Из пособия Сейрана оджа (${seyran.length}) — уже проверено источником, можно только уточнить`),
      table(seyran),
      H(`2. Спорные (${doubt.length}) — нужен ваш ответ`),
      table(doubt),
      H(`3. Набросок Claude (${draft.length}) — проверить`),
      table(draft),
      H(`4. Потеря къ/гъ/нъ — подобрано автоматически (${auto.length}): частые словарные слова, турецкое написание без ъ в корпусе не встречается. Достаточно просмотреть`),
      table(auto),
    ],
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(OUT, b); console.log(OUT, rows.length, seyran.length, doubt.length, draft.length, auto.length); });
