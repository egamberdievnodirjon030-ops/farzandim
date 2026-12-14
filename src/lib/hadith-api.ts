import INDEX from "../data/hadith-index.json";

/** Ochiq manba: github.com/fawazahmed0/hadith-api (Unlicense) */
export interface BookInfo {
  id: string;
  name: string;
  author: string;
  langs: string[];
  total: number;
  /** [bo'lim, nomi, birinchi, oxirgi, arabcha-birinchi, arabcha-oxirgi] */
  sections: [number, string, number, number, number, number][];
}

export const BOOKS = INDEX as unknown as BookInfo[];
export const bookInfo = (id: string) => BOOKS.find((b) => b.id === id);

export interface ApiHadith {
  hadithnumber: number;
  arabicnumber: number;
  text: string;
  grades?: { name: string; grade: string }[];
}

const BASES = [
  "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1",
  "https://raw.githubusercontent.com/fawazahmed0/hadith-api/1",
];

const mem = new Map<string, Promise<ApiHadith[]>>();

async function get(path: string): Promise<ApiHadith[]> {
  let last: unknown;
  for (const b of BASES) {
    try {
      const r = await fetch(`${b}/${path}`);
      if (!r.ok) throw new Error(String(r.status));
      const j = await r.json();
      return (j.hadiths || []) as ApiHadith[];
    } catch (e) {
      last = e;
    }
  }
  throw last;
}

export function loadSection(lang: string, book: string, sec: number) {
  const k = `${lang}-${book}/${sec}`;
  let p = mem.get(k);
  if (!p) {
    p = get(`editions/${lang}-${book}/sections/${sec}.min.json`).catch(() =>
      get(`editions/${lang}-${book}/sections/${sec}.json`),
    );
    p.catch(() => mem.delete(k));
    mem.set(k, p);
  }
  return p;
}

/** Hadis raqamidan bo'limni topish (Muslim uchun Abdulboqiy raqami — arabcha raqam) */
export function sectionOf(book: string, num: number): number | null {
  const b = bookInfo(book);
  if (!b) return null;
  const useAr = book === "muslim";
  for (const s of b.sections) {
    const lo = useAr ? s[4] : s[2];
    const hi = useAr ? s[5] : s[3];
    if (num >= lo && num <= hi) return s[0];
  }
  return null;
}

/** Arabcha matndan harakatlarni olib tashlab qidirish uchun normallashtirish */
export const normAr = (s: string) =>
  s
    .replace(/[ً-ٰٟۖ-ۭـ]/g, "")
    .replace(/[إأآٱ]/g, "ا")
    .replace(/ى/g, "ي")
    .replace(/ة/g, "ه");

/** API'dagi daraja nomini o'zbekchaga */
export function gradeUz(g: string) {
  const k = g.toLowerCase().replace(/[^a-z ]/g, "").trim();
  if (k.startsWith("sahih")) return "Sahih";
  if (k.startsWith("hasan sahih")) return "Hasan sahih";
  if (k.startsWith("hasan")) return "Hasan";
  if (k.startsWith("daif") || k.startsWith("dai")) return "Za\u02BCif";
  if (k.startsWith("maudu") || k.startsWith("mawdu")) return "Mavzu\u02BC";
  return g;
}
