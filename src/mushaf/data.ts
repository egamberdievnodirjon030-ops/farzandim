/** Mushaf: Hafs rivoyati, Madina nashri (1441 h.) — 604 sahifa, bosma nusxadagi satrlari bilan */
export interface Quran {
  /** sahifa → satrlar */
  p: string[][];
  /** sahifa → [satr raqami, sura]: shu satr oldidan sura sarlavhasi turadi */
  h: Record<string, [number, number][]>;
  /** sahifaning birinchi oyati */
  a: string[];
  /** sura: [arabcha nomi, sahifasi, oyatlari, makkiy] */
  s: [string, number, number, number][];
  /** juz: [sahifasi, oyati] */
  j: [number, string][];
  /** sajda oyatlari */
  sj: string[];
}

export const FONT = "KFGQPC Hafs";

let q: Promise<Quran> | null = null;
export const loadQuran = () => {
  q ||= Promise.all([import("./hafs.json"), document.fonts.load(`40px "${FONT}"`, "بِسۡمِ ٱللَّهِ ۝١")]).then(([m]) => (m as unknown as { default: Quran }).default);
  q.catch(() => (q = null));
  return q;
};

/** Sahifadagi asosiy sura (0 dan): yangi sura shu sahifada boshlansa — o'sha */
export function suraOf(d: Quran, page: number) {
  const h = d.h[page];
  return h ? h[0][1] - 1 : Number(d.a[page - 1].split(":")[0]) - 1;
}
/** Oyat turgan sahifa */
export function ayahPage(d: Quran, s: number, a: number) {
  let n = 1;
  for (let i = 0; i < d.a.length; i++) {
    const [x, y] = d.a[i].split(":").map(Number);
    if (x < s || (x === s && y <= a)) n = i + 1;
    else break;
  }
  return n;
}
export function juzOf(d: Quran, page: number) {
  let n = 0;
  for (let i = 0; i < d.j.length; i++) if (d.j[i][0] <= page) n = i;
  return n;
}
