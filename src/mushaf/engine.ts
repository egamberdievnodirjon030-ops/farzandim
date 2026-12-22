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

export const listen: Listen | null = import.meta.env.VITE_RECITE === "sim" ? async (p, h) => (await import("./sim")).listen(p, h) : null;

export const canListen = () => !!listen && (import.meta.env.VITE_RECITE === "sim" || !!navigator.mediaDevices?.getUserMedia);
