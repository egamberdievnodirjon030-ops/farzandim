/**
 * Azon: yuklab olish (va qurilmada saqlash), ijro, namoz vaqtida avtomatik yangrash.
 *
 * Brauzer cheklovi: veb-ilova yopiq yoki telefon qulflangan paytda ovoz chiqara olmaydi —
 * azon ilova ochiq turganda vaqti kirishi bilan yangraydi.
 */
import { useEffect, useState } from "preact/hooks";
import { CUSTOM_ID, muezzinById } from "../data/adhan";
import { dkey, today } from "./dates";
import { setDuck } from "./ambience";
import { whyFailed, type NetFail } from "./net";
import { isNative, Native, type AdhanItem } from "./native";
import { nowMin, timesFor } from "./planner";
import { fmt, PRAYER_NAMES, type PrayerKey } from "./prayer";
import { getState, useStore, type State } from "./store";

export type AdhanPrayer = Exclude<PrayerKey, "sunrise">;
export const ADHAN_PRAYERS: AdhanPrayer[] = ["fajr", "dhuhr", "asr", "maghrib", "isha"];

const BASES = ["https://cdn.jsdelivr.net/gh/abodehq/Athan-MP3@master/Sounds/", "https://raw.githubusercontent.com/abodehq/Athan-MP3/master/Sounds/"];

/* ─────────────── Qurilmadagi saqlash (IndexedDB) ─────────────── */

let dbp: Promise<IDBDatabase> | null = null;
function db() {
  if (!dbp)
    dbp = new Promise((res, rej) => {
      const r = indexedDB.open("ihyo-audio", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("files");
      r.onsuccess = () => res(r.result);
      r.onerror = () => rej(r.error);
    });
  return dbp;
}
async function idb<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest): Promise<T> {
  const d = await db();
  return new Promise((res, rej) => {
    const q = fn(d.transaction("files", mode).objectStore("files"));
    q.onsuccess = () => res(q.result as T);
    q.onerror = () => rej(q.error);
  });
}
const idbGet = (k: string) => idb<Blob | undefined>("readonly", (s) => s.get(k)).catch(() => undefined);
const idbPut = (k: string, v: Blob) => idb("readwrite", (s) => s.put(v, k)).catch(() => undefined);
const idbDel = (k: string) => idb("readwrite", (s) => s.delete(k)).catch(() => undefined);

/** Qurilma xotirasi (IndexedDB) yopiq oynalarda o'z azoningiz shu sessiya davomida xotirada turadi */
let memCustom: Blob | null = null;
export const isSaved = async (id: string) => (id === CUSTOM_ID && !!memCustom) || !!(await idbGet(id === CUSTOM_ID ? CUSTOM_ID : "m:" + id));
export async function saveCustom(f: Blob) {
  memCustom = f;
  await idbPut(CUSTOM_ID, f);
  // Android ilovasi faylning yangilanganini bilishi uchun
  try {
    localStorage.setItem("ihyo-custom-ver", String(Date.now()));
  } catch {
    /* e'tiborsiz */
  }
  syncNativeAdhan();
}
export const removeCustom = () => {
  memCustom = null;
  return idbDel(CUSTOM_ID);
};

async function getBlob(id: string): Promise<Blob> {
  if (id === CUSTOM_ID) {
    const b = memCustom || (await idbGet(CUSTOM_ID));
    if (b) return b;
    throw new Error("custom");
  }
  const key = "m:" + id;
  const cached = await idbGet(key);
  if (cached) return cached;
  const m = muezzinById[id] || muezzinById.alafasy;
  for (const base of BASES) {
    try {
      const r = await fetch(base + encodeURIComponent(m.file));
      if (!r.ok) continue;
      const b = await r.blob();
      if (b.size < 20000) continue;
      void idbPut(key, b);
      return b;
    } catch {
      /* keyingi manba */
    }
  }
  throw new Error("load");
}

/* ─────────────── Ijro ─────────────── */

export interface AdhanState {
  /** to'liq ekran oynasi ochiqmi */
  open: boolean;
  prayer: AdhanPrayer | null;
  muezzin: string;
  /** "native": azonni Android ilovasining o'zi yangratmoqda (ilova yopiq paytda boshlangan) */
  status: "idle" | "loading" | "playing" | "paused" | "ended" | "blocked" | "error" | "native";
  /** yuklab bo'lmaganda — sababi ("custom": o'z faylingiz topilmadi) */
  why: NetFail | "custom" | null;
  t: number;
  dur: number;
}
let S: AdhanState = { open: false, prayer: null, muezzin: "alafasy", status: "idle", why: null, t: 0, dur: 0 };
const subs = new Set<() => void>();
const set = (p: Partial<AdhanState>) => {
  S = { ...S, ...p };
  subs.forEach((f) => f());
};
export const adhanState = () => S;
export function useAdhan() {
  const [, force] = useState(0);
  useEffect(() => {
    const f = () => force((x) => x + 1);
    subs.add(f);
    return () => void subs.delete(f);
  }, []);
  return S;
}

