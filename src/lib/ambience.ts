/**
 * Tabiat ovozlari — Payg'ambarimiz (s.a.v.) davri Madinasining osoyishta muhiti.
 *
 * Hech qanday audio fayl yo'q: barcha ovozlar qurilmaning o'zida Web Audio orqali hosil qilinadi
 * (shovqin + filtrlar + tebranuvchilar), shuning uchun internetsiz ishlaydi va ilova yengil qoladi.
 *
 * Musiqa va qo'ng'iroq ovozlari ataylab qo'shilmagan: «Qo'ng'iroq — shaytonning sozidir» (Muslim, 2114),
 * «Farishtalar ichida it yoki qo'ng'iroq bo'lgan karvonga hamroh bo'lmaydi» (Muslim, 2113).
 */
import { useEffect } from "preact/hooks";
import type { SceneId, Tod } from "../data/types";
import { todAware } from "../scenes";

export type Layer =
  | "wind"
  | "rustle"
  | "crickets"
  | "birds"
  | "doves"
  | "cicadas"
  | "stream"
  | "pour"
  | "drips"
  | "fire"
  | "rain"
  | "steps"
  | "clink"
  | "bees"
  | "arrows";
export type Mix = Partial<Record<Layer, number>>;

export const LAYER_NAMES: Record<Layer, string> = {
  wind: "mayin shabada",
  rustle: "xurmo barglari shitirlashi",
  crickets: "tungi chigirtkalar",
  birds: "qushlar sayrashi",
  doves: "musichalar ku-kusi",
  cicadas: "jaziramadagi saratonlar",
  stream: "ariqda suv shildirashi",
  pour: "obdastadan quyilayotgan suv",
  drips: "quduqdagi tomchilar",
  fire: "o'choq olovining chirsillashi",
  rain: "yomg'ir shitirlashi",
  steps: "qumda tuyalar qadami",
  clink: "tarozi va tangalar jarangi",
  bees: "asalarilar g'uvillashi",
  arrows: "nishonga uchgan o'qlar",
};

/* ─────────────── Sahna va vaqtga qarab aralashma ─────────────── */

const BASE: Record<Tod, Mix> = {
  fajr: { wind: 0.35, rustle: 0.2, crickets: 0.22, birds: 0.16 },
  morning: { wind: 0.3, rustle: 0.3, birds: 1, doves: 0.55 },
  noon: { wind: 0.4, rustle: 0.35, birds: 0.3, doves: 0.5, cicadas: 0.25 },
  asr: { wind: 0.35, rustle: 0.3, birds: 0.55, doves: 0.6, cicadas: 0.12 },
  maghrib: { wind: 0.3, rustle: 0.25, birds: 0.7, crickets: 0.15 },
  isha: { wind: 0.34, rustle: 0.28, crickets: 0.4 },
};

/** Vaqti qat'iy sahnalar va vaqt berilmaganda sahnaning odatiy vaqti */
const SCENE_TOD: Partial<Record<SceneId, Tod>> = {
  dawn: "morning",
  dusk: "maghrib",
  night: "isha",
  quran: "isha",
  moon: "maghrib",
  sleep: "isha",
  rain: "noon",
  friday: "noon",
  miswak: "morning",
  garden: "morning",
  sport: "morning",
  road: "morning",
  journey: "asr",
  family: "asr",
};

export function mixFor(scene: SceneId, tod?: Tod): Mix {
  const t: Tod = (!todAware(scene) ? SCENE_TOD[scene] : tod || SCENE_TOD[scene]) || "noon";
  const m: Mix = { ...BASE[t] };
  const day = t === "morning" || t === "noon" || t === "asr";
  const lamp = !day;
  const x = (k: Layer, f: number) => (m[k] = (m[k] || 0) * f);
  const atLeast = (k: Layer, v: number) => (m[k] = Math.max(m[k] || 0, v));
  switch (scene) {
    case "dawn":
      Object.assign(m, { crickets: 0.06, birds: 0.8, doves: 0.3 });
      break;
    case "water":
      atLeast("pour", 0.8);
      atLeast("drips", 0.7);
      break;
    case "drink":
      atLeast("pour", 0.45);
      atLeast("drips", 0.35);
      break;
    case "garden":
      atLeast("stream", 0.8);
      if (day) x("birds", 1.2);
      break;
    case "health":
      if (day) atLeast("bees", 0.8);
      break;
    case "masjid":
    case "friday":
      if (day) atLeast("doves", 0.75);
      break;
    case "meal":
    case "home":
    case "family":
    case "study":
      if (lamp) atLeast("fire", scene === "meal" ? 0.6 : 0.4);
      if (scene === "study") x("birds", 0.6);
      break;
    case "market":
      atLeast("clink", day ? 0.8 : 0.25);
      break;
    case "journey":
      atLeast("steps", 0.85);
      x("wind", 1.8);
      x("rustle", 0.3);
      x("birds", 0.4);
      x("doves", 0.3);
      break;
    case "sport":
      if (day) atLeast("arrows", 0.8);
      break;
    case "animals":
      x("doves", 1.4);
      if (day) atLeast("birds", 0.8);
      atLeast("drips", 0.3);
      break;
    case "rain":
      return { rain: 1, wind: 0.3, drips: 0.4 };
    case "quran":
      return { crickets: 0.2, fire: 0.35, wind: 0.16 };
    case "sleep":
      return { crickets: 0.2, wind: 0.24, rustle: 0.14 };
    case "moon":
      Object.assign(m, { crickets: 0.25, birds: 0.2 });
      break;
  }
  return m;
}

