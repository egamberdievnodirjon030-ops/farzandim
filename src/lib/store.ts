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
  },
  plans: {},
  done: {},
  favs: [],
  tasbih: {},
  bookmarks: [],
});

function load(): State {
  const base = defaultState();
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return base;
    const s = JSON.parse(raw) as Partial<State>;
    return {
      ...base,
      ...s,
      profile: { ...base.profile, ...(s.profile || {}) },
      settings: { ...base.settings, ...(s.settings || {}) },
    } as State;
  } catch {
    return base;
  }
}

let state: State = load();
const subs = new Set<() => void>();
let saveTimer: number | undefined;

export const getState = () => state;

export function setState(fn: (s: State) => State | void) {
  const draft = structuredClone(state);
  const r = fn(draft);
  state = (r as State) || draft;
  subs.forEach((f) => f());
  clearTimeout(saveTimer);
  saveTimer = window.setTimeout(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      /* xotira mavjud emas — ilova baribir ishlaydi */
    }
  }, 150);
}

export function replaceState(s: State) {
  state = s;
  subs.forEach((f) => f());
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* e'tiborsiz */
  }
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
