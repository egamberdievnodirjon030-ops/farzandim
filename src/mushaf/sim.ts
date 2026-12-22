/** Sinov uchun soxta tinglovchi (faqat VITE_RECITE=sim bilan yig'ilganda qo'shiladi) */
import { loadQuran } from "./data";
import { ListenError, type Listen } from "./engine";
import type { At, Ev } from "./track";
import { wordsOf } from "./words";

export const listen: Listen = async (p, h) => {
  const o = ((window as unknown as { recite?: object }).recite || {}) as { why?: "denied"; ms?: number; stay?: boolean; from?: number };
  if (o.why) throw new ListenError(o.why);
  for (let i = 1; i <= 5; i++) {
    await new Promise((r) => setTimeout(r, 60));
    h.load(i / 5);
  }
  const w = wordsOf(await loadQuran());
  const a = w.ayah(p.s, p.from)[0];
  const b = w.ayah(p.s, p.to)[1];
  const at = (k: number): At => {
    const [surah, ayah, word] = w.at(k);
    return { surah, ayah, word };
  };
  const bad = (k: number, id: string, state: "suspected" | "confirmed" | "resolved", errorClass: string, x = {}): Ev => ({ type: "checker", id, state, errorClass, location: at(k), ...x });
  let k = a + (o.from || 0);
  const t = setInterval(() => {
    h.level(0.3 + 0.7 * Math.random());
    if (k > b) return;
    h.event({ type: "position", state: "locked", observed: [{ word: at(k), span: { start: at(k), end: at(k) } }] });
    if (k === a + 3) h.event(bad(k, "w1", "confirmed", "wrong_word"));
    if (k === a + 5) h.event(bad(k - 1, "r1", "suspected", "omitted_word", { due: true }));
    if (k === a + 7) h.event(bad(a + 4, "r1", "resolved", "omitted_word"));
    if (k === a + 8) k++; // 9-so'z tashlab ketildi
    if (k === a + 11) h.event(bad(a + 9, "o1", "confirmed", "omitted_word"));
    if (k === a + 13) h.event({ ...bad(k - 1, "u1", "resolved", "wrong_word"), state: "uncertain" } as Ev);
    if (k === a + 12 && p.tajwid) h.event(bad(k, "m1", "confirmed", "madd_natural", { madd: { held: 1, expected: { min: 4, max: 5 }, direction: "short" } }));
    k++;
    if (o.stay && k > a + 14) k = b + 1;
  }, o.ms || 220);
  return {
    stop: async () => clearInterval(t),
  };
};
