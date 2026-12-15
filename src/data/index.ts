import { part1 } from "./sunnah-1";
import { part2 } from "./sunnah-2";
import { part3 } from "./sunnah-3";
import { part4 } from "./sunnah-4";
import type { Book, Grade, Hadith, Ref, Sunnah } from "./types";
import { ACTIVITIES, ALL_DAY, PRAYER_SUNNAHS, SITUATIONS } from "./activities";

export const SUNNAHS: Sunnah[] = [...part1, ...part2, ...part3, ...part4];
export const byId: Record<string, Sunnah> = Object.fromEntries(SUNNAHS.map((s) => [s.id, s]));

export const BOOK_NAMES: Record<Book, string> = {
  bukhari: "Buxoriy",
  muslim: "Muslim",
  abudawud: "Abu Dovud",
  tirmidhi: "Termiziy",
  nasai: "Nasoiy",
  ibnmajah: "Ibn Moja",
  malik: "Muvatto",
  ahmad: "Imom Ahmad",
  adab: "Buxoriy, «Al-Adab al-Mufrad»",
  quran: "Qur'oni karim",
  tabarani: "Tabaroniy",
  hakim: "Hokim, Bayhaqiy",
  nasaikubra: "Nasoiy, «as-Sunan al-Kubro»",
};

export const GRADE_NAMES: Record<Grade, string> = {
  muttafaq: "Muttafaqun alayh",
  sahih: "Sahih",
  "hasan-sahih": "Hasan sahih",
  hasan: "Hasan",
  quran: "Qur'on oyati",
};

export const GRADE_HINT: Record<Grade, string> = {
  muttafaq: "Imom Buxoriy va Imom Muslim ikkalasi rivoyat qilgan — eng yuqori ishonch darajasi",
  sahih: "Sahih — rivoyat zanjiri uzluksiz, roviylari ishonchli",
  "hasan-sahih": "Hasan sahih — muhaddislar tomonidan maqbul va ishonchli deb baholangan",
  hasan: "Hasan — maqbul, amal qilinadigan hadis",
  quran: "Qur'oni karim oyati",
};

export const refLabel = ([b, n]: Ref) => (n != null ? `${BOOK_NAMES[b]}, ${n}` : BOOK_NAMES[b]);

/** Kutubxonada (onlayn) ochiladigan kitoblar */
export const LIBRARY_BOOKS: Book[] = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik"];

export interface HadithEntry {
  h: Hadith;
  sid: string;
  /** lavha kaliti: asosiy hadis — sunnat id, qo'shimchalari — `id#n` */
  k: string;
}

/** Ilovadagi barcha hadislar (o'zbekcha tarjima bilan) */
export const APP_HADITHS: HadithEntry[] = SUNNAHS.flatMap((s) =>
  [s.hadith, ...(s.more || [])].map((h, i) => ({ h, sid: s.id, k: i ? `${s.id}#${i}` : s.id })).filter((x) => x.h.g !== "quran"),
);

export const forGender = (ids: string[], g: "m" | "f") => ids.filter((id) => byId[id] && (!byId[id].who || byId[id].who === g));

// Ishlab chiqish rejimida: faoliyatlarda ko'rsatilgan barcha sunnatlar mavjudligini tekshirish
if (import.meta.env.DEV) {
  const refs = [
    ...ACTIVITIES.flatMap((a) => a.sunnahs),
    ...ALL_DAY,
    ...Object.values(PRAYER_SUNNAHS).flat(),
    ...SITUATIONS.map((s) => s.id),
  ];
  const missing = [...new Set(refs.filter((id) => !byId[id]))];
  if (missing.length) console.warn("Topilmagan sunnatlar:", missing);
  const dup = SUNNAHS.map((s) => s.id).filter((id, i, a) => a.indexOf(id) !== i);
  if (dup.length) console.warn("Takrorlangan id:", dup);
}
