import { CATEGORIES } from "../data/meta";
import { byId, SUNNAHS } from "../data/index";
import type { CategoryId } from "../data/types";
import { addDays, dkey, today } from "./dates";
import { sidOf } from "./planner";
import type { State } from "./store";

export const doneCount = (st: State, k: string) => Object.keys(st.done[k] || {}).length;

/** Ketma-ket kunlar: bugun yoki kechadan boshlab orqaga */
export function streak(st: State) {
  let d = today();
  if (!doneCount(st, dkey(d))) d = addDays(d, -1);
  let n = 0;
  while (doneCount(st, dkey(d)) > 0) {
    n++;
    d = addDays(d, -1);
  }
  return n;
}

export function bestStreak(st: State) {
  const days = Object.keys(st.done)
    .filter((k) => doneCount(st, k) > 0)
    .sort();
  let best = 0;
  let cur = 0;
  let prev = "";
  for (const k of days) {
    if (prev && dkey(addDays(new Date(prev + "T12:00:00"), 1)) === k) cur++;
    else cur = 1;
    best = Math.max(best, cur);
    prev = k;
  }
  return best;
}

export function totals(st: State) {
  const perSunnah: Record<string, number> = {};
  const perCat: Partial<Record<CategoryId, number>> = {};
  let total = 0;
  for (const day of Object.values(st.done)) {
    const seen = new Set<string>();
    for (const k of Object.keys(day)) {
      const sid = sidOf(k);
      const s = byId[sid];
      if (!s) continue;
      total++;
      if (seen.has(sid)) continue;
      seen.add(sid);
      perSunnah[sid] = (perSunnah[sid] || 0) + 1;
      perCat[s.cat] = (perCat[s.cat] || 0) + 1;
    }
  }
  const unique = Object.keys(perSunnah).length;
  const tasbih = Object.values(st.tasbih).reduce((a, b) => a + b, 0);
  const activeDays = Object.keys(st.done).filter((k) => doneCount(st, k) > 0).length;
  return { total, unique, perSunnah, perCat, tasbih, activeDays };
}

export interface Badge {
  id: string;
  title: string;
  desc: string;
  icon: string;
  got: boolean;
}

export function badges(st: State): Badge[] {
  const t = totals(st);
  const s = Math.max(streak(st), bestStreak(st));
  const cats = Object.keys(t.perCat).length;
  const fridays = Object.keys(st.done).filter((k) => new Date(k + "T12:00:00").getDay() === 5 && doneCount(st, k) > 0).length;
  const morning = t.perSunnah["uygonish-duosi"] || 0;
  const night = (t.perSunnah["yotish-sunnati"] || 0) + (t.perSunnah["muavvizat-puflash"] || 0);
  return [
    { id: "first", title: "Birinchi qadam", desc: "Ilk sunnatni bajaring", icon: "sparkle", got: t.total > 0 },
    { id: "week", title: "Bir hafta", desc: "7 kun ketma-ket", icon: "calendar", got: s >= 7 },
    { id: "forty", title: "Qirq kun", desc: "40 kun — odat shakllanadi", icon: "lamp", got: s >= 40 },
    { id: "ten", title: "O'n sunnat", desc: "10 xil sunnat", icon: "star", got: t.unique >= 10 },
    { id: "fifty", title: "Sunnat ahli", desc: "50 xil sunnat", icon: "award", got: t.unique >= 50 },
    { id: "all-cats", title: "Har tomonlama", desc: `Barcha ${CATEGORIES.length} bo'lim`, icon: "compass", got: cats >= CATEGORIES.length },
    { id: "dawn", title: "Tong yulduzi", desc: "Uyg'onish duosi ×7", icon: "sunrise", got: morning >= 7 },
    { id: "night", title: "Osuda tunlar", desc: "Uyqu sunnati ×7", icon: "moon", got: night >= 7 },
    { id: "friday", title: "Juma ahli", desc: "4 ta juma", icon: "mosque", got: fridays >= 4 },
    { id: "zikr", title: "Zikr ahli", desc: "1000 ta zikr", icon: "beads", got: t.tasbih >= 1000 },
    { id: "zikr10k", title: "Zikr daryosi", desc: "10 000 ta zikr", icon: "drop", got: t.tasbih >= 10000 },
    { id: "hundred", title: "Yuz amal", desc: "Jami 100 bajarilgan", icon: "heart", got: t.total >= 100 },
  ];
}

/** Bugungi kun uchun tavsiya: kam bajarilgan, foydalanuvchi tanlagan yo'nalishdagi sunnat */
export function suggestion(st: State, date: Date) {
  const t = totals(st);
  const focus = st.profile.focus;
  const g = st.profile.gender;
  const pool = SUNNAHS.filter((s) => (!s.who || s.who === g) && (!focus.length || focus.includes(s.cat)));
  const seed = Math.floor(date.getTime() / 86400000);
  const sorted = [...pool].sort((a, b) => (t.perSunnah[a.id] || 0) - (t.perSunnah[b.id] || 0) || ((seed * 7 + a.id.length) % 5) - ((seed * 7 + b.id.length) % 5));
  return sorted[seed % Math.min(8, sorted.length)];
}