/** Hozir eshitilayotgan ovozlar — eng balandidan uchtasi */
export function describe(m: Mix) {
  return (Object.keys(m) as Layer[])
    .filter((k) => (m[k] || 0) > 0.15)
    .sort((a, b) => (m[b] || 0) - (m[a] || 0))
    .slice(0, 3)
    .map((k) => LAYER_NAMES[k])
    .join(", ");
}

/* ─────────────── Ovoz hosil qilish ─────────────── */

export interface Env {
  ctx: BaseAudioContext;
  dry: AudioNode;
  verb: AudioNode;
  white: AudioBuffer;
  pink: AudioBuffer;
  brown: AudioBuffer;
}
export interface Voice {
  out: GainNode;
  tick(t: number, until: number, level: number): void;
  stop(): void;
}

const R = Math.random;
const rr = (a: number, b: number) => a + R() * (b - a);
const pick = <T>(a: T[]) => a[Math.floor(R() * a.length)];

function noiseBuffer(ctx: BaseAudioContext, kind: "white" | "pink" | "brown") {
  const len = Math.floor(ctx.sampleRate * 6);
  const buf = ctx.createBuffer(2, len, ctx.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    let b0 = 0,
      b1 = 0,
      b2 = 0,
      b3 = 0,
      b4 = 0,
      b5 = 0,
      b6 = 0,
      last = 0;
    for (let i = 0; i < len; i++) {
      const w = R() * 2 - 1;
      if (kind === "white") d[i] = w * 0.5;
      else if (kind === "pink") {
        b0 = 0.99886 * b0 + w * 0.0555179;
        b1 = 0.99332 * b1 + w * 0.0750759;
        b2 = 0.969 * b2 + w * 0.153852;
        b3 = 0.8665 * b3 + w * 0.3104856;
        b4 = 0.55 * b4 + w * 0.5329522;
        b5 = -0.7616 * b5 - w * 0.016898;
        d[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362) * 0.11;
        b6 = w * 0.115926;
      } else {
        last = (last + 0.02 * w) / 1.02;
        d[i] = last * 3.5;
      }
    }
  }
  return buf;
}

/** Xona aks-sadosi o'rniga ochiq havo: qisqa, yumshoq aks-sado */
function impulse(ctx: BaseAudioContext, sec = 2.4) {
  const len = Math.floor(ctx.sampleRate * sec);
  const buf = ctx.createBuffer(2, len, ctx.sampleRate);
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    let lp = 0;
    for (let i = 0; i < len; i++) {
      lp = lp * 0.6 + (R() * 2 - 1) * 0.4;
      d[i] = lp * Math.pow(1 - i / len, 3.4);
    }
  }
  return buf;
}

export function makeEnv(ctx: BaseAudioContext, dry: AudioNode, verb: AudioNode): Env {
  return { ctx, dry, verb, white: noiseBuffer(ctx, "white"), pink: noiseBuffer(ctx, "pink"), brown: noiseBuffer(ctx, "brown") };
}

const gain = (E: Env, v = 0) => {
  const n = E.ctx.createGain();
  n.gain.value = v;
  return n;
};
const filt = (E: Env, type: BiquadFilterType, f: number, q = 0.7) => {
  const n = E.ctx.createBiquadFilter();
  n.type = type;
  n.frequency.value = f;
  n.Q.value = q;
  return n;
};
const panner = (E: Env, p: number): AudioNode & { pan?: AudioParam } => {
  const c = E.ctx as BaseAudioContext & { createStereoPanner?: () => StereoPannerNode };
  if (c.createStereoPanner) {
    const n = c.createStereoPanner();
    n.pan.value = Math.max(-1, Math.min(1, p));
    return n;
  }
  return gain(E, 1);
};
const osc = (E: Env, type: OscillatorType, f: number) => {
  const o = E.ctx.createOscillator();
  o.type = type;
  o.frequency.value = f;
  return o;
};
function chain(...n: AudioNode[]) {
  for (let i = 0; i < n.length - 1; i++) n[i].connect(n[i + 1]);
  return n[n.length - 1];
}
function loop(E: Env, buf: AudioBuffer) {
  const s = E.ctx.createBufferSource();
  s.buffer = buf;
  s.loop = true;
  s.start(0, R() * (buf.duration - 0.2));
  return s;
}
function burst(E: Env, buf: AudioBuffer, T: number, dur: number) {
  const s = E.ctx.createBufferSource();
  s.buffer = buf;
  s.start(T, R() * (buf.duration - dur - 0.1), dur + 0.02);
  return s;
}
/** Tez ko'tarilib, eksponensial so'nuvchi qobiq */
function pluck(p: AudioParam, T: number, peak: number, attack: number, decay: number) {
  p.setValueAtTime(0.0001, T);
  p.exponentialRampToValueAtTime(Math.max(0.0002, peak), T + attack);
  p.exponentialRampToValueAtTime(0.0001, T + attack + decay);
}
/** Chiqish: quruq + aks-sado yuborish */
function outWith(E: Env, send: number) {
  const out = gain(E);
  out.connect(E.dry);
  if (send > 0) {
    const s = gain(E, send);
    out.connect(s);
    s.connect(E.verb);
  }
  return out;
}