let el: HTMLAudioElement | null = null;
let url = "";
let unlocked = false;
let unlocking = false;
let token = 0;
/** joriy yozuvning tenglashtirish koeffitsienti */
let gain = 1;
const applyVolume = () => {
  if (el) el.volume = Math.max(0, Math.min(1, (getState().settings.adhanVol ?? 1) * gain));
};

function audio() {
  if (!el) {
    el = new Audio();
    el.preload = "auto";
    el.addEventListener("timeupdate", () => set({ t: el!.currentTime, dur: isFinite(el!.duration) ? el!.duration : S.dur }));
    el.addEventListener("loadedmetadata", () => set({ dur: isFinite(el!.duration) ? el!.duration : 0 }));
    el.addEventListener("ended", () => {
      setDuck(false);
      set({ status: "ended" });
    });
    el.addEventListener("pause", () => {
      if (unlocking) return;
      if (S.status === "playing") set({ status: "paused" });
      setDuck(false);
    });
    el.addEventListener("play", () => {
      if (unlocking) return;
      unlocked = true;
      setDuck(true);
      set({ status: "playing" });
    });
  }
  return el;
}

/** Bir soniyalik jimlik (iOS'da ovozni "ochish" uchun) */
function silence() {
  const sr = 8000;
  const n = sr / 10;
  const b = new DataView(new ArrayBuffer(44 + n * 2));
  const w = (o: number, s: string) => [...s].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  w(0, "RIFF");
  b.setUint32(4, 36 + n * 2, true);
  w(8, "WAVE");
  w(12, "fmt ");
  b.setUint32(16, 16, true);
  b.setUint16(20, 1, true);
  b.setUint16(22, 1, true);
  b.setUint32(24, sr, true);
  b.setUint32(28, sr * 2, true);
  b.setUint16(32, 2, true);
  b.setUint16(34, 16, true);
  w(36, "data");
  b.setUint32(40, n * 2, true);
  return URL.createObjectURL(new Blob([b.buffer], { type: "audio/wav" }));
}

/** Foydalanuvchi birinchi bosganda audio elementni "ochib" qo'yamiz — keyin azon o'zi yangray oladi */
export function unlockAdhan() {
  if (unlocked) return;
  const a = audio();
  // Azon allaqachon yuklangan bo'lsa — uni almashtirmaymiz (o'sha bosishning o'zi uni yangratadi)
  if (a.src || S.status !== "idle") return;
  const s = silence();
  unlocking = true;
  a.src = s;
  a.play()
    .then(() => {
      unlocked = true;
      if (a.src === s) a.pause();
    })
    .catch(() => undefined)
    .finally(() => {
      if (a.src === s) unlocking = false;
      URL.revokeObjectURL(s);
    });
}

export function muezzinFor(prayer: AdhanPrayer | null) {
  const se = getState().settings;
  return prayer === "fajr" ? se.fajrMuezzin || se.muezzin : se.muezzin;
}

/**
 * Azonni boshlash.
 * `overlay` — to'liq ekran oynasini (azon kalimalari va javoblari bilan) ochish.
 */
export async function playAdhan(prayer: AdhanPrayer | null, opts: { muezzin?: string; overlay?: boolean } = {}) {
  const id = opts.muezzin || muezzinFor(prayer);
  const my = ++token;
  const a = audio();
  a.pause();
  set({ open: (opts.overlay ?? true) || S.open, prayer, muezzin: id, status: "loading", why: null, t: 0, dur: 0 });
  let blob: Blob;
  try {
    blob = await getBlob(id);
  } catch {
    const why = id === CUSTOM_ID ? "custom" : await whyFailed();
    if (my === token) set({ status: "error", why });
    return;
  }
  if (my !== token) return;
  if (url) URL.revokeObjectURL(url);
  url = URL.createObjectURL(blob);
  unlocking = false;
  a.src = url;
  gain = id === CUSTOM_ID ? 1 : (muezzinById[id]?.gain ?? 1);
  applyVolume();
  try {
    await a.play();
  } catch {
    if (my === token) set({ status: "blocked" });
  }
}

