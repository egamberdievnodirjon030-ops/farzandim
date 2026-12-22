/** Mikrofon → tahlil oqimi (ear.worker.ts) */
import EarWorker from "./ear.worker?worker";
import type { FromEar, ToEar } from "./ear.worker";
import { ListenError, type Listen } from "./engine";

/** Mikrofon ovozini 2048 namunadan to'plab beradi */
const TAP = `registerProcessor("ihyo-ear", class extends AudioWorkletProcessor {
  constructor() { super(); this.b = new Float32Array(2048); this.n = 0; }
  process(i) {
    const c = i[0] && i[0][0];
    if (!c) return true;
    this.b.set(c, this.n);
    if ((this.n += c.length) >= 2048) {
      this.port.postMessage(this.b, [this.b.buffer]);
      this.b = new Float32Array(2048);
      this.n = 0;
    }
    return true;
  }
});`;
/** Tahlil ovozdan shuncha orqada qolsa, foydalanuvchiga aytiladi (ms) */
const LAG = 6000;

let ear: { w: Worker; ready: Promise<void> } | null = null;
const subs = new Set<(m: FromEar) => void>();
let part = 0;

/** Modelni tayyorlab qo'yish (telefonda ilova ichidan, 1–3 soniya) */
export function warm() {
  if (ear) return ear;
  const w: Worker = new EarWorker();
  w.onmessage = (e: MessageEvent<FromEar>) => {
    if (e.data.t === "load") part = e.data.f;
    for (const f of [...subs]) f(e.data);
  };
  const ready = new Promise<void>((ok, no) => {
    const f = (m: FromEar) => {
      if (m.t !== "ready" && m.t !== "bad") return;
      subs.delete(f);
      if (m.t === "ready") return ok();
      console.warn("Ihyo tilovat:", m.m);
      release();
      no(new ListenError("load"));
    };
    subs.add(f);
    w.onerror = (e) => f({ t: "bad", m: e.message });
  });
  ready.catch(() => {});
  ear = { w, ready };
  send({ t: "open" });
  return ear;
}
const send = (m: ToEar, x: Transferable[] = []) => ear?.w.postMessage(m, x);

/** Mushaf yopilganda xotira bo'shatiladi */
export function release() {
  ear?.w.terminate();
  ear = null;
  part = 0;
}

let seq = 0;

export const listen: Listen = async (p, h) => {
  const ctx = new AudioContext();
  void ctx.resume().catch(() => {});
  let mic: MediaStream | null = null;
  const close = () => {
    mic?.getTracks().forEach((t) => t.stop());
    if (ctx.state !== "closed") void ctx.close().catch(() => {});
  };
  h.signal.addEventListener("abort", close);
  const gone = () => {
    if (h.signal.aborted) {
      close();
      throw new ListenError("load");
    }
  };
  try {
    // shovqin bosish va tekislash harf tovushlarini buzadi: xom ovoz olinadi
    mic = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  } catch (e) {
    close();
    const n = (e as Error)?.name;
    throw new ListenError(n === "NotAllowedError" || n === "SecurityError" ? "denied" : "nomic");
  }
  gone();
  h.load(part);
  const id = ++seq;
  let sent = 0;
  let slow = false;
  let live = false;
  let ended = () => {};
  const over = new Promise<void>((r) => (ended = r));
  const sub = (m: FromEar) => {
    if (m.t === "load") h.load(m.f);
    else if (m.t === "ev" && m.id === id) h.event(m.e);
    else if (m.t === "ended" && m.id === id) ended();
    else if (m.t === "at" && !slow && sent - m.ms > LAG) {
      slow = true;
      h.slow();
    } else if (m.t === "bad" && live) {
      release();
      ended();
      h.fail();
    }
  };
  const drop = () => {
    subs.delete(sub);
    h.signal.removeEventListener("abort", close);
  };
  const { ready } = warm();
  subs.add(sub);
  try {
    await ready;
    gone();
    const url = URL.createObjectURL(new Blob([TAP], { type: "application/javascript" }));
    await ctx.audioWorklet.addModule(url).finally(() => URL.revokeObjectURL(url));
    if (ctx.state === "suspended") await ctx.resume();
    gone();
  } catch (e) {
    drop();
    close();
    throw e instanceof ListenError ? e : new ListenError("nomic");
  }
  live = true;
  send({ t: "start", id, part: p });
  const tap = new AudioWorkletNode(ctx, "ihyo-ear");
  const mute = ctx.createGain();
  mute.gain.value = 0;
  ctx.createMediaStreamSource(mic).connect(tap).connect(mute).connect(ctx.destination);
  tap.port.onmessage = ({ data }: MessageEvent<Float32Array>) => {
    let q = 0;
    for (const v of data) q += v * v;
    // −55 dB … −15 dB → 0…1
    h.level(Math.min(1, Math.max(0, (10 * Math.log10(q / data.length + 1e-9) + 55) / 40)));
    sent += (data.length / ctx.sampleRate) * 1000;
    send({ t: "pcm", d: data, r: ctx.sampleRate }, [data.buffer]);
  };
  // qo'ng'iroq kelsa yoki boshqa ilova mikrofonni olsa
  mic.getAudioTracks()[0].onended = () => h.fail();
  return {
    stop: async () => {
      tap.port.onmessage = null;
      close();
      send({ t: "stop" });
      // orqada qolgan ovoz ham tahlil qilinsin, lekin cheksiz kutilmaydi
      await Promise.race([over, new Promise((r) => setTimeout(r, 20000))]);
      drop();
    },
  };
};
