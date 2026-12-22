/**
 * Mushaf matnini ilova uchun ixcham ko'rinishga keltiradi: 604 sahifa, har biri bosma nusxadagi satrlari bilan.
 *
 *   npm pack @quran.ws/text && tar xzf quran.ws-text-*.tgz
 *   node scripts/build-mushaf.mjs ./package/quran-text.js
 *
 * Matn va shrift: Qirol Fahd majmuasi, Hafs rivoyati, Madina mushafi (1441 h. nashri), @quran.ws/text (CC-BY 4.0).
 * Matnga hech qanday o'zgartirish kiritilmaydi — faqat satrlarga bo'lib yoziladi.
 */
import { writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const { Mushaf } = await import(pathToFileURL(resolve(process.argv[2])).href);
const m = await Mushaf.hafs();
if (m.ayahCount !== 6236 || m.pageCount !== 604 || m.lineCount !== 8820 || m.juzCount !== 30) throw new Error("matn to'liq emas");

const p = [];
const h = {};
const a = [];
for (const pg of m.pages) {
  const ls = pg.render({ marks: true, ayahMarks: true, lines: true }).split("\n");
  if (ls.length !== pg.lines.length) throw new Error(`satr soni: ${pg.number}`);
  p.push(ls.map((x) => x.trim()));
  a.push(pg.firstAyah.key);
}
for (const s of m.surahs) {
  const w = s.ayah(1).wordList[0];
  if (w.line.wordList[0].position !== w.position) throw new Error(`sura satr boshidan emas: ${s.number}`);
  (h[w.page.number] ||= []).push([w.line.number - 1, s.number]);
}
let n = 0;
for (const pg of m.pages) {
  const k = p[pg.number - 1].length + (h[pg.number] || []).reduce((q, [, s]) => q + (s === 1 || s === 9 ? 1 : 2), 0);
  if (k !== (pg.number < 3 ? 8 : 15)) throw new Error(`sahifa satrlari ${pg.number}: ${k}`);
  n += k;
}
const out = {
  p,
  h,
  a,
  s: m.surahs.map((s) => [s.nameAr, s.firstPage.number, s.ayahCount, s.revelation === "makki" ? 1 : 0]),
  j: m.ajza.map((j) => [j.page.number, j.firstAyah.key]),
  sj: m.sajdat().map((x) => x.key),
};
writeFileSync("src/mushaf/hafs.json", JSON.stringify(out));
console.log("satr", n, "hajmi", (JSON.stringify(out).length / 1e6).toFixed(2), "mln belgi;", out.s.slice(0, 3), out.j.slice(0, 3));
