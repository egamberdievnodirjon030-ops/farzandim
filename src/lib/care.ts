/**
 * Kun davomidagi eslatmalar. Sozlama shu yerda (holatda) turadi, vaqtini va bildirishnomani Android qismi boshqaradi
 * (android/…/Care.java). Joylar (uy, ishxona) faqat telefonning o'zida, zaxiraga kirmaydigan alohida faylda saqlanadi.
 */
import { registerPlugin, type PluginListenerHandle } from "@capacitor/core";
import { useEffect, useState } from "preact/hooks";
import { ANSWERS, answerAct, answersAt, HOURS, KINDS, mine, SOCIAL_NIGHT, SOCIAL_SUNNAHS } from "../data/care";
import { byId } from "../data/index";
import { dkey } from "./dates";
import { isNative } from "./native";
import { go } from "./router";
import { getState, onState, setState, type Kin, type State } from "./store";

export interface Place {
  id: string;
  kind: string;
  lat: number;
  lng: number;
  /** metr */
  r: number;
}

export interface CareStatus {
  usage: boolean;
  /** none — ruxsat yo'q, near — taxminiy, use — faqat ilova ochiqda, always — doim */
  location: "none" | "near" | "use" | "always";
  gps: boolean;
  places: Place[];
  /** google | android | off | error */
  placesState: string;
  nextAsk: number;
  nextKin: number;
}

export interface SocialApp {
  pkg: string;
  name: string;
  /** bugun, ms */
  today: number;
}

interface CarePlugin {
  setCare(o: { cfg: string }): Promise<void>;
  savePlaces(o: { places: Place[] }): Promise<void>;
  status(): Promise<CareStatus>;
  apps(): Promise<{ apps: SocialApp[] }>;
  requestLocation(): Promise<CareStatus>;
  openSettings(o: { what: "usage" | "gps" | "app" }): Promise<void>;
  pickContact(): Promise<{ name?: string; tel?: string }>;
  dial(o: { tel: string }): Promise<void>;
  sample(o: { kind: string }): Promise<void>;
  take(): Promise<{ route?: string; log: { k: "done" | "kin" | "ask"; id: string; at: number }[] }>;
  addListener(ev: "route" | "log", f: (d: { route?: string }) => void): Promise<PluginListenerHandle>;
}
export const Care = registerPlugin<CarePlugin>("IhyoCare");

const min = (t: string) => {
  const [h, m] = t.split(":").map(Number);
  return (h || 0) * 60 + (m || 0);
};
/** [id, sarlavha, qisqa mazmun, dan, gacha] — oxirgi ikkitasi faqat vaqtga bog'liq sunnatlarda */
const line = (id: string) => [id, byId[id].title, byId[id].short, ...(HOURS[id] || [])];

/** Android qismiga beriladigan to'liq sozlama: matnlari bilan, ilova yopiq bo'lsa ham yetadi */
export function careConfig(st: State) {
  const { gender, life, wake, sleep } = st.profile;
  const c = st.care;
  const lines = (ids: string[]) => mine(ids, gender).map(line);
  const acts: Record<string, { t: string; p: (string | number)[][] }> = {};
  for (const [id, t] of ANSWERS) {
    if (id !== "ovqat") acts[id] = { t, p: lines(answerAct(id, 0).sunnahs) };
    else for (const h of [8, 12, 19]) acts[answerAct(id, h).id] = { t, p: lines(answerAct(id, h).sunnahs) };
  }
  return {
    wake: min(wake),
    sleep: min(sleep),
    ask: {
      on: c.ask.on && st.profile.onboarded,
      every: c.ask.every,
      acts,
      sets: Array.from({ length: 24 }, (_, h) => answersAt(h, life).map((id) => (id === "ovqat" ? answerAct(id, h).id : id))),
    },
    social: { on: c.social.on, limit: c.social.limit, apps: c.social.apps, p: lines(SOCIAL_SUNNAHS), night: line(SOCIAL_NIGHT) },
    kin: { on: c.kin.on && st.profile.onboarded, minute: min(c.kin.time), people: c.kin.people, p: lines(["silai-rahm"]) },
    places: { on: c.places.on, kinds: Object.fromEntries(KINDS.map((k) => [k.id, { t: k.near, p: lines(k.sunnahs) }])) },
  };
}

let sent = "";
let timer = 0;
function push() {
  const cfg = JSON.stringify(careConfig(getState()));
  if (cfg === sent) return;
  sent = cfg;
  void Care.setCare({ cfg })
    .then(() => subs.forEach((f) => f()))
    .catch(() => (sent = ""));
}

/** Bildirishnomadagi tugmalar bilan bajarilgan ishlarni holatga qo'shish */
async function take() {
  const r = await Care.take().catch(() => null);
  if (!r) return;
  if (r.log.length)
    setState((s) => {
      for (const e of r.log) {
        if (e.k === "done" && byId[e.id]) (s.done[dkey(new Date(e.at))] ||= {})[`x:${e.id}`] = e.at;
        const p = e.k === "kin" && s.care.kin.people.find((x) => x.id === e.id);
        if (p) p.last = Math.max(p.last, e.at);
      }
    });
  if (r.route) go(r.route);
}

const subs = new Set<() => void>();
export async function initCare() {
  if (!isNative) return;
  await take();
  push();
  onState(() => {
    clearTimeout(timer);
    timer = window.setTimeout(push, 500);
  });
  await Care.addListener("route", (d) => d.route && go(d.route));
  await Care.addListener("log", () => void take());
  const { App } = await import("@capacitor/app");
  await App.addListener("resume", () => {
    void take();
    subs.forEach((f) => f());
  });
}

/** Ruxsatlar holati: sozlamalardan qaytganda o'zi yangilanadi */
export function useCare() {
  const [s, set] = useState<CareStatus | null>(null);
  const load = () => void (isNative && Care.status().then(set).catch(() => undefined));
  useEffect(() => {
    load();
    subs.add(load);
    return () => void subs.delete(load);
  }, []);
  return [s, set, load] as const;
}

/* ─────────── Silai rahm ─────────── */

const DAY = 86400000;
const mid = (t: number) => new Date(t).setHours(0, 0, 0, 0);
export const daysAgo = (t: number, now = Date.now()) => Math.round((mid(now) - mid(t)) / DAY);

/** Navbati kelgan yaqinlar, eng kechikkani birinchi (Android qismidagi hisob bilan bir xil) */
export function dueKin(people: Kin[], now = Date.now()) {
  const k = (p: Kin) => (p.last ? daysAgo(p.last, now) / p.days : 1);
  return people.filter((p) => k(p) >= 1).sort((a, b) => k(b) - k(a));
}

export const agoText = (d: number) => (d <= 0 ? "bugun" : d === 1 ? "kecha" : d < 14 ? `${d} kun oldin` : d < 60 ? `${Math.floor(d / 7)} hafta oldin` : d < 365 ? `${Math.floor(d / 30)} oy oldin` : "bir yildan ko'proq oldin");

export const talked = (id: string) =>
  setState((s) => {
    const p = s.care.kin.people.find((x) => x.id === id);
    if (p) p.last = Date.now();
  });

export function call(tel: string) {
  if (isNative) void Care.dial({ tel }).catch(() => undefined);
  else location.href = `tel:${tel.replace(/[^\d+*#]/g, "")}`;
}
