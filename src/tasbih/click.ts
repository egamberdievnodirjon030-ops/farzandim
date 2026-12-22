/** Dona donaga urilgan ovoz: har toshning o'z jarangi */
import type { Stone } from "./gl";

let ctx: AudioContext | null = null;
let noise: AudioBuffer | null = null;
const TONE: Record<Stone, { f: number[]; d: number; n: number; g: number }> = {
  yogoch: { f: [940, 1720], d: 0.022, n: 1500, g: 0.5 },
  aqiq: { f: [2850, 4480, 6900], d: 0.05, n: 5200, g: 0.34 },
  kahrabo: { f: [1650, 2900], d: 0.03, n: 2800, g: 0.42 },
  feruza: { f: [2300, 3710, 5600], d: 0.042, n: 4300, g: 0.36 },
};

/** Birinchi bosishda chaqiriladi: brauzer ovozga faqat shunda ruxsat beradi */
export function wake() {
  const AC = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return;
  ctx ||= new AC();
  if (ctx.state === "suspended") void ctx.resume();
  if (!noise) {
    noise = ctx.createBuffer(1, Math.round(ctx.sampleRate * 0.05), ctx.sampleRate);
    const d = noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 3;
  }
}

export function click(stone: Stone, soft = false) {
  if (!ctx || !noise || ctx.state !== "running") return;
  const t = ctx.currentTime;
  const s = TONE[stone];
  const out = ctx.createGain();
  out.gain.value = s.g * (soft ? 0.5 : 0.85 + Math.random() * 0.3);
  out.connect(ctx.destination);
  const v = 0.965 + Math.random() * 0.07;
  // ikki uchi: uriladi va darhol bir marta yengil sakraydi
  for (const [dt, k] of [[0, 1], [0.028 + Math.random() * 0.012, 0.3]]) {
    s.f.forEach((f, i) => {
      const o = ctx!.createOscillator();
      const g = ctx!.createGain();
      o.frequency.setValueAtTime(f * v * 1.03, t + dt);
      o.frequency.exponentialRampToValueAtTime(f * v, t + dt + 0.012);
      g.gain.setValueAtTime(0, t + dt);
      g.gain.linearRampToValueAtTime((0.34 * k) / (i + 1), t + dt + 0.0012);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dt + s.d * (1.6 - i * 0.3));
      o.connect(g).connect(out);
      o.start(t + dt);
      o.stop(t + dt + s.d * 2);
    });
    const n = ctx.createBufferSource();
    n.buffer = noise;
    const b = ctx.createBiquadFilter();
    b.type = "bandpass";
    b.frequency.value = s.n * v;
    b.Q.value = 1.1;
    const g = ctx.createGain();
    g.gain.value = 0.5 * k;
    n.connect(b).connect(g).connect(out);
    n.start(t + dt);
  }
  setTimeout(() => out.disconnect(), 260);
}
