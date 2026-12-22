/**
 * Namoz vaqtlarini astronomik hisoblash (PrayTimes.org algoritmi asosida, internetsiz ishlaydi).
 * Natija — shahar mahalliy vaqtidagi daqiqalar (0–1440).
 */
export type PrayerKey = "fajr" | "sunrise" | "dhuhr" | "asr" | "maghrib" | "isha";

export interface Method {
  id: string;
  name: string;
  fajr: number;
  isha: number;
}

export const METHODS: Method[] = [
  { id: "uz", name: "O'zbekiston", fajr: 15, isha: 15 },
  { id: "mwl", name: "Musulmon olami ligasi", fajr: 18, isha: 17 },
  { id: "karachi", name: "Karachi", fajr: 18, isha: 18 },
  { id: "egypt", name: "Misr", fajr: 19.5, isha: 17.5 },
  { id: "isna", name: "Shimoliy Amerika (ISNA)", fajr: 15, isha: 15 },
  { id: "makkah", name: "Ummul-Quro", fajr: 18.5, isha: -90 },
];

/** «Bomdod 15°, xufton 15°» — usulning burchaklari */
export const methodHint = (id: string) => {
  const m = METHODS.find((x) => x.id === id) || METHODS[0];
  const d = (n: number) => String(n).replace(".", ",") + "°";
  return `Bomdod ${d(m.fajr)}, xufton ${m.isha < 0 ? `shomdan ${-m.isha} daqiqa keyin` : d(m.isha)}`;
};

export const PRAYER_NAMES: Record<PrayerKey, string> = {
  fajr: "Bomdod",
  sunrise: "Quyosh chiqishi",
  dhuhr: "Peshin",
  asr: "Asr",
  maghrib: "Shom",
  isha: "Xufton",
};

const DEG = Math.PI / 180;
const sin = (d: number) => Math.sin(d * DEG);
const cos = (d: number) => Math.cos(d * DEG);
const tan = (d: number) => Math.tan(d * DEG);
const asin = (x: number) => Math.asin(x) / DEG;
const acos = (x: number) => Math.acos(x) / DEG;
const atan2 = (y: number, x: number) => Math.atan2(y, x) / DEG;
const acot = (x: number) => Math.atan(1 / x) / DEG;
const fix = (a: number, b: number) => {
  a = a - b * Math.floor(a / b);
  return a < 0 ? a + b : a;
};

function julian(y: number, m: number, d: number) {
  if (m <= 2) {
    y -= 1;
    m += 12;
  }
  const A = Math.floor(y / 100);
  const B = 2 - A + Math.floor(A / 4);
  return Math.floor(365.25 * (y + 4716)) + Math.floor(30.6001 * (m + 1)) + d + B - 1524.5;
}

function sunPos(jd: number) {
  const D = jd - 2451545.0;
  const g = fix(357.529 + 0.98560028 * D, 360);
  const q = fix(280.459 + 0.98564736 * D, 360);
  const L = fix(q + 1.915 * sin(g) + 0.02 * sin(2 * g), 360);
  const e = 23.439 - 0.00000036 * D;
  const RA = atan2(cos(e) * sin(L), cos(L)) / 15;
  const eqt = q / 15 - fix(RA, 24);
  const decl = asin(sin(e) * sin(L));
  return { decl, eqt };
}

export interface PrayerOptions {
  lat: number;
  lng: number;
  tz: number;
  method: string;
  asr: "hanafi" | "shafii";
  offsets?: Partial<Record<PrayerKey, number>>;
}

export function prayerTimes(date: Date, o: PrayerOptions): Record<PrayerKey, number> {
  const m = METHODS.find((x) => x.id === o.method) || METHODS[0];
  const jd = julian(date.getFullYear(), date.getMonth() + 1, date.getDate()) - o.lng / (15 * 24);
  const lat = o.lat;

  const midDay = (t: number) => fix(12 - sunPos(jd + t).eqt, 24);
  const angleTime = (angle: number, t: number, ccw = false) => {
    const decl = sunPos(jd + t).decl;
    const noon = midDay(t);
    const T = acos((-sin(angle) - sin(decl) * sin(lat)) / (cos(decl) * cos(lat))) / 15;
    return noon + (ccw ? -T : T);
  };
  const asrTime = (factor: number, t: number) => {
    const decl = sunPos(jd + t).decl;
    const angle = -acot(factor + tan(Math.abs(lat - decl)));
    return angleTime(angle, t);
  };

  // boshlang'ich taxminlar (soat / 24)
  const t = { fajr: 5, sunrise: 6, dhuhr: 12, asr: 13, sunset: 18, isha: 18 };
  const p = (h: number) => h / 24;
  const fajr = angleTime(m.fajr, p(t.fajr), true);
  const sunrise = angleTime(0.833, p(t.sunrise), true);
  const dhuhr = midDay(p(t.dhuhr));
  const asr = asrTime(o.asr === "hanafi" ? 2 : 1, p(t.asr));
  const sunset = angleTime(0.833, p(t.sunset));
  let isha = m.isha < 0 ? sunset + -m.isha / 60 : angleTime(m.isha, p(t.isha));

  // Yuqori kengliklar uchun tuzatish (tun ulushi usuli)
  const night = 24 - (sunset - sunrise);
  let f = fajr;
  const fajrMax = sunrise - (m.fajr / 60) * night;
  if (!Number.isFinite(f) || sunrise - f > (m.fajr / 60) * night) f = fajrMax;
  if (m.isha > 0) {
    const ishaMax = sunset + (m.isha / 60) * night;
    if (!Number.isFinite(isha) || isha - sunset > (m.isha / 60) * night) isha = ishaMax;
  }

  const adj = o.tz - o.lng / 15;
  const off = o.offsets || {};
  const toMin = (h: number, k: PrayerKey) => Math.round(fix((h + adj) * 60, 1440) + (off[k] || 0));
  return {
    fajr: toMin(f, "fajr"),
    sunrise: toMin(sunrise, "sunrise"),
    dhuhr: toMin(dhuhr + 1 / 60, "dhuhr"),
    asr: toMin(asr, "asr"),
    maghrib: toMin(sunset + 1 / 60, "maghrib"),
    isha: toMin(isha, "isha"),
  };
}

export const fmt = (min: number) => {
  const h = Math.floor(min / 60) % 24;
  const mm = Math.floor(min % 60);
  return `${String(h).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
};

export const toMin = (hhmm: string) => {
  const [h, m] = hhmm.split(":").map(Number);
  return (h || 0) * 60 + (m || 0);
};