/** Davriy hodisalar rejalashtiruvchisi */
function every(gap: (level: number) => number, fire: (T: number, level: number) => number | void, delay = 0) {
  let next = -1;
  return (t: number, until: number, level: number) => {
    if (next < 0) next = t + delay + gap(level) * R();
    while (next < until) {
      const T = Math.max(next, t + 0.03);
      const busy = fire(T, level) || 0;
      next = T + busy + gap(level);
    }
  };
}

type Maker = (E: Env) => Voice;

/** Cho'l shabadasi: pushti shovqin rezonansli filtr orqali, sekin o'zgaruvchan */
const wind: Maker = (E) => {
  const out = outWith(E, 0);
  const a = loop(E, E.pink);
  const bp = filt(E, "bandpass", 500, 0.9);
  const ga = gain(E, 0.5);
  chain(a, bp, ga, out);
  const b = loop(E, E.brown);
  const lp = filt(E, "lowpass", 220, 0.5);
  const gb = gain(E, 0.25);
  chain(b, lp, gb, out);
  const tick = every(
    () => rr(2, 5.5),
    (T) => {
      const k = rr(0.2, 1);
      ga.gain.setTargetAtTime(0.2 + k * 0.8, T, 1.8);
      bp.frequency.setTargetAtTime(280 + k * 620, T, 2);
      gb.gain.setTargetAtTime(0.12 + k * 0.25, T, 2);
    },
  );
  return { out, tick, stop: () => (a.stop(), b.stop(), out.disconnect()) };
};

/** Xurmo barglarining shitirlashi */
const rustle: Maker = (E) => {
  const out = outWith(E, 0.15);
  const a = loop(E, E.white);
  const hp = filt(E, "highpass", 2200, 0.5);
  const bp = filt(E, "bandpass", 5600, 0.6);
  const ga = gain(E, 0);
  chain(a, hp, bp, ga, out);
  const tick = every(
    () => rr(0.15, 0.6),
    (T) => {
      const swell = R() < 0.15;
      ga.gain.setTargetAtTime(swell ? rr(0.6, 1) : rr(0.04, 0.32), T, swell ? 0.35 : rr(0.08, 0.25));
      bp.frequency.setTargetAtTime(rr(4200, 7200), T, 0.2);
    },
  );
  return { out, tick, stop: () => (a.stop(), out.disconnect()) };
};

/** Tungi chigirtkalar: uzoqdan, bitta-ikkitasi, orada uzoq jimlik bilan — manzaraning orqasida turadi */
const crickets: Maker = (E) => {
  const out = outWith(E, 0.25);
  const lp = filt(E, "lowpass", 5200, 0.5);
  lp.connect(out);
  const bugs = [
    { f: 4350, amp: 0.2, pan: -0.55, pulses: 3 },
    { f: 4620, amp: 0.14, pan: 0.6, pulses: 4 },
    { f: 4080, amp: 0.1, pan: 0.1, pulses: 3 },
    { f: 4900, amp: 0.07, pan: -0.85, pulses: 2 },
    { f: 3920, amp: 0.06, pan: 0.85, pulses: 4 },
  ].map((b) => {
    const o = osc(E, "sine", b.f);
    const g = gain(E, 0);
    const p = panner(E, b.pan);
    chain(o, g, p, lp);
    o.start();
    const pp = rr(0.026, 0.036);
    const rate = rr(0.65, 1.05);
    const run = every(
      () => rate * rr(0.92, 1.08) + (R() < 0.14 ? rr(3, 8) : 0),
      (T) => {
        for (let k = 0; k < b.pulses; k++) {
          const s = T + k * pp;
          g.gain.setValueAtTime(0, s);
          g.gain.linearRampToValueAtTime(b.amp, s + 0.004);
          g.gain.linearRampToValueAtTime(0, s + pp * 0.62);
        }
        o.frequency.setValueAtTime(b.f * rr(0.995, 1.005), T);
      },
      rr(0, 1),
    );
    return { o, run };
  });
  return {
    out,
    tick: (t, u, l) => bugs.forEach((b, i) => (i < 1 + Math.round(l * 2.5) ? b.run(t, u, l) : 0)),
    stop: () => (bugs.forEach((b) => b.o.stop()), out.disconnect()),
  };
};