export function resumeAdhan() {
  const a = audio();
  if (S.status === "ended") a.currentTime = 0;
  void a.play().catch(() => set({ status: "blocked" }));
}
export function pauseAdhan() {
  audio().pause();
}
export function stopAdhan() {
  if (S.status === "native") void Native.stopAdhan().catch(() => undefined);
  token++;
  const a = audio();
  a.pause();
  setDuck(false);
  set({ status: "idle", t: 0 });
}
export function closeAdhan() {
  stopAdhan();
  set({ open: false });
}
export const setAdhanVolume = (v: number) => {
  if (el) el.volume = Math.max(0, Math.min(1, v * gain));
};

/* ─────────────── Namoz vaqtida ─────────────── */

const PLAYED = "ihyo-adhan-played";
function played(dk: string): string[] {
  try {
    const o = JSON.parse(localStorage.getItem(PLAYED) || "{}");
    return o.d === dk ? o.p || [] : [];
  } catch {
    return [];
  }
}
function markPlayed(dk: string, p: string) {
  try {
    localStorage.setItem(PLAYED, JSON.stringify({ d: dk, p: [...played(dk), p] }));
  } catch {
    /* e'tiborsiz */
  }
}

/** Namoz vaqti kirgan bo'lsa (3 daqiqa ichida) — azonni boshlaydi */
export function checkAdhan(now = new Date()) {
  const st = getState();
  if (!st.settings.adhan || !st.profile.onboarded) return;
  // Android ilovasida vaqtni budilnik kuzatadi (ilova ochiq bo'lsa, u bizga xabar beradi)
  if (isNative && !nativeBroken) return;
  const t = timesFor(now, st);
  const m = nowMin(st, now);
  const dk = dkey(today());
  for (const k of ADHAN_PRAYERS) {
    if (st.settings.adhanPrayers?.[k] === false) continue;
    if (m >= t[k] && m < t[k] + 3 && !played(dk).includes(k)) {
      markPlayed(dk, k);
      void playAdhan(k, { overlay: true });
      return;
    }
  }
}

/* ─────────────── Android ilovasi: ilova yopiq bo'lsa ham azon ─────────────── */

/** Android budilnigiga ulanib bo'lmadi — azonni ilovaning o'zi kuzatadi */
let nativeBroken = false;
let syncTimer: ReturnType<typeof setTimeout> | undefined;

/** Shahar vaqti bo'yicha keyingi kunlarning azon vaqtlari (epoch, ms) */
export function adhanSchedule(st: State, days = 30, now = Date.now()): AdhanItem[] {
  const tz = st.profile.tz;
  // Qurilma soat mintaqasidan qat'i nazar, shahardagi bugungi sana
  const c = new Date(now + new Date(now).getTimezoneOffset() * 60000 + tz * 3600000);
  const out: AdhanItem[] = [];
  for (let i = 0; i < days; i++) {
    const d = new Date(c.getFullYear(), c.getMonth(), c.getDate() + i, 12);
    const t = timesFor(d, st);
    const day0 = Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - tz * 3600000;
    for (const k of ADHAN_PRAYERS) {
      if (st.settings.adhanPrayers?.[k] === false) continue;
      const at = day0 + t[k] * 60000;
      if (at <= now + 20000) continue;
      out.push({ at, prayer: k, title: `${PRAYER_NAMES[k]} azoni`, body: `Namoz vaqti kirdi · ${fmt(t[k])}` });
    }
  }
  return out;
}

const blobB64 = (b: Blob) =>
  new Promise<string>((res, rej) => {
    const r = new FileReader();
    r.onload = () => res(String(r.result).replace(/^data:[^,]*,/, ""));
    r.onerror = () => rej(r.error);
    r.readAsDataURL(b);
  });

const soundId = (id: string) => {
  if (id !== CUSTOM_ID) return id;
  try {
    return `${CUSTOM_ID}@${localStorage.getItem("ihyo-custom-ver") || "0"}`;
  } catch {
    return CUSTOM_ID;
  }
};

