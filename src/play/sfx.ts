/** O'yindagi tovushlar: hammasi shu yerda hosil qilinadi, yozib olingan fayl yo'q */
import { getState } from "../lib/store";

let ctx: AudioContext | null = null;
let noise: AudioBuffer | null = null;
function ac() {
  if (!getState().settings.beadSound) return null;
  const AC = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return null;
  ctx ||= new AC();
  if (ctx.state === "suspended") void ctx.resume();
  if (!noise) {
    noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  return ctx;
}
function hiss(f0: number, f1: number, q: number, len: number, vol: number, rise = 0.02) {
  const c = ac();
  if (!c) return;
  const t = c.currentTime + 0.005;
  const s = c.createBufferSource();
  s.buffer = noise;
  const f = c.createBiquadFilter();
  f.type = "bandpass";
  f.Q.value = q;
  f.frequency.setValueAtTime(f0, t);
  f.frequency.exponentialRampToValueAtTime(f1, t + len);
  const g = c.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(vol, t + rise);
  g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  s.connect(f).connect(g).connect(c.destination);
  s.start(t, Math.random() * 1.4, len + 0.05);
  s.onended = () => g.disconnect();
}
function tone(f: number, len: number, vol: number, at = 0, type: OscillatorType = "sine", f1 = f) {
  const c = ac();
  if (!c) return;
  const t = c.currentTime + 0.005 + at;
  const o = c.createOscillator();
  o.type = type;
  o.frequency.setValueAtTime(f, t);
  o.frequency.exponentialRampToValueAtTime(f1, t + len);
  const g = c.createGain();
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(vol, t + 0.008);
  g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g).connect(c.destination);
  o.start(t);
  o.stop(t + len + 0.02);
  o.onended = () => g.disconnect();
}

export const sfx = {
  /** sopol yoki yog'och buyum joyiga qo'yildi */
  tok() {
    tone(310, 0.09, 0.16, 0, "triangle", 170);
    hiss(1500, 600, 1.2, 0.05, 0.16, 0.003);
  },
  splash() {
    hiss(2600, 900, 0.7, 0.34, 0.2, 0.012);
    tone(720, 0.12, 0.05, 0.03, "sine", 1180);
  },
  sweep(p = 1) {
    hiss(2100, 1300, 0.5, 0.2, 0.07 * p, 0.05);
  },
  brush() {
    hiss(4200, 3000, 0.8, 0.11, 0.06, 0.02);
  },
  step() {
    hiss(420, 180, 0.8, 0.13, 0.3, 0.008);
    hiss(2600, 1500, 0.6, 0.08, 0.05, 0.01);
  },
  creak() {
    tone(180, 0.26, 0.05, 0, "sawtooth", 236);
    tone(96, 0.2, 0.09, 0.2, "triangle", 70);
  },
  /** ish bitdi: tasbeh donasidek yengil, ikki marta */
  done() {
    tone(1240, 0.16, 0.05);
    tone(1660, 0.24, 0.045, 0.1);
  },
  /** xato: past, yumshoq */
  no() {
    tone(196, 0.2, 0.1, 0, "sine", 160);
  },
};

/** Suv quyilishi: idish to'lgan sari tovush ingichkalashadi */
export function pourSound() {
  const c = ac();
  if (!c) return { level: () => undefined, stop: () => undefined };
  const s = c.createBufferSource();
  s.buffer = noise;
  s.loop = true;
  const a = c.createBiquadFilter();
  a.type = "bandpass";
  a.Q.value = 2.4;
  a.frequency.value = 520;
  const b = c.createBiquadFilter();
  b.type = "highpass";
  b.frequency.value = 2400;
  const g = c.createGain();
  g.gain.value = 0.0001;
  const g2 = c.createGain();
  g2.gain.value = 0.16;
  s.connect(a).connect(g);
  s.connect(b).connect(g2).connect(g);
  g.connect(c.destination);
  s.start();
  g.gain.exponentialRampToValueAtTime(0.24, c.currentTime + 0.12);
  return {
    level: (q: number) => a.frequency.setTargetAtTime(480 + 900 * q, c.currentTime, 0.05),
    stop: () => {
      g.gain.cancelScheduledValues(c.currentTime);
      g.gain.setTargetAtTime(0.0001, c.currentTime, 0.05);
      s.stop(c.currentTime + 0.35);
      s.onended = () => g.disconnect();
    },
  };
}