/** Qushlar: chumchuqlar chirqillashi va bulbulning suyuq hushtagi */
const birds: Maker = (E) => {
  const out = outWith(E, 0.35);
  const chirp = (T: number, dest: AudioNode, f: number, dur: number, amp: number) => {
    const o = osc(E, "sine", f);
    const g = gain(E, 0);
    o.frequency.setValueAtTime(f * 0.82, T);
    o.frequency.exponentialRampToValueAtTime(f * 1.32, T + dur * 0.35);
    o.frequency.exponentialRampToValueAtTime(f * 0.96, T + dur);
    pluck(g.gain, T, amp, 0.008, dur);
    chain(o, g, dest);
    o.start(T);
    o.stop(T + dur + 0.05);
  };
  const sparrow = (T: number) => {
    const d = gain(E, rr(0.35, 1));
    chain(d, panner(E, rr(-0.85, 0.85)), out);
    const n = 2 + Math.floor(R() * 5);
    const base = rr(2600, 3700);
    let s = T;
    for (let i = 0; i < n; i++) {
      chirp(s, d, base * rr(0.94, 1.06), rr(0.045, 0.085), 0.22);
      s += rr(0.085, 0.17);
    }
    return s - T;
  };
  const SCALE = [1480, 1660, 1860, 2090, 2350, 2640, 2960];
  const bulbul = (T: number) => {
    const d = gain(E, rr(0.4, 1));
    chain(d, panner(E, rr(-0.7, 0.7)), out);
    const o = osc(E, "sine", 2000);
    const g = gain(E, 0);
    const vib = osc(E, "sine", rr(9, 14));
    const vg = gain(E, rr(15, 35));
    chain(vib, vg);
    vg.connect(o.frequency);
    chain(o, g, d);
    let s = T;
    const n = 3 + Math.floor(R() * 4);
    let f = pick(SCALE);
    o.frequency.setValueAtTime(f, T);
    for (let i = 0; i < n; i++) {
      f = pick(SCALE);
      const dur = rr(0.09, 0.22);
      o.frequency.setTargetAtTime(f, s, 0.018);
      g.gain.setTargetAtTime(0.18, s, 0.012);
      g.gain.setTargetAtTime(0.0001, s + dur, 0.025);
      s += dur + rr(0.03, 0.12);
    }
    o.start(T);
    vib.start(T);
    o.stop(s + 0.3);
    vib.stop(s + 0.3);
    return s - T;
  };
  const tick = every(
    (l) => rr(1.1, 4.5) / Math.max(0.3, l),
    (T) => (R() < 0.62 ? sparrow(T) : bulbul(T)),
    0.4,
  );
  return { out, tick, stop: () => out.disconnect() };
};

/** Musichalar (kaptarlar): yumshoq, bo'g'iq "ku-ku-kuu" */
const doves: Maker = (E) => {
  const out = outWith(E, 0.3);
  const lp = filt(E, "lowpass", 1300, 0.6);
  lp.connect(out);
  const phrase = (T: number, notes: [number, number][], gap: number, f: number, amp: number, dest: AudioNode) => {
    const o = osc(E, "sine", f);
    const o2 = osc(E, "sine", f * 2);
    const g2 = gain(E, 0.09);
    const e = gain(E, 0);
    const am = gain(E, 0.78);
    const lfo = osc(E, "sine", rr(16, 24));
    const lg = gain(E, 0.22);
    chain(lfo, lg);
    lg.connect(am.gain);
    chain(o, e);
    chain(o2, g2, e);
    chain(e, am, dest);
    let s = T;
    for (const [k, dur] of notes) {
      o.frequency.setValueAtTime(f * k * 1.03, s);
      o.frequency.exponentialRampToValueAtTime(f * k * 0.95, s + dur);
      o2.frequency.setValueAtTime(f * k * 2.06, s);
      o2.frequency.exponentialRampToValueAtTime(f * k * 1.9, s + dur);
      e.gain.setValueAtTime(0, s);
      e.gain.linearRampToValueAtTime(amp, s + Math.min(0.07, dur * 0.4));
      e.gain.setValueAtTime(amp, s + dur * 0.7);
      e.gain.linearRampToValueAtTime(0, s + dur);
      s += dur + gap;
    }
    [o, o2, lfo].forEach((x) => (x.start(T), x.stop(s + 0.1)));
    return s - T;
  };
  const call = (T: number) => {
    const d = panner(E, rr(-0.7, 0.7));
    const dist = gain(E, rr(0.45, 1));
    chain(dist, d, lp);
    let s = T;
    if (R() < 0.55) {
      // hakka musicha: "ku-KUU-ku"
      const f = rr(470, 560);
      const reps = 2 + Math.floor(R() * 3);
      for (let i = 0; i < reps; i++) s += phrase(s, [[1, 0.28], [1.07, 0.55], [0.93, 0.38]], 0.12, f, 0.22, dist) + rr(0.7, 1.1);
    } else {
      // kulayotgan musicha: tez, bo'g'iq "ku-ku-ku-kuu-ku"
      const f = rr(540, 640);
      const reps = 1 + Math.floor(R() * 2);
      const contour = [1, 1.04, 1.1, 1.13, 1.07, 1.0, 0.96].slice(0, 5 + Math.floor(R() * 3));
      for (let i = 0; i < reps; i++) s += phrase(s, contour.map((k) => [k, rr(0.12, 0.17)] as [number, number]), 0.05, f, 0.2, dist) + rr(0.8, 1.4);
    }
    return s - T;
  };
  const tick = every((l) => rr(4, 12) / Math.max(0.35, l), call, 0.8);
  return { out, tick, stop: () => out.disconnect() };
};

