/** Varaq ag'darilgan ovoz: qog'oz ishqalanishi va havoning yengil shovqini */
let ctx: AudioContext | null = null;

export function wakeAudio() {
  const AC = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AC) return;
  ctx ||= new AC();
  if (ctx.state === "suspended") void ctx.resume();
}

export function rustle(k = 0.7) {
  if (!ctx || ctx.state !== "running") return;
  const t = ctx.currentTime + 0.01;
  const len = 0.46 + Math.random() * 0.14;
  const n = Math.round(ctx.sampleRate * len);
  const b = ctx.createBuffer(1, n, ctx.sampleRate);
  const d = b.getChannelData(0);
  let cr = 0;
  for (let i = 0; i < n; i++) {
    const x = i / n;
    // qog'oz tolalarining mayda qirsillashi
    if (Math.random() < 0.0022 * (1 - x)) cr = 0.55 + Math.random() * 0.9;
    cr *= 0.9935;
    const env = Math.min(1, x / 0.12) * (1 - x) ** 1.7 * (0.55 + 0.45 * Math.sin(x * 9 + 0.6));
    d[i] = (Math.random() * 2 - 1) * (env * 0.5 + cr * 0.42 * (1 - x));
  }
  const s = ctx.createBufferSource();
  s.buffer = b;
  const hp = ctx.createBiquadFilter();
  hp.type = "highpass";
  hp.frequency.value = 520;
  const bp = ctx.createBiquadFilter();
  bp.type = "bandpass";
  bp.Q.value = 0.55;
  bp.frequency.setValueAtTime(1500, t);
  bp.frequency.exponentialRampToValueAtTime(4300, t + len * 0.45);
  bp.frequency.exponentialRampToValueAtTime(1900, t + len);
  const g = ctx.createGain();
  g.gain.value = 0.34 * k;
  s.connect(hp).connect(bp).connect(g).connect(ctx.destination);
  s.start(t);
  s.onended = () => g.disconnect();
}