async function doSync() {
  const st = getState();
  const se = st.settings;
  try {
    if (!se.adhan || !st.profile.onboarded) {
      await Native.cancelAdhan();
      return;
    }
    const status = await Native.scheduleAdhan({ items: adhanSchedule(st), volume: se.adhanVol ?? 1 });
    nativeBroken = false;
    // Birinchi marta: bildirishnomaga ruxsat so'raymiz (Android 13+)
    if (status.notifications.startsWith("prompt") && !localStorage.getItem("ihyo-notif-asked")) {
      localStorage.setItem("ihyo-notif-asked", "1");
      await Native.requestNotifications().catch(() => undefined);
    }
    // Tanlangan muazzinlar yozuvi qurilmaga ko'chiriladi (budilnik ularni internetsiz yangratadi)
    const want = { main: se.muezzin, fajr: muezzinFor("fajr") };
    for (const slot of ["main", "fajr"] as const) {
      const id = want[slot];
      if (status.sounds[slot] === soundId(id)) continue;
      try {
        const b = await getBlob(id);
        await Native.saveSound({ slot, id: soundId(id), gain: id === CUSTOM_ID ? 1 : (muezzinById[id]?.gain ?? 1), data: await blobB64(b) });
      } catch {
        /* internet yo'q — keyingi ochilishda */
      }
    }
  } catch {
    nativeBroken = true;
  }
}

/** Android yangratayotgan azonni to'xtatish */
export function stopNativeAdhan() {
  void Native.stopAdhan().catch(() => undefined);
  set({ status: "ended" });
}

/** Azon jadvalini Android budilnigiga yuborish (sozlamalar o'zgarganda, ilova ochilganda) */
export function syncNativeAdhan() {
  if (!isNative) return;
  clearTimeout(syncTimer);
  syncTimer = setTimeout(() => void doSync(), 700);
}

/** Android'dan kelgan xabarlar */
async function listenNative() {
  const openFromNotification = (d: { prayer?: string; playing?: boolean }) => {
    const p = d.prayer as AdhanPrayer | undefined;
    if (!p || !ADHAN_PRAYERS.includes(p)) return;
    markPlayed(dkey(today()), p);
    set({ open: true, prayer: p, muezzin: muezzinFor(p), status: d.playing ? "native" : "ended", why: null, t: 0, dur: 0 });
  };
  // Ilova ochiq turganda namoz vaqti kirdi — azon ilovaning o'zida (kalimalar bilan) yangraydi
  await Native.addListener("adhan", (d) => {
    const p = d.prayer as AdhanPrayer | undefined;
    if (!p || !ADHAN_PRAYERS.includes(p)) return;
    markPlayed(dkey(today()), p);
    void playAdhan(p, { overlay: true });
  });
  await Native.addListener("adhanOpen", openFromNotification);
  await Native.addListener("adhanEnded", () => {
    if (S.status === "native") set({ status: "ended" });
  });
  const l = await Native.consumeLaunch().catch(() => ({}) as { prayer?: string });
  if (l.prayer) openFromNotification(l);
  const { App } = await import("@capacitor/app");
  // azon yangrab turganda ilova belgisidan (bildirishnomadan emas) ochilsa ham azon oynasi chiqsin
  const ringing = async () => {
    const s = await Native.status().catch(() => null);
    if (s?.playing && s.ringing && !S.open) openFromNotification({ prayer: s.ringing, playing: true });
  };
  if (!l.prayer) void ringing();
  await App.addListener("resume", () => {
    syncNativeAdhan();
    // bildirishnomadan kelgan bo'lsa, uning xabari birinchi yetib keladi
    setTimeout(() => void ringing(), 400);
  });
}

/** Ilova ochiq turganda vaqtni kuzatib turadi */
export function useAdhanClock() {
  const sig = useStore((s) =>
    JSON.stringify([
      s.settings.adhan,
      s.settings.adhanPrayers,
      s.settings.muezzin,
      s.settings.fajrMuezzin,
      s.settings.adhanVol,
      s.settings.method,
      s.settings.asr,
      s.settings.offsets,
      s.profile.lat,
      s.profile.lng,
      s.profile.tz,
      s.profile.onboarded,
    ]),
  );
  useEffect(syncNativeAdhan, [sig]);
  useEffect(() => {
    if (isNative) void listenNative();
  }, []);
  useEffect(() => {
    const tick = () => checkAdhan();
    tick();
    const t = setInterval(tick, 10000);
    const vis = () => !document.hidden && tick();
    document.addEventListener("visibilitychange", vis);
    const EV = ["click", "touchend", "keydown"] as const;
    const un = () => {
      unlockAdhan();
      EV.forEach((e) => window.removeEventListener(e, un, true));
    };
    EV.forEach((e) => window.addEventListener(e, un, true));
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", vis);
      EV.forEach((e) => window.removeEventListener(e, un, true));
    };
  }, []);
}