/** Peshin jaziramasidagi saratonlar — uzoqdan, to'lqinsimon */
const cicadas: Maker = (E) => {
  const out = outWith(E, 0.2);
  const a = loop(E, E.white);
  const bp = filt(E, "bandpass", 5600, 5);
  const am = gain(E, 0.55);
  const sw = gain(E, 0);
  const lfo = osc(E, "sine", 92);
  const lg = gain(E, 0.45);
  chain(lfo, lg);
  lg.connect(am.gain);
  lfo.start();
  chain(a, bp, am, sw, out);
  const tick = every(
    () => rr(4, 12),
    (T) => {
      const hold = rr(4, 8);
      sw.gain.setTargetAtTime(rr(0.6, 1), T, 1.3);
      sw.gain.setTargetAtTime(0, T + hold, 1.6);
      return hold + 3;
    },
  );
  return { out, tick, stop: () => (a.stop(), lfo.stop(), out.disconnect()) };
};

function bubble(E: Env, T: number, dest: AudioNode, amp: number, lo = 300, hi = 850) {
  const f = rr(lo, hi);
  const o = osc(E, "sine", f);
  const g = gain(E, 0);
  const dur = rr(0.02, 0.05);
  o.frequency.setValueAtTime(f, T);
  o.frequency.exponentialRampToValueAtTime(f * rr(1.8, 2.7), T + dur);
  pluck(g.gain, T, amp, 0.004, dur + 0.03);
  chain(o, g, panner(E, rr(-0.6, 0.6)), dest);
  o.start(T);
  o.stop(T + dur + 0.08);
}

/** Bog'dagi ariq: past shildirash va pufakchalar */
const stream: Maker = (E) => {
  const out = outWith(E, 0.25);
  const a = loop(E, E.brown);
  const lp = filt(E, "lowpass", 650, 0.5);
  const ga = gain(E, 0.4);
  chain(a, lp, ga, out);
  const b = loop(E, E.pink);
  const bp = filt(E, "bandpass", 1500, 1.4);
  const gb = gain(E, 0.12);
  chain(b, bp, gb, out);
  const mod = every(
    () => rr(0.08, 0.2),
    (T) => {
      bp.frequency.setTargetAtTime(rr(900, 2500), T, 0.05);
      gb.gain.setTargetAtTime(rr(0.05, 0.28), T, 0.05);
    },
  );
  const bub = every(
    () => rr(0.04, 0.26),
    (T) => bubble(E, T, out, rr(0.02, 0.08)),
  );
  return { out, tick: (t, u, l) => (mod(t, u, l), bub(t, u, l)), stop: () => (a.stop(), b.stop(), out.disconnect()) };
};

/** Obdastadan quyilayotgan tahorat suvi */
const pour: Maker = (E) => {
  const out = outWith(E, 0.3);
  const a = loop(E, E.pink);
  const bp = filt(E, "bandpass", 950, 1.2);
  const hp = filt(E, "highpass", 260, 0.5);
  const gp = gain(E, 0);
  chain(a, bp, hp, gp, out);
  const tick = every(
    () => rr(6, 13),
    (T) => {
      const len = rr(2.5, 5);
      gp.gain.setTargetAtTime(0.7, T, 0.12);
      for (let s = T + 0.1; s < T + len; s += rr(0.07, 0.15)) {
        gp.gain.setTargetAtTime(rr(0.45, 0.95), s, 0.04);
        bp.frequency.setTargetAtTime(rr(700, 1350), s, 0.06);
        if (R() < 0.55) bubble(E, s, out, rr(0.03, 0.09), 400, 1100);
      }
      gp.gain.setTargetAtTime(0, T + len, 0.25);
      return len;
    },
    1,
  );
  return { out, tick, stop: () => (a.stop(), out.disconnect()) };
};

