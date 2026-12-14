import { actById, ALL_DAY, PRAYER_SUNNAHS } from "../data/activities";
import { byId, forGender } from "../data/index";
import { catById } from "../data/meta";
import type { SceneId, Tod } from "../data/types";
import { addDays, dkey, hijri, type Hijri } from "./dates";
import { fmt, PRAYER_NAMES, prayerTimes, toMin, type PrayerKey } from "./prayer";
import { uid, type PlanItem, type State } from "./store";

export interface Entry {
  key: string;
  kind: "plan" | "prayer";
  time: number;
  title: string;
  icon: string;
  scene: SceneId;
  /** kun vaqti — sahna shunga qarab o'zgaradi */
  tod: Tod;
  sunnahs: string[];
  /** bajarilganlik kaliti prefiksi: `${prefix}${sunnatId}` */
  prefix: string;
  note?: string;
  item?: PlanItem;
  prayer?: PrayerKey;
}

export interface Special {
  id: string;
  reason: string;
}

const PRAYER_ICON: Record<PrayerKey, string> = {
  fajr: "sunrise",
  sunrise: "sun",
  dhuhr: "sun",
  asr: "sun-low",
  maghrib: "sunset",
  isha: "moon",
};
/** Namozlar Masjidi Nabaviyda — osmoni esa har namozning o'z vaqtida */
const PRAYER_SCENE: Record<PrayerKey, SceneId> = {
  fajr: "masjid",
  sunrise: "dawn",
  dhuhr: "masjid",
  asr: "masjid",
  maghrib: "masjid",
  isha: "masjid",
};
export const PRAYER_TOD: Record<PrayerKey, Tod> = {
  fajr: "fajr",
  sunrise: "morning",
  dhuhr: "noon",
  asr: "asr",
  maghrib: "maghrib",
  isha: "isha",
};

/** Daqiqaga (00:00 dan) va o'sha kunning namoz vaqtlariga qarab kun vaqti */
export function todOf(m: number, t: Record<PrayerKey, number>): Tod {
  if (m < t.fajr) return t.fajr - m <= 45 ? "fajr" : "isha";
  if (m < t.sunrise) return "fajr";
  if (m < t.sunrise + 150) return "morning";
  if (m < t.asr) return "noon";
  if (m < t.maghrib - 15) return "asr";
  if (m < t.isha) return "maghrib";
  return "isha";
}

export function timesFor(date: Date, st: State) {
  const p = st.profile;
  return prayerTimes(date, {
    lat: p.lat,
    lng: p.lng,
    tz: p.tz,
    method: st.settings.method,
    asr: st.settings.asr,
    offsets: st.settings.offsets,
  });
}

/** Sana va hijriy taqvimga ko'ra o'sha kunning alohida sunnatlari */
export function specials(date: Date, h: Hijri, g: "m" | "f"): Special[] {
  const out: Special[] = [];
  const wd = date.getDay();
  if (wd === 5) {
    if (g === "m") out.push({ id: "juma-tayyorgarlik", reason: "Bugun juma — haftaning sayyidi" });
    out.push({ id: "kahf-surasi", reason: "Juma kuni o'qiladi" });
    out.push({ id: "juma-salovat", reason: "Juma kuni salovatni ko'paytiring" });
    out.push({ id: "juma-ijobat-soati", reason: "Asrdan keyingi ijobat soati" });
  }
  if (wd === 1 || wd === 4) out.push({ id: "dushanba-payshanba", reason: wd === 1 ? "Bugun dushanba" : "Bugun payshanba" });
  if (h.m !== 9 && h.d >= 13 && h.d <= 15) out.push({ id: "oq-kunlar", reason: `Hijriy oyning ${h.d}-kuni — Oq kunlar` });
  if (h.d <= 2) out.push({ id: "hilol-duosi", reason: "Yangi hijriy oy kirdi" });
  if (h.m === 9) {
    out.push({ id: "saharlik", reason: "Ramazon" });
    out.push({ id: "iftorni-tezlatish", reason: "Ramazon" });
    out.push({ id: "iftor-berish", reason: "Ramazon — iftor berish savobi" });
  }
  if (h.m === 10 && h.d >= 2) out.push({ id: "mavsumiy-rozalar", reason: "Shavvolning olti kuni" });
  if (h.m === 12 && h.d >= 1 && h.d <= 9) out.push({ id: "mavsumiy-rozalar", reason: h.d === 9 ? "Bugun Arafa kuni" : "Zulhijjaning ilk o'n kuni" });
  if (h.m === 1 && (h.d === 9 || h.d === 10)) out.push({ id: "mavsumiy-rozalar", reason: "Tosuvo va Ashuro" });
  return out.filter((s, i, a) => byId[s.id] && a.findIndex((x) => x.id === s.id) === i);
}

/** Ertangi kun uchun eslatma (rejalashtirishda ko'rsatiladi) */
export function tomorrowHint(date: Date, st: State): string | null {
  const nd = addDays(date, 1);
  const h = hijri(nd, st.settings.hijriAdjust);
  const wd = nd.getDay();
  if (wd === 1 || wd === 4) return `Ertaga ${wd === 1 ? "dushanba" : "payshanba"} — ro'za niyat qilsangiz, saharlikni rejalang.`;
  if (wd === 5) return "Ertaga juma — g'usl, Kahf surasi va salovatni rejalang.";
  if (h.d >= 13 && h.d <= 15 && h.m !== 9) return "Ertaga Oq kunlardan biri — sunnat ro'za imkoniyati.";
  return null;
}

