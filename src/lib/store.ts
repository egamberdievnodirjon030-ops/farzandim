import { useEffect, useState } from "preact/hooks";
import type { CategoryId } from "../data/types";
import type { PrayerKey } from "./prayer";

export interface PlanItem {
  id: string;
  act: string;
  time: string;
  note?: string;
  sunnahs: string[];
}

export interface Profile {
  name: string;
  gender: "m" | "f";
  city: string;
  lat: number;
  lng: number;
  tz: number;
  cityName: string;
  wake: string;
  sleep: string;
  life: "ish" | "oqish" | "uy";
  focus: CategoryId[];
  onboarded: boolean;
}

export interface Settings {
  theme: "auto" | "light" | "dark";
  translit: boolean;
  arSize: number;
  showPrayers: boolean;
  method: string;
  asr: "hanafi" | "shafii";
  offsets: Partial<Record<PrayerKey, number>>;
  hijriAdjust: number;
  hadithLang: "rus" | "eng";
  motion: boolean;
  /** sahnaga mos tabiat ovozlari */
  sound: boolean;
  soundVol: number;
  /** namoz vaqtida azon (ilova ochiq turganda) */
  adhan: boolean;
  adhanPrayers: Partial<Record<PrayerKey, boolean>>;
  muezzin: string;
  fajrMuezzin: string;
  adhanVol: number;
  /** tasbeh donalari: zaytun yog'ochi, aqiq, kahrabo, feruza */
  stone: "yogoch" | "aqiq" | "kahrabo" | "feruza";
  /** dona urilgan ovoz */
  beadSound: boolean;
  /** mushaf varag'i ovozi */
  pageSound: boolean;
  /** tilovatni tekshirish: yoddan o'qish; talaffuz va tajvid ham */
  reciteHeart: boolean;
  reciteTajwid: boolean;
}

export interface State {
  v: 1;
  profile: Profile;
  settings: Settings;
  plans: Record<string, PlanItem[]>;
  /** done[sana][kalit] = vaqt belgisi. Kalit: `${rejaId}:${sunnatId}` | `d:${id}` | `s:${id}` | `p:${namoz}:${id}` | `x:${id}` */
  done: Record<string, Record<string, number>>;
  favs: string[];
  tasbih: Record<string, number>;
  bookmarks: string[];
  /** mushaf: oxirgi sahifa, xatcho'plar, kunlik o'qilgan sahifalar soni */
  quran: { page: number; marks: number[]; read: Record<string, number> };
  /** kun davomidagi eslatmalar */
  care: CareState;
  /** «Bir kun» o'yini: qaysi sahnada to'xtagani, qo'lidagi narsalar va kun zanjiri */
  kun: Kun;
}

export interface Kin {
  id: string;
  name: string;
  tel?: string;
  /** necha kunda bir gaplashish */
  days: number;
  /** oxirgi marta (0 — hali belgilanmagan) */
  last: number;
}

export interface CareState {
  /** «Hozir nima bilan bandsiz?» — har necha daqiqada */
  ask: { on: boolean; every: number };
  /** ijtimoiy tarmoqda uzluksiz o'tirish chegarasi, daqiqa; apps: null — hammasi */
  social: { on: boolean; limit: number; apps: string[] | null };
  kin: { on: boolean; time: string; people: Kin[] };
  places: { on: boolean };
}

export interface Kun {
  /** hozirgi sahna (bo'sh — boshlanmagan) */
  at: string;
  bag: Record<string, number>;
  /** sabab va oqibat: [sahna, matn] */
  links: [string, string][];
  /** necha marta oxirigacha yashalgan */
  runs: number;
}

const KEY = "ihyo-state-v1";

export const defaultState = (): State => ({
  v: 1,
  profile: {
    name: "",
    gender: "m",
    city: "toshkent",
    lat: 41.2995,
    lng: 69.2401,
    tz: 5,
    cityName: "Toshkent",
    wake: "05:00",
    sleep: "22:30",
    life: "ish",
    focus: [],
    onboarded: false,
  },
  settings: {
    theme: "auto",
    translit: true,
    arSize: 26,
    showPrayers: true,
    method: "uz",
    asr: "hanafi",
    offsets: {},
    hijriAdjust: 0,
    hadithLang: "rus",
    motion: true,
    sound: false,
    soundVol: 0.65,
    adhan: true,
    adhanPrayers: {},
    muezzin: "alafasy",
    fajrMuezzin: "fajr-chebae",
    adhanVol: 1,
    stone: "yogoch",
    beadSound: true,
    pageSound: true,
    reciteHeart: false,
    reciteTajwid: false,
  },
  plans: {},
  done: {},
  favs: [],
  tasbih: {},
  bookmarks: [],
  quran: { page: 1, marks: [], read: {} },
  care: {
    ask: { on: true, every: 120 },
    social: { on: false, limit: 30, apps: null },
    kin: { on: true, time: "18:30", people: [] },
    places: { on: false },
  },
  kun: { at: "", bag: {}, links: [], runs: 0 },
});

