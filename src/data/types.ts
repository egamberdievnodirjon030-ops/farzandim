export type CategoryId =
  | "tong"
  | "poklik"
  | "namoz"
  | "zikr"
  | "taom"
  | "kiyim"
  | "uy"
  | "uyqu"
  | "muomala"
  | "oila"
  | "safar"
  | "ish"
  | "juma"
  | "roza"
  | "sadaqa"
  | "salomatlik"
  | "tabiat"
  | "qalb";

export type SceneId =
  | "dawn"
  | "day"
  | "dusk"
  | "night"
  | "water"
  | "masjid"
  | "meal"
  | "drink"
  | "miswak"
  | "clothing"
  | "home"
  | "journey"
  | "market"
  | "rain"
  | "garden"
  | "quran"
  | "family"
  | "health"
  | "study"
  | "road"
  | "moon"
  | "friday"
  | "sleep"
  | "sport"
  | "animals";

/** Kun vaqti — sahna osmoni, yorug'ligi va chiroqlari shunga qarab o'zgaradi */
export type Tod = "fajr" | "morning" | "noon" | "asr" | "maghrib" | "isha";

/** Hadis manbasi kitoblari */
export type Book =
  | "bukhari"
  | "muslim"
  | "abudawud"
  | "tirmidhi"
  | "nasai"
  | "ibnmajah"
  | "malik"
  | "ahmad"
  | "adab"
  | "quran"
  | "tabarani"
  | "hakim"
  | "nasaikubra";

/** [kitob, raqam] — raqam Muhammad Fuod Abdulboqiy (Muslim) va sunnah.com raqamlanishi bo'yicha */
export type Ref = [Book, (number | string)?];

/** muttafaq — Buxoriy va Muslim ikkalasi rivoyat qilgan */
export type Grade = "muttafaq" | "sahih" | "hasan-sahih" | "hasan" | "quran";

export interface Hadith {
  ar: string;
  uz: string;
  by?: string;
  refs: Ref[];
  g: Grade;
}

export interface Dua {
  ar: string;
  tr: string;
  uz: string;
  n?: number;
}

export interface Sunnah {
  id: string;
  title: string;
  cat: CategoryId;
  scene: SceneId;
  short: string;
  steps: string[];
  hadith: Hadith;
  more?: Hadith[];
  dua?: Dua;
  virtue: string;
  seerah?: string;
  tip?: string;
  /** faqat erkaklar (m) yoki ayollar (f) uchun */
  who?: "m" | "f";
  /** tasbeh hisoblagichi bosqichlari, masalan [33,33,34] */
  count?: number[];
  /** bajarish uchun taxminiy daqiqa */
  min?: number;
}