export function dayEntries(date: Date, st: State): Entry[] {
  const g = st.profile.gender;
  const items = st.plans[dkey(date)] || [];
  const t = timesFor(date, st);
  const entries: Entry[] = items.map((it) => {
    const a = actById[it.act];
    const one = !a && it.sunnahs.length ? byId[it.sunnahs[0]] : undefined;
    return {
      key: it.id,
      kind: "plan",
      time: toMin(it.time),
      title: it.note?.trim() || a?.title || one?.title || "Reja",
      icon: a?.icon || (one ? catById[one.cat].icon : "star"),
      scene: a?.scene || one?.scene || "day",
      tod: todOf(toMin(it.time), t),
      sunnahs: forGender(it.sunnahs, g),
      prefix: `${it.id}:`,
      note: it.note && a ? a.title : undefined,
      item: it,
    };
  });
  if (st.settings.showPrayers) {
    (Object.keys(t) as PrayerKey[]).forEach((k) => {
      entries.push({
        key: `p:${k}`,
        kind: "prayer",
        time: t[k],
        title: k === "sunrise" ? "Quyosh chiqishi · Zuho" : `${PRAYER_NAMES[k]} namozi`,
        icon: PRAYER_ICON[k],
        scene: PRAYER_SCENE[k],
        tod: PRAYER_TOD[k],
        sunnahs: forGender(PRAYER_SUNNAHS[k] || [], g),
        prefix: `p:${k}:`,
        prayer: k,
      });
    });
  }
  return entries.sort((a, b) => a.time - b.time || (a.kind === "prayer" ? -1 : 1));
}

export const allDay = (st: State) => forGender(ALL_DAY, st.profile.gender);

/** Bir kunning barcha "bajariladigan" kalitlari — progress uchun */
export function dayTargets(date: Date, st: State) {
  const h = hijri(date, st.settings.hijriAdjust);
  const keys: string[] = [];
  for (const e of dayEntries(date, st)) for (const s of e.sunnahs) keys.push(e.prefix + s);
  for (const s of allDay(st)) keys.push(`d:${s}`);
  for (const s of specials(date, h, st.profile.gender)) keys.push(`s:${s.id}`);
  return keys;
}

export function dayProgress(date: Date, st: State) {
  const keys = dayTargets(date, st);
  const done = st.done[dkey(date)] || {};
  const n = keys.filter((k) => done[k]).length;
  const extra = Object.keys(done).filter((k) => !keys.includes(k)).length;
  return { done: n + extra, total: keys.length + extra };
}

/** Uyg'onish va uxlash vaqtiga qarab namunaviy kun rejasi */
export function templateDay(st: State): PlanItem[] {
  const p = st.profile;
  const w = toMin(p.wake);
  const sl = toMin(p.sleep);
  const clamp = (m: number) => fmt(Math.max(0, Math.min(1439, m)));
  const mk = (act: string, min: number): PlanItem => ({
    id: uid(),
    act,
    time: clamp(min),
    // namunaviy kunda har ishga eng muhim 3 ta sunnat — qolganini foydalanuvchi o'zi qo'shadi
    sunnahs: forGender(actById[act].sunnahs, p.gender).slice(0, 3),
  });
  const work = p.life === "ish" ? "ish" : p.life === "oqish" ? "oqish" : "uy-ishlari";
  const list = [
    mk("uygonish", w),
    mk("nonushta", w + 75),
    mk("kiyinish", w + 105),
  ];
  if (p.life !== "uy") list.push(mk("uydan-chiqish", w + 135), mk("transport", w + 140));
  list.push(mk(work, Math.max(w + 180, 8 * 60 + 30)));
  list.push(mk("tushlik", 13 * 60));
  if (p.life !== "uy") list.push(mk("uyga-qaytish", 18 * 60));
  list.push(mk("kechki-ovqat", 19 * 60 + 30));
  list.push(mk("oila", 20 * 60 + 15));
  list.push(mk("quron", Math.max(sl - 50, 20 * 60 + 45)));
  list.push(mk("uyqu", sl));
  return list.sort((a, b) => a.time.localeCompare(b.time));
}

/** Kun vaqtiga qarab bosh sahifa sahnasi: bomdodda qorong'i tong, quyosh chiqishida tong lavhasi, shomda botayotgan quyosh, xuftonda tun */
export function sceneForNow(st: State, now = new Date()): { scene: SceneId; tod?: Tod } {
  const t = timesFor(now, st);
  const m = nowMin(st, now);
  const tod = todOf(m, t);
  if (tod === "isha") return { scene: "night" };
  if (tod === "maghrib") return { scene: "dusk" };
  if (tod === "morning" && m < t.sunrise + 50) return { scene: "dawn" };
  return { scene: "day", tod };
}

/** Hozirgi kun vaqti (shahar namoz vaqtlariga ko'ra) */
export const todNow = (st: State, now = new Date()) => todOf(nowMin(st, now), timesFor(now, st));

/** Shahar vaqt mintaqasidagi joriy daqiqa */
export function nowMin(st: State, now = new Date()) {
  const utc = now.getTime() + now.getTimezoneOffset() * 60000;
  const c = new Date(utc + st.profile.tz * 3600000);
  return c.getHours() * 60 + c.getMinutes() + c.getSeconds() / 60;
}

export function nextPrayer(st: State, now = new Date()) {
  const t = timesFor(now, st);
  const m = nowMin(st, now);
  const order: PrayerKey[] = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"];
  for (const k of order) if (t[k] > m) return { key: k, at: t[k], left: t[k] - m };
  const tt = timesFor(addDays(now, 1), st);
  return { key: "fajr" as PrayerKey, at: tt.fajr, left: tt.fajr + 1440 - m };
}

export const sidOf = (key: string) => key.slice(key.lastIndexOf(":") + 1);
