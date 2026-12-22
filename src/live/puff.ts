/** Chiroq ovozi: puflab o'chirish yoki pilikning "pov" etib yonishi */
let ctx: AudioContext | null = null;

export function puff(lit: boolean) {
  const AC = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return;
  ctx ||= new AC();
  if (ctx.state === "suspended") void ctx.resume();
  const t = ctx.currentTime + 0.01;
  const len = lit ? 0.5 : 0.34;
  const n = Math.round(ctx.sampleRate * len);
  const b = ctx.createBuffer(1, n, ctx.sampleRate);
  const d = b.getChannelData(0);
  let br = 0;
  for (let i = 0; i < n; i++) {
    const x = i / n;
    br = br * 0.92 + (Math.random() * 2 - 1) * 0.08;
    const env = lit ? Math.min(1, x / 0.05) * (1 - x) ** 2.6 : Math.sin(Math.min(1, x / 0.35) * 1.57) * (1 - x) ** 1.4;
    d[i] = br * env * 5;
  }
  const s = ctx.createBufferSource();
  s.buffer = b;
  const f = ctx.createBiquadFilter();
  f.type = "bandpass";
  f.Q.value = 0.5;
  f.frequency.setValueAtTime(lit ? 260 : 900, t);
  f.frequency.exponentialRampToValueAtTime(lit ? 700 : 380, t + len);
  const g = ctx.createGain();
  g.gain.value = lit ? 0.3 : 0.26;
  s.connect(f).connect(g).connect(ctx.destination);
  s.start(t);
  s.onended = () => g.disconnect();
}
