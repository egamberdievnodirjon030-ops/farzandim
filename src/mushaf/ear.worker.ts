/**
 * Tilovat tahlili alohida oqimda ishlaydi: kitob va sham animatsiyasi qotmaydi.
 * Model, tilovat matni va hisoblash moduli ilova ichida; tashqi manzilga murojaat yo'q, statistika yuborilmaydi.
 */
import ref from "@tilawa/core/assets/ref-v3.json?url";
import type { TilawaSession } from "@tilawa/core";
import { createTilawa, type Tilawa } from "@tilawa/core/web";
import wasm from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";
import type { Ev, Part } from "./track";
import lite from "./voice/lite.onnx?url";
import word from "./voice/word.onnx?url";

export type ToEar = { t: "open" } | { t: "start"; id: number; part: Part } | { t: "pcm"; d: Float32Array; r: number } | { t: "stop" };
export type FromEar = { t: "load"; f: number } | { t: "ready" } | { t: "bad"; m: string } | { t: "ev"; id: number; e: Ev } | { t: "at"; ms: number } | { t: "ended"; id: number };

const post = (m: FromEar) => (self as unknown as { postMessage(m: FromEar): void }).postMessage(m);

const FILES: [string, string, number][] = [
  ["tilawa-v3-lite", lite, 24869045],
  ["reference/ref-v3", ref, 8517268],
  ["tilawa-v5-word", word, 2293351],
];
const TOTAL = FILES.reduce((n, f) => n + f[2], 0);
const got = new Map<string, number>();

async function file([k, url, size]: (typeof FILES)[number]) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} ${k}`);
  const out = new Uint8Array(size);
  let n = 0;
  const tell = () => {
    got.set(k, n);
    post({ t: "load", f: (0.85 * [...got.values()].reduce((a, b) => a + b, 0)) / TOTAL });
  };
  if (!r.body) {
    const b = new Uint8Array(await r.arrayBuffer());
    if (b.length !== size) throw new Error(`hajmi boshqa: ${k}`);
    n = size;
    tell();
    return b;
  }
  const rd = r.body.getReader();
  for (let last = 0; ; ) {
    const { done, value } = await rd.read();
    if (done) break;
    if (n + value.length > size) throw new Error(`hajmi boshqa: ${k}`);
    out.set(value, n);
    n += value.length;
    if (n - last > 4e5) {
      last = n;
      tell();
    }
  }
  if (n !== size) throw new Error(`hajmi boshqa: ${k}`);
  tell();
  return out;
}

let tw: Promise<Tilawa> | null = null;
const open = () =>
  (tw ||= createTilawa({
    telemetry: false,
    tier: "lite",
    providers: ["wasm"],
    // hamma fayl ilova ichidan beriladi, kutubxona o'zi hech narsa yuklamaydi
    assetBase: new URL("./", self.location.href).href,
    wasmPaths: { wasm: new URL(wasm, self.location.href).href } as unknown as string,
    storage: {
      get: (k) => {
        const f = FILES.find((x) => k.startsWith(x[0]));
        return f ? file(f) : Promise.resolve(null);
      },
      put: async () => {},
      delete: async () => {},
      keys: async () => [],
    },
  }));

/**
 * G'unna, qalqala va tafxim ataylab yo'q: Husariy, Minshaviy va Alafasiy tilovatida sinalganda (1022 so'z)
 * shu uch qoida bo'yicha 31 ta yolg'on belgi chiqdi, quyidagilar bo'yicha esa bitta.
 */
const SOUNDS = ["short_vowel", "long_vowel", "vowel_length", "consonant_h_ha", "consonant_ain_hamza", "consonant_sad_sin", "consonant_dad_dal", "consonant_ta_ta", "consonant_qaf_kaf", "consonant_dhal_zay", "consonant_tha_sin", "consonant_zha_dhal", "consonant_kha_ha", "consonant_shin_sin", "missing_shadda", "madd_natural"] as const;

let s: TilawaSession | null = null;
let cur = 0;

onmessage = async ({ data: m }: MessageEvent<ToEar>) => {
  try {
    if (m.t === "open") {
      await open();
      post({ t: "load", f: 1 });
      post({ t: "ready" });
    } else if (m.t === "start") {
      const t = await open();
      s?.dispose();
      const id = (cur = m.id);
      s = t.startMemorization({ surah: m.part.s, fromAyah: m.part.from, toAyah: m.part.to }, { pronunciation: m.part.tajwid && { classes: SOUNDS } });
      s.subscribe((e) => {
        if (e.type !== "capabilities") post({ t: "ev", id, e: e as Ev });
      });
    } else if (m.t === "pcm") {
      const x = s;
      if (x?.state !== "active") return;
      await x.pushAudio(m.d, m.r);
      post({ t: "at", ms: x.now() });
    } else if (m.t === "stop") {
      const x = s;
      const id = cur;
      s = null;
      await x?.end().catch(() => {});
      x?.dispose();
      post({ t: "ended", id });
    }
  } catch (e) {
    if (m.t === "open") tw = null;
    // tinglash to'xtatilgan bo'lsa, navbatda qolgan ovoz tashlanadi
    if (m.t === "pcm" && !s) return;
    post({ t: "bad", m: String((e as Error)?.message || e) });
  }
};