/** Quduq va tahorat joyidagi tomchilar */
const drips: Maker = (E) => {
  const out = outWith(E, 0.55);
  const drop = (T: number) => {
    const f = rr(780, 1400);
    const o = osc(E, "sine", f);
    const g = gain(E, 0);
    o.frequency.setValueAtTime(f, T);
    o.frequency.exponentialRampToValueAtTime(f * rr(1.8, 2.8), T + rr(0.02, 0.04));
    pluck(g.gain, T, rr(0.12, 0.3), 0.003, 0.11);
    chain(o, g, panner(E, rr(-0.5, 0.5)), out);
    o.start(T);
    o.stop(T + 0.18);
  };
  const tick = every(
    (l) => rr(0.7, 2.6) / Math.max(0.3, l),
    (T) => {
      drop(T);
      if (R() < 0.25) drop(T + rr(0.12, 0.3));
    },
  );
  return { out, tick, stop: () => out.disconnect() };
};

function click(E: Env, T: number, dest: AudioNode, amp: number, lo: number, hi: number, pan = 0) {
  const d = rr(0.002, 0.012);
  const s = burst(E, E.white, T, d + 0.02);
  const bp = filt(E, "bandpass", rr(lo, hi), 0.8);
  const g = gain(E, 0);
  pluck(g.gain, T, amp, 0.001, d + 0.012);
  chain(s, bp, g, panner(E, pan), dest);
}

/** O'choq olovi: past g'uvullash va chirsillash */
const fire: Maker = (E) => {
  const out = outWith(E, 0.2);
  const a = loop(E, E.brown);
  const lp = filt(E, "lowpass", 320, 0.6);
  const ga = gain(E, 0.3);
  chain(a, lp, ga, out);
  const roar = every(
    () => rr(0.6, 1.6),
    (T) => {
      ga.gain.setTargetAtTime(rr(0.15, 0.4), T, 0.4);
    },
  );
  const crack = every(
    () => (R() < 0.3 ? rr(0.015, 0.06) : rr(0.08, 0.6)),
    (T) => click(E, T, out, rr(0.05, 0.45), 1500, 6000, rr(-0.3, 0.3)),
  );
  return { out, tick: (t, u, l) => (roar(t, u, l), crack(t, u, l)), stop: () => (a.stop(), out.disconnect()) };
};

/** Xurmo barglari va tomlarga tushayotgan yomg'ir */
const rain: Maker = (E) => {
  const out = outWith(E, 0.25);
  const a = loop(E, E.pink);
  const hp = filt(E, "highpass", 420, 0.5);
  const lp = filt(E, "lowpass", 7000, 0.5);
  const ga = gain(E, 0.55);
  chain(a, hp, lp, ga, out);
  const b = loop(E, E.brown);
  const lb = filt(E, "lowpass", 260, 0.5);
  const gb = gain(E, 0.22);
  chain(b, lb, gb, out);
  const drops = every(
    () => rr(0.03, 0.09),
    (T) => click(E, T, out, rr(0.01, 0.07), 2500, 7000, rr(-1, 1)),
  );
  return { out, tick: drops, stop: () => (a.stop(), b.stop(), out.disconnect()) };
};

/** Qumda tuyalar qadami (qo'ng'iroqsiz karvon) */
const steps: Maker = (E) => {
  const out = outWith(E, 0.1);
  const step = (T: number, acc: number, pan: number) => {
    const s = burst(E, E.brown, T, 0.14);
    const lp = filt(E, "lowpass", 190, 0.7);
    const g = gain(E, 0);
    pluck(g.gain, T, 0.55 * acc, 0.012, 0.13);
    chain(s, lp, g, panner(E, pan), out);
    const c = burst(E, E.white, T + 0.006, 0.07);
    const bp = filt(E, "bandpass", rr(1800, 2600), 0.7);
    const g2 = gain(E, 0);
    pluck(g2.gain, T + 0.006, 0.07 * acc, 0.006, 0.07);
    chain(c, bp, g2, panner(E, pan), out);
  };
  const camels = [0, 1].map((i) => {
    let k = 0;
    const pan = i ? 0.25 : -0.2;
    return every(
      () => rr(0.43, 0.49),
      (T) => step(T, [1, 0.6, 0.85, 0.5][k++ % 4] * (i ? 0.6 : 1), pan),
      i * 0.23,
    );
  });
  return { out, tick: (t, u, l) => camels.forEach((c) => c(t, u, l)), stop: () => out.disconnect() };
};

/** Bozor: tarozi pallasi va tangalar jarangi */
const clink: Maker = (E) => {
  const out = outWith(E, 0.45);
  const ring = (T: number, k: number, amp: number, pan: number) => {
    const p = panner(E, pan);
    p.connect(out);
    [
      [2350, 1],
      [3720, 0.55],
      [5130, 0.35],
    ].forEach(([f, a]) => {
      const o = osc(E, "sine", f * k);
      const g = gain(E, 0);
      pluck(g.gain, T, amp * a, 0.002, rr(0.22, 0.4));
      chain(o, g, p);
      o.start(T);
      o.stop(T + 0.5);
    });
  };
  const tick = every(
    (l) => rr(2.5, 7) / Math.max(0.3, l),
    (T) => {
      const n = 1 + Math.floor(R() * 3);
      const pan = rr(-0.7, 0.7);
      for (let i = 0; i < n; i++) ring(T + i * rr(0.09, 0.16), rr(0.88, 1.15), rr(0.05, 0.12), pan);
    },
  );
  return { out, tick, stop: () => out.disconnect() };
};

