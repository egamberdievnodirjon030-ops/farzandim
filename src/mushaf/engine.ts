/**
 * Tilovatni eshituvchi qism. Ovoz telefonning o'zida tahlil qilinadi, hech qayerga yuborilmaydi.
 * `listen` bo'lmasa (masalan, mikrofon berilmaydigan ko'rib chiqish oynasida) ekranda tugma ko'rinmaydi.
 */
import type { Ev, Part } from "./track";

export interface Hooks {
  /** birinchi marta tayyorlanish: 0…1 */
  load(f: number): void;
  event(e: Ev): void;
  /** ovoz balandligi: 0…1 */
  level(v: number): void;
  /** tinglash o'rtasida uzilib qoldi */
  fail(): void;
  /** telefon tahlilga ulgurmayapti */
  slow(): void;
  /** bekor qilinsa mikrofon darhol bo'shatiladi */
  signal: AbortSignal;
}
/** Mikrofon rad etildi / mikrofon yo'q / tinglovchi yuklanmadi */
export type Why = "denied" | "nomic" | "load";
export class ListenError extends Error {
  constructor(readonly why: Why) {
    super(why);
  }
}
export interface Run {
  stop(): Promise<void>;
}
/** Bosish paytida, kutmasdan chaqirilishi kerak: brauzer mikrofonni shundagina beradi */
export type Listen = (p: Part, h: Hooks) => Promise<Run>;

const SIM = import.meta.env.VITE_RECITE === "sim";
const REAL = !SIM && import.meta.env.MODE !== "single";
/** Telefon ilovasida model ichida keladi, brauzerda esa birinchi marta yuklanadi (MB) */
export const DOWNLOAD = import.meta.env.MODE === "android" ? 0 : 50;

export const listen: Listen | null = SIM ? async (p, h) => (await import("./sim")).listen(p, h) : REAL ? async (p, h) => (await import("./ear")).listen(p, h) : null;

export const canListen = () => SIM || (REAL && !!navigator.mediaDevices?.getUserMedia && typeof AudioWorkletNode !== "undefined" && typeof WebAssembly !== "undefined");

let used = false;
/** Ilovada model oldindan tayyorlanadi: «Boshlash» bosilganda kutib qolinmaydi */
export function warm() {
  if (!REAL || DOWNLOAD) return;
  used = true;
  void import("./ear").then((m) => used && m.warm());
}
export function release() {
  if (!REAL) return;
  used = false;
  void import("./ear").then((m) => used || m.release());
}
