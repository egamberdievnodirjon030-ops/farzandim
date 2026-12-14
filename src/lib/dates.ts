/** Sana yordamchilari — hamisha mahalliy sana bilan ishlaydi (toISOString ishlatilmaydi). */
export const dkey = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export const parseKey = (k: string) => {
  const [y, m, d] = k.split("-").map(Number);
  return new Date(y, m - 1, d, 12);
};

export const addDays = (d: Date, n: number) => {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, 12);
  return x;
};

export const today = () => {
  const n = new Date();
  return new Date(n.getFullYear(), n.getMonth(), n.getDate(), 12);
};

export const WEEKDAYS = ["Yakshanba", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"];
export const WEEKDAYS_SHORT = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
export const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];

export const fmtDate = (d: Date) => `${d.getDate()}-${MONTHS[d.getMonth()]}`;
export const fmtLong = (d: Date) => `${WEEKDAYS[d.getDay()]}, ${d.getDate()}-${MONTHS[d.getMonth()]}`;

export const HIJRI_MONTHS = [
  "Muharram",
  "Safar",
  "Rabiul-avval",
  "Rabiul-oxir",
  "Jumodul-avval",
  "Jumodul-oxir",
  "Rajab",
  "Sha'bon",
  "Ramazon",
  "Shavvol",
  "Zulqa'da",
  "Zulhijja",
];

export interface Hijri {
  d: number;
  m: number; // 1..12
  y: number;
}

/** Hijriy sana (Ummul-Quro taqvimi, brauzerning Intl imkoniyati orqali) */
export function hijri(date: Date, adjust = 0): Hijri {
  const d = addDays(date, adjust);
  try {
    const parts = new Intl.DateTimeFormat("en-u-ca-islamic-umalqura-nu-latn", {
      day: "numeric",
      month: "numeric",
      year: "numeric",
    }).formatToParts(d);
    const get = (t: string) => parseInt(parts.find((p) => p.type === t)?.value || "0", 10);
    const r = { d: get("day"), m: get("month"), y: get("year") };
    if (r.d && r.m && r.y) return r;
  } catch {
    /* pastdagi taxminiy hisobga o'tamiz */
  }
  // Zaxira: arifmetik (Kuveyt) algoritmi
  const jd = Math.floor((d.getTime() - Date.UTC(1970, 0, 1)) / 86400000) + 2440588;
  const l0 = jd - 1948440 + 10632;
  const n = Math.floor((l0 - 1) / 10631);
  const l1 = l0 - 10631 * n + 354;
  const j = Math.floor((10985 - l1) / 5316) * Math.floor((50 * l1) / 17719) + Math.floor(l1 / 5670) * Math.floor((43 * l1) / 15238);
  const l2 = l1 - Math.floor((30 - j) / 15) * Math.floor((17719 * j) / 50) - Math.floor(j / 16) * Math.floor((15238 * j) / 43) + 29;
  const m = Math.floor((24 * l2) / 709);
  return { d: l2 - Math.floor((709 * m) / 24), m, y: 30 * n + j - 30 };
}

export const fmtHijri = (h: Hijri) => `${h.d} ${HIJRI_MONTHS[h.m - 1]} ${h.y}`;