/** Asalarilar uchib o'tishi */
const bees: Maker = (E) => {
  const out = outWith(E, 0.1);
  const tick = every(
    () => rr(4, 10),
    (T) => {
      const dur = rr(2.5, 4.5);
      const o = osc(E, "sawtooth", rr(200, 250));
      const vib = osc(E, "sine", rr(6, 9));
      const vg = gain(E, 4);
      chain(vib, vg);
      vg.connect(o.frequency);
      const bp = filt(E, "bandpass", 520, 0.7);
      const lp = filt(E, "lowpass", 1600, 0.5);
      const g = gain(E, 0);
      const p = panner(E, -0.9);
      const dir = R() < 0.5 ? 1 : -1;
      if (p.pan) {
        p.pan.setValueAtTime(-0.9 * dir, T);
        p.pan.linearRampToValueAtTime(0.9 * dir, T + dur);
      }
      g.gain.setValueAtTime(0, T);
      g.gain.linearRampToValueAtTime(0.09, T + dur * 0.4);
      g.gain.linearRampToValueAtTime(0, T + dur);
      chain(o, bp, lp, g, p, out);
      o.start(T);
      vib.start(T);
      o.stop(T + dur + 0.05);
      vib.stop(T + dur + 0.05);
      return dur;
    },
    1,
  );
  return { out, tick, stop: () => out.disconnect() };
};

/** Kamondan otilgan o'q: shuvullash va nishonga tegish */
const arrows: Maker = (E) => {
  const out = outWith(E, 0.3);
  const tick = every(
    () => rr(3.5, 7),
    (T) => {
      const s = burst(E, E.white, T, 0.36);
      const bp = filt(E, "bandpass", 600, 2.5);
      bp.frequency.setValueAtTime(600, T);
      bp.frequency.exponentialRampToValueAtTime(2800, T + 0.3);
      const g = gain(E, 0);
      g.gain.setValueAtTime(0, T);
      g.gain.linearRampToValueAtTime(0.55, T + 0.12);
      g.gain.exponentialRampToValueAtTime(0.0001, T + 0.33);
      const p = panner(E, -0.7);
      if (p.pan) {
        p.pan.setValueAtTime(-0.7, T);
        p.pan.linearRampToValueAtTime(0.55, T + 0.33);
      }
      chain(s, bp, g, p, out);
      const H = T + 0.36;
      const o = osc(E, "sine", 160);
      o.frequency.setValueAtTime(160, H);
      o.frequency.exponentialRampToValueAtTime(62, H + 0.12);
      const og = gain(E, 0);
      pluck(og.gain, H, 0.4, 0.003, 0.17);
      const hp2 = panner(E, 0.55);
      chain(o, og, hp2, out);
      o.start(H);
      o.stop(H + 0.25);
      const n = burst(E, E.brown, H, 0.06);
      const nl = filt(E, "lowpass", 600, 0.7);
      const ng = gain(E, 0);
      pluck(ng.gain, H, 0.35, 0.002, 0.07);
      chain(n, nl, ng, hp2);
    },
    1.2,
  );
  return { out, tick, stop: () => out.disconnect() };
};

export const MAKERS: Record<Layer, Maker> = { wind, rustle, crickets, birds, doves, cicadas, stream, pour, drips, fire, rain, steps, clink, bees, arrows };

/** Har qatlamning umumiy balandligi (aralashma muvozanati) */
export const LAYER_GAIN: Record<Layer, number> = {
  wind: 0.5,
  rustle: 0.22,
  crickets: 0.3,
  birds: 0.8,
  doves: 0.75,
  cicadas: 0.35,
  stream: 0.35,
  pour: 0.45,
  drips: 0.7,
  fire: 0.35,
  rain: 0.6,
  steps: 0.7,
  clink: 0.6,
  bees: 0.7,
  arrows: 0.55,
};

/* ─────────────── Dvigatel ─────────────── */

const MASTER = 1.5;
const LOOKAHEAD = 0.6;

class Engine {
  ctx: AudioContext | null = null;
  E: Env | null = null;
  master: GainNode | null = null;
  voices = new Map<Layer, { v: Voice; level: number; quiet: number }>();
  mix: Mix = {};
  vol = 0.65;
  on = false;
  timer = 0;
  offTimer = 0;