/** Saqlangan JSON dan holat (yangi sozlamalar standart qiymat bilan to'ldiriladi) */
export function parseState(raw: string): State {
  const base = defaultState();
  const s = JSON.parse(raw) as Partial<State>;
  return {
    ...base,
    ...s,
    profile: { ...base.profile, ...(s.profile || {}) },
    settings: { ...base.settings, ...(s.settings || {}) },
    quran: { ...base.quran, ...(s.quran || {}) },
    care: {
      ask: { ...base.care.ask, ...s.care?.ask },
      social: { ...base.care.social, ...s.care?.social },
      kin: { ...base.care.kin, ...s.care?.kin },
      places: { ...base.care.places, ...s.care?.places },
    },
    kun: { ...base.kun, ...(s.kun || {}) },
  } as State;
}

function load(): State {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? parseState(raw) : defaultState();
  } catch {
    return defaultState();
  }
}

/** Saqlangan vaqt (ilova ichidagi zaxira nusxa bilan solishtirish uchun) */
export const savedAt = () => {
  try {
    return Number(localStorage.getItem(KEY + "-ts")) || 0;
  } catch {
    return 0;
  }
};

/** Android ilovasida holat qo'shimcha ravishda qurilma xotirasiga ham yoziladi */
let persistHook: ((json: string, ts: number) => void) | null = null;
export const setPersistHook = (f: (json: string, ts: number) => void) => {
  persistHook = f;
};

function persist() {
  const json = JSON.stringify(state);
  const ts = Date.now();
  try {
    localStorage.setItem(KEY, json);
    localStorage.setItem(KEY + "-ts", String(ts));
  } catch {
    /* xotira mavjud emas — ilova baribir ishlaydi */
  }
  persistHook?.(json, ts);
}

let state: State = load();
const subs = new Set<() => void>();
let saveTimer: number | undefined;

export const getState = () => state;
export const onState = (f: () => void) => {
  subs.add(f);
  return () => void subs.delete(f);
};

export function setState(fn: (s: State) => State | void) {
  // Eski Android WebView'larda structuredClone yo'q — holat oddiy JSON, shuning uchun JSON nusxa yetarli
  const draft: State = typeof structuredClone === "function" ? structuredClone(state) : JSON.parse(JSON.stringify(state));
  const r = fn(draft);
  state = (r as State) || draft;
  subs.forEach((f) => f());
  clearTimeout(saveTimer);
  saveTimer = window.setTimeout(persist, 150);
}

export function replaceState(s: State) {
  state = s;
  subs.forEach((f) => f());
  persist();
}

export function useStore<T>(sel: (s: State) => T): T {
  const [, force] = useState(0);
  useEffect(() => {
    const f = () => force((x) => x + 1);
    subs.add(f);
    return () => {
      subs.delete(f);
    };
  }, []);
  return sel(state);
}

/* ─────────── Amallar ─────────── */

export const uid = () => Math.random().toString(36).slice(2, 9);

export function toggleDone(date: string, key: string, on?: boolean) {
  setState((s) => {
    const day = (s.done[date] ||= {});
    const want = on ?? !day[key];
    if (want) day[key] = Date.now();
    else delete day[key];
    if (!Object.keys(day).length) delete s.done[date];
  });
}

export const isDone = (s: State, date: string, key: string) => !!s.done[date]?.[key];

export function toggleFav(id: string) {
  setState((s) => {
    s.favs = s.favs.includes(id) ? s.favs.filter((x) => x !== id) : [id, ...s.favs];
  });
}

export function toggleBookmark(id: string) {
  setState((s) => {
    s.bookmarks = s.bookmarks.includes(id) ? s.bookmarks.filter((x) => x !== id) : [id, ...s.bookmarks];
  });
}

export function addTasbih(id: string, n = 1) {
  setState((s) => {
    s.tasbih[id] = (s.tasbih[id] || 0) + n;
  });
}

export function savePlan(date: string, items: PlanItem[]) {
  setState((s) => {
    const sorted = [...items].sort((a, b) => a.time.localeCompare(b.time));
    if (sorted.length) s.plans[date] = sorted;
    else delete s.plans[date];
  });
}
