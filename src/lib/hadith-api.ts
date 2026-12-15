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

/**
 * Service worker bo'lmagan joyda (Android ilovasi) o'qilgan bo'limlarni o'zimiz saqlaymiz —
 * keyin internetsiz ham ochiladi. PWA'da buni service worker qiladi.
 */
const CACHE = "hadith-v1";
const ownCache = () => typeof caches !== "undefined" && !navigator.serviceWorker?.controller;
const cacheKey = (path: string) => `https://hadith-api.cache/${path}`;

async function fromCache(path: string): Promise<ApiHadith[] | null> {
  if (!ownCache()) return null;
  try {
    const r = await (await caches.open(CACHE)).match(cacheKey(path));
    if (!r) return null;
    const j = await r.json();
    return tidy((j.hadiths || []) as ApiHadith[]);
  } catch {
    return null;
  }
}

/** Manbadagi ba'zi tarjimalarda qator ko'chishi «\\n» matn ko'rinishida qolgan — haqiqiy qatorga aylantiramiz */
function tidy(list: ApiHadith[]): ApiHadith[] {
  for (const h of list) if (typeof h.text === "string" && h.text.includes("\\")) h.text = h.text.replace(/(?:\\r)?\\n/g, "\n").replace(/\\"/g, "\"");
  return list;
}

async function get(path: string): Promise<ApiHadith[]> {
  const hit = await fromCache(path);
  if (hit) return hit;
  let last: unknown;
  for (const b of BASES) {
    try {
      const r = await fetch(`${b}/${path}`);
      if (!r.ok) throw new Error(String(r.status));
      const text = await r.text();
      const j = JSON.parse(text);
      if (ownCache())
        void caches
          .open(CACHE)
          .then((c) => c.put(cacheKey(path), new Response(text, { headers: { "content-type": "application/json" } })))
          .catch(() => undefined);
      return tidy((j.hadiths || []) as ApiHadith[]);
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