  private build() {
    const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AC) return false;
    const ctx = new AC();
    const master = ctx.createGain();
    master.gain.value = 0;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -16;
    comp.ratio.value = 3;
    comp.knee.value = 12;
    const soft = ctx.createBiquadFilter();
    soft.type = "lowpass";
    soft.frequency.value = 11000;
    const dry = ctx.createGain();
    const verbIn = ctx.createGain();
    const conv = ctx.createConvolver();
    conv.buffer = impulse(ctx);
    const wet = ctx.createGain();
    wet.gain.value = 0.32;
    dry.connect(soft).connect(master);
    verbIn.connect(conv).connect(wet).connect(master);
    master.connect(comp).connect(ctx.destination);
    this.ctx = ctx;
    this.master = master;
    this.E = makeEnv(ctx, dry, verbIn);
    document.addEventListener("visibilitychange", () => {
      if (!this.ctx) return;
      if (document.hidden) void this.ctx.suspend();
      else if (this.on) void this.ctx.resume();
    });
    return true;
  }

  /** Foydalanuvchi bosganda chaqiriladi (brauzerlar ovozni shundagina ruxsat etadi) */
  start() {
    if (!this.ctx && !this.build()) return false;
    const ctx = this.ctx!;
    clearTimeout(this.offTimer);
    void ctx.resume();
    this.on = true;
    this.master!.gain.cancelScheduledValues(ctx.currentTime);
    this.master!.gain.setTargetAtTime(this.level(), ctx.currentTime, 0.8);
    this.apply();
    if (!this.timer) this.timer = window.setInterval(() => this.tick(), 120);
    this.tick();
    return true;
  }

  stop() {
    this.on = false;
    if (!this.ctx) return;
    this.master!.gain.setTargetAtTime(0, this.ctx.currentTime, 0.25);
    clearTimeout(this.offTimer);
    this.offTimer = window.setTimeout(() => {
      if (this.on) return;
      clearInterval(this.timer);
      this.timer = 0;
      void this.ctx?.suspend();
    }, 1200);
  }

  setVolume(v: number) {
    this.vol = v;
    if (this.ctx && this.on) this.master!.gain.setTargetAtTime(this.level(), this.ctx.currentTime, 0.3);
  }

  /** Azon yangraganda tabiat ovozlari pasayadi */
  ducked = false;
  level() {
    return this.vol * MASTER * (this.ducked ? 0.1 : 1);
  }
  duck(on: boolean) {
    if (this.ducked === on) return;
    this.ducked = on;
    if (this.ctx && this.on) this.master!.gain.setTargetAtTime(this.level(), this.ctx.currentTime, on ? 0.35 : 1.4);
  }

  setMix(m: Mix) {
    this.mix = m;
    if (this.on) this.apply();
  }

  private apply() {
    const ctx = this.ctx!;
    const keys = new Set<Layer>([...(Object.keys(this.mix) as Layer[]), ...this.voices.keys()]);
    for (const k of keys) {
      const level = this.mix[k] || 0;
      let rec = this.voices.get(k);
      if (!rec && level > 0.01) {
        rec = { v: MAKERS[k](this.E!), level: 0, quiet: 0 };
        this.voices.set(k, rec);
      }
      if (!rec) continue;
      rec.level = level;
      rec.v.out.gain.setTargetAtTime(level * LAYER_GAIN[k], ctx.currentTime, 1.1);
    }
  }

  private tick() {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== "running") return;
    const t = ctx.currentTime;
    for (const [k, rec] of this.voices) {
      if (rec.level > 0.01) {
        rec.quiet = 0;
        rec.v.tick(t, t + LOOKAHEAD, rec.level);
      } else {
        rec.quiet = rec.quiet || t;
        if (t - rec.quiet > 8) {
          rec.v.stop();
          this.voices.delete(k);
        }
      }
    }
  }
}

const engine = new Engine();

/* ─────────────── Sahifalar uchun ─────────────── */

type Want = { scene: SceneId; tod?: Tod };
let base: Want = { scene: "day", tod: "noon" };
const stack: { id: number; w: Want }[] = [];
let seq = 0;

const current = () => (stack.length ? stack[stack.length - 1].w : base);
const update = () => {
  const w = current();
  engine.setMix(mixFor(w.scene, w.tod));
};

/** Sahifa ochiq turganda uning sahnasi ovozi yangraydi */
export function useAmbience(scene: SceneId | null, tod?: Tod) {
  useEffect(() => {
    if (!scene) return;
    const id = ++seq;
    stack.push({ id, w: { scene, tod } });
    update();
    return () => {
      const i = stack.findIndex((x) => x.id === id);
      if (i >= 0) stack.splice(i, 1);
      update();
    };
  }, [scene, tod]);
}

/** Sahnasiz sahifalarda — hozirgi vaqtga mos umumiy muhit */
export function setAmbienceBase(scene: SceneId, tod?: Tod) {
  base = { scene, tod };
  if (!stack.length) update();
}

export const startSound = () => {
  update();
  return engine.start();
};
export const stopSound = () => engine.stop();
export const setSoundVolume = (v: number) => engine.setVolume(v);
export const setDuck = (on: boolean) => engine.duck(on);
export const soundPlaying = () => engine.on;
export const nowPlaying = () => describe(mixFor(current().scene, current().tod));
