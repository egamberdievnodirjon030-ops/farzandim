/**
 * Payg'ambarimiz (s.a.v.) davri sahnalari — Madina, Uhud tog'i, xurmozorlar,
 * ilk Masjidi Nabaviy (xurmo tanasidan ustunlar, xurmo shoxidan tom), loy-g'isht uylar.
 * Odam tasvirlari ishlatilmaydi — faqat muhit, buyumlar va tabiat.
 *
 * Har bir sahna 3D da qurilib, yorug'lik fizikasi bilan hisoblangan (scripts/render);
 * vaqtga bog'liq sahnalarning har biri olti xil vaqtda alohida yoritilgan.
 */
import { LiveArt } from "../live";
import { SCENES } from "../data/meta";
import type { SceneId, Tod } from "../data/types";

export const TOD_ORDER: Tod[] = ["fajr", "morning", "noon", "asr", "maghrib", "isha"];
export const TOD_NAMES: Record<Tod, string> = {
  fajr: "Bomdod",
  morning: "Tong",
  noon: "Peshin",
  asr: "Asr",
  maghrib: "Shom",
  isha: "Xufton",
};
export const TOD_ICONS: Record<Tod, string> = { fajr: "sunrise", morning: "sun", noon: "sun", asr: "sun-low", maghrib: "sunset", isha: "moon" };

/** Bitta vaqtga bog'langan sahnalar */
const FIXED = new Set<SceneId>(["dawn", "dusk", "night", "quran", "moon", "sleep", "rain", "friday"]);
export const todAware = (id: SceneId) => !FIXED.has(id);

/** Vaqt ko'rsatilmaganda sahna eng chiroyli ko'rinadigan payt */
const BEST: Partial<Record<SceneId, Tod>> = {
  day: "morning",
  water: "asr",
  masjid: "maghrib",
  home: "fajr",
  journey: "morning",
  garden: "morning",
  market: "noon",
  road: "asr",
  sport: "morning",
  animals: "noon",
  miswak: "asr",
  clothing: "morning",
  meal: "isha",
  family: "maghrib",
  drink: "morning",
  health: "asr",
  study: "morning",
};
export const bestTod = (id: SceneId): Tod | undefined => BEST[id];
export const sceneKey = (id: SceneId, tod?: Tod) => (todAware(id) ? `m-${id}--${tod || BEST[id] || "morning"}` : `m-${id}`);

const DUSKY = new Set<SceneId>(["dawn", "dusk", "night", "quran", "moon", "sleep"]);
const isDusky = (id: SceneId, tod?: Tod) => (todAware(id) ? (tod || BEST[id]) === "isha" || (tod || BEST[id]) === "fajr" : DUSKY.has(id));

export function Scene({ id, tod, label, focus = 0.6, eager, still, fps, tall, class: cl = "" }: { id: SceneId; tod?: Tod; label?: string; focus?: number; eager?: boolean; still?: boolean; fps?: number; tall?: boolean; class?: string }) {
  const s = SCENES[id] ? id : "day";
  return <LiveArt k={sceneKey(s, tod)} label={label} focus={focus} eager={eager} still={still} fps={fps} tall={tall} class={`${isDusky(s, tod) ? "dk" : ""} ${cl}`} />;
}
